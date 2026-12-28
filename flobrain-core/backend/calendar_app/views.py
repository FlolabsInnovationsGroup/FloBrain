
from datetime import date as date_cls
from datetime import datetime, timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from flobrain.api_support import JWTUserRateThrottle, authenticate, forbidden, unauthorized
from users.views import get_user_from_request
from notifications.services import notify

from . import conferencing
from .ics import build_calendar, ics_response
from .meetings import visible_events
from .models import CalendarEvent, MeetingAttendee, Todo
from .recurrence import occurrences, occurrences_between
from .serializers import (
    EVENT_TYPES,
    RSVP_CHOICES,
    EventWriteSerializer,
    TodoCreateSerializer,
    TodoSerializer,
    TodoUpdateSerializer,
    event_data,
)

MAX_RANGE_DAYS = 366
MAX_EXPANDED_ROWS = 2000
MAX_FEED_EVENTS = 500
TIME_FIELDS = {"date", "start_time", "end_time", "all_day", "timezone", "recurrence"}
ZOOM_SYNC_FIELDS = TIME_FIELDS | {"title", "description"}


def _bad_request(errors):
    return Response(errors, status=status.HTTP_400_BAD_REQUEST)


def _parse_day(raw, name, errors):
    try:
        return date_cls.fromisoformat(raw)
    except (TypeError, ValueError):
        errors[name] = [f"{name} must be a date in YYYY-MM-DD format."]
        return None


def _date_range(params):
    """(start, end, errors) from ?date=, ?month= or ?from=&to=; (None, None, {}) if none given."""
    errors = {}
    if params.get("date"):
        day = _parse_day(params["date"], "date", errors)
        return day, day, errors
    if params.get("month"):
        try:
            year, month = (int(part) for part in params["month"].split("-"))
            first = date_cls(year, month, 1)
        except (ValueError, TypeError):
            return None, None, {"detail": "month must be in YYYY-MM format."}
        nxt = date_cls(year + month // 12, month % 12 + 1, 1)
        return first, nxt - timedelta(days=1), errors
    if params.get("from") or params.get("to"):
        start = _parse_day(params.get("from"), "from", errors)
        end = _parse_day(params.get("to"), "to", errors)
        if errors:
            return None, None, errors
        if end < start:
            return None, None, {"to": ["to must be on or after from."]}
        if (end - start).days > MAX_RANGE_DAYS:
            return None, None, {"to": [f"The range can be at most {MAX_RANGE_DAYS} days."]}
        return start, end, errors
    return None, None, errors


def _event_queryset(user):
    return visible_events(user).select_related("owner").prefetch_related("attendees__user")


def _expanded_rows(events, user, start, end):
    rows = []
    for event in events:
        for occurrence in occurrences(event, start, end):
            rows.append((occurrence[1], event, occurrence))
            if len(rows) >= MAX_EXPANDED_ROWS:
                break
    rows.sort(key=lambda row: (row[0], row[1].id))
    return [event_data(event, user, occurrence=occurrence) for _, event, occurrence in rows]


def _sync_attendees(event, attendee_ids=None, *, reset_responses=False):
    """Make the attendee rows match: organizer + attendee_ids (None = keep invitees)."""
    MeetingAttendee.objects.update_or_create(
        event=event,
        user_id=event.owner_id,
        defaults={
            "is_organizer": True,
            "response_status": MeetingAttendee.ACCEPTED,
        },
    )

    invitees = event.attendees.filter(is_organizer=False)

    if attendee_ids is not None:
        invitees.exclude(user_id__in=attendee_ids).delete()
        existing = set(invitees.values_list("user_id", flat=True))

        MeetingAttendee.objects.bulk_create(
            [
                MeetingAttendee(event=event, user_id=uid)
                for uid in attendee_ids
                if uid not in existing
            ]
        )

    if reset_responses:
        event.attendees.filter(is_organizer=False).update(
            response_status=MeetingAttendee.NEEDS_ACTION,
            responded_at=None,
        )


def _notify_calendar_invitees(event, attendee_ids):
    """Create calendar invitation notifications for the specified invitees."""
    if not attendee_ids:
        return

    attendees = MeetingAttendee.objects.filter(
        event=event,
        user_id__in=attendee_ids,
        is_organizer=False,
    ).select_related("user")

    for attendee in attendees:
        notify(
            user=attendee.user,
            type="calendar_invite",
            title="Calendar invitation",
            message=f'You have been invited to "{event.title}".',
            link=f"/calendar/events/{event.id}",
        )


def _apply(event, data):
    simple = (
        "title",
        "event_type",
        "date",
        "start_time",
        "end_time",
        "all_day",
        "timezone",
        "description",
        "location",
        "recurrence",
        "reminders",
        "conference_provider",
        "join_url",
    )

    for name in simple:
        if name in data:
            setattr(event, name, data[name])

    if "team_id" in data:
        event.team = data["team_id"]

    if "passcode" in data:
        event.conference_passcode = data["passcode"]


def _visible_event_or_404(user, event_id):
    return get_object_or_404(_event_queryset(user), id=event_id)


class _EventWriteThrottleMixin:
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_write"


class CalendarEventListCreateView(_EventWriteThrottleMixin, APIView):
    """
    GET  /api/calendar/events/   events you organize or are invited to
         ?date=YYYY-MM-DD | ?month=YYYY-MM | ?from=YYYY-MM-DD&to=YYYY-MM-DD
             expands recurring events into one row per occurrence
             (occurrence_key, occurrence_start, occurrence_end)
         ?event_type= / ?type=   life | work | meeting
    POST /api/calendar/events/   create an event or meeting
    """

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        events = _event_queryset(user)
        event_type = (
            request.query_params.get("event_type")
            or request.query_params.get("type")
        )

        if event_type:
            if event_type not in EVENT_TYPES:
                return _bad_request(
                    {
                        "detail": "event_type must be one of: "
                        + ", ".join(EVENT_TYPES)
                        + "."
                    }
                )
            events = events.filter(event_type=event_type)

        start, end, errors = _date_range(request.query_params)
        if errors:
            return _bad_request(errors)

        if start is None:
            return Response([event_data(event, user) for event in events])

        return Response(
            _expanded_rows(
                events.filter(date__lte=end),
                user,
                start,
                end,
            )
        )

    def post(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        serializer = EventWriteSerializer(data=request.data, user=user)
        if not serializer.is_valid():
            return _bad_request(serializer.errors)

        data = serializer.validated_data
        attendee_ids = data.get("attendee_ids", [])

        event = CalendarEvent(owner=user)
        _apply(event, data)

        provider = data.get("conference_provider")

        if (
            provider is None
            and event.event_type == CalendarEvent.TYPE_MEETING
            and not event.join_url
        ):
            provider = (
                CalendarEvent.PROVIDER_ZOOM
                if conferencing.zoom_configured()
                else CalendarEvent.PROVIDER_NONE
            )
            event.conference_provider = provider

        wants_zoom = (
            event.conference_provider == CalendarEvent.PROVIDER_ZOOM
            and not event.join_url
        )

        if wants_zoom and not conferencing.zoom_configured():
            return _bad_request(
                {
                    "join_url": [
                        "Paste the Zoom join link. Automatic Zoom meetings aren't set up."
                    ]
                }
            )

        conferencing_error = None

        with transaction.atomic():
            if wants_zoom:
                try:
                    conferencing.create_zoom_meeting(event)
                except conferencing.ConferencingError as exc:
                    conferencing_error = str(exc)
                    event.conference_provider = CalendarEvent.PROVIDER_NONE

            event.save()
            _sync_attendees(event, attendee_ids)

        # Notify invitees after the event and attendee rows are saved.
        _notify_calendar_invitees(event, attendee_ids)

        event = _event_queryset(user).get(id=event.id)

        return Response(
            event_data(
                event,
                user,
                extra={"conferencing_error": conferencing_error},
            ),
            status=status.HTTP_201_CREATED,
        )


class CalendarEventDetailView(_EventWriteThrottleMixin, APIView):
    """
    GET    /api/calendar/events/{id}/   one event (organizer or invitee)
    PATCH  /api/calendar/events/{id}/   organizer only
    DELETE /api/calendar/events/{id}/   organizer only
    """

    def get(self, request, event_id):
        user = authenticate(request)
        if not user:
            return unauthorized()

        return Response(
            event_data(_visible_event_or_404(user, event_id), user)
        )

    def patch(self, request, event_id):
        user = authenticate(request)
        if not user:
            return unauthorized()

        event = _visible_event_or_404(user, event_id)

        if event.owner_id != user.id:
            return forbidden("Only the organizer can change this event.")

        serializer = EventWriteSerializer(
            event,
            data=request.data,
            partial=True,
            user=user,
        )

        if not serializer.is_valid():
            return _bad_request(serializer.errors)

        data = serializer.validated_data

        # Record the attendees before changes so we only notify newly added users.
        previous_attendee_ids = set(
            event.attendees.filter(
                is_organizer=False
            ).values_list("user_id", flat=True)
        )

        before = {
            name: getattr(event, name)
            for name in ZOOM_SYNC_FIELDS
        }

        before_join_url = event.join_url
        was_managed = conferencing.is_managed_zoom(event)
        old_conference_id = event.conference_id

        _apply(event, data)

        changed = {
            name
            for name in ZOOM_SYNC_FIELDS
            if getattr(event, name) != before[name]
        }

        time_changed = bool(changed & TIME_FIELDS)

        if time_changed:
            event.sequence += 1

        conferencing_error = None

        replaced = was_managed and (
            event.conference_provider != CalendarEvent.PROVIDER_ZOOM
            or (
                "join_url" in data
                and event.join_url != before_join_url
            )
        )

        if replaced:
            # The organizer swapped out the Zoom meeting FloBrain created.
            if conferencing.zoom_configured():
                conferencing.delete_zoom_meeting(old_conference_id)

            event.conference_id = ""

            if "passcode" not in data:
                event.conference_passcode = ""

        elif was_managed and changed:
            try:
                conferencing.update_zoom_meeting(event)
            except conferencing.ConferencingError as exc:
                conferencing_error = str(exc)

        elif (
            not was_managed
            and event.conference_provider == CalendarEvent.PROVIDER_ZOOM
            and not event.join_url
        ):
            if not conferencing.zoom_configured():
                return _bad_request(
                    {
                        "join_url": [
                            "Paste the Zoom join link. Automatic Zoom meetings aren't set up."
                        ]
                    }
                )

            try:
                conferencing.create_zoom_meeting(event)
            except conferencing.ConferencingError as exc:
                conferencing_error = str(exc)
                event.conference_provider = CalendarEvent.PROVIDER_NONE

        with transaction.atomic():
            event.save()

            _sync_attendees(
                event,
                data.get("attendee_ids"),
                reset_responses=time_changed,
            )

        # Notify only attendees who were added in this update.
        if "attendee_ids" in data and data["attendee_ids"] is not None:
            current_attendee_ids = set(data["attendee_ids"])

            new_attendee_ids = (
                current_attendee_ids - previous_attendee_ids
            )

            _notify_calendar_invitees(
                event,
                new_attendee_ids,
            )

        event = _event_queryset(user).get(id=event.id)

        return Response(
            event_data(
                event,
                user,
                extra={"conferencing_error": conferencing_error},
            )
        )

    def delete(self, request, event_id):
        user = authenticate(request)
        if not user:
            return unauthorized()

        event = _visible_event_or_404(user, event_id)

        if event.owner_id != user.id:
            return forbidden(
                "Only the organizer can delete this event. Decline it instead."
            )

        if (
            conferencing.is_managed_zoom(event)
            and conferencing.zoom_configured()
        ):
            conferencing.delete_zoom_meeting(event.conference_id)

        event.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


class EventRsvpView(_EventWriteThrottleMixin, APIView):
    """POST /api/calendar/events/{id}/rsvp/ {"response": "accepted|declined|tentative"}"""

    def post(self, request, event_id):
        user = authenticate(request)

        if not user:
            return unauthorized()

        event = _visible_event_or_404(user, event_id)

        if event.owner_id == user.id:
            return _bad_request(
                {"detail": "The organizer doesn't RSVP to their own event."}
            )

        if not isinstance(request.data, dict) or set(request.data) - {"response"}:
            return _bad_request(
                {"detail": "Send only {\"response\": ...}."}
            )

        response_value = request.data.get("response")

        if response_value not in RSVP_CHOICES:
            return _bad_request(
                {
                    "response": [
                        "Must be one of: "
                        + ", ".join(RSVP_CHOICES)
                        + "."
                    ]
                }
            )

        MeetingAttendee.objects.filter(
            event=event,
            user=user,
        ).update(
            response_status=response_value,
            responded_at=timezone.now(),
        )

        return Response(
            event_data(
                _event_queryset(user).get(id=event.id),
                user,
            )
        )


class EventAttendanceView(_EventWriteThrottleMixin, APIView):
    """
    POST /api/calendar/events/{id}/attendance/   organizer only
         {"attendees": [{"user_id": "<uuid>", "attended": true|false|null}, ...]}
    """

    def post(self, request, event_id):
        user = authenticate(request)

        if not user:
            return unauthorized()

        event = _visible_event_or_404(user, event_id)

        if event.owner_id != user.id:
            return forbidden(
                "Only the organizer can record attendance."
            )

        rows = (
            request.data.get("attendees")
            if isinstance(request.data, dict)
            else None
        )

        if not isinstance(rows, list) or not rows or len(rows) > 200:
            return _bad_request(
                {
                    "attendees": [
                        "Send a list of 1 to 200 {user_id, attended} items."
                    ]
                }
            )

        from .recurrence import event_bounds

        if event_bounds(event, event.date)[0] > timezone.now():
            return _bad_request(
                {
                    "detail": (
                        "Attendance can be recorded once the meeting has started."
                    )
                }
            )

        invitees = {
            str(attendee.user_id): attendee
            for attendee in event.attendees.all()
        }

        errors = []
        updates = []

        for index, row in enumerate(rows):
            if not isinstance(row, dict) or set(row) - {
                "user_id",
                "attended",
            }:
                errors.append(
                    f"Item {index}: expected {{user_id, attended}}."
                )
                continue

            attendee = invitees.get(str(row.get("user_id")))
            attended = row.get("attended")

            if attendee is None:
                errors.append(
                    f"Item {index}: not an attendee of this event."
                )
            elif attended not in (True, False, None):
                errors.append(
                    f"Item {index}: attended must be true, false or null."
                )
            else:
                attendee.attended = attended
                updates.append(attendee)

        if errors:
            return _bad_request({"attendees": errors})

        MeetingAttendee.objects.bulk_update(
            updates,
            ["attended"],
        )

        return Response(
            event_data(
                _event_queryset(user).get(id=event.id),
                user,
            )
        )


class EventIcsView(APIView):
    """GET /api/calendar/events/{id}/ics/ one event as an .ics file"""

    def get(self, request, event_id):
        user = authenticate(request)

        if not user:
            return unauthorized()

        event = _visible_event_or_404(user, event_id)

        return ics_response(
            build_calendar([event], name=event.title),
            f"event-{event.id}.ics",
        )


class CalendarFeedView(APIView):
    """GET /api/calendar/events/feed.ics?from=&to= your events as one .ics file"""

    def get(self, request):
        user = authenticate(request)

        if not user:
            return unauthorized()

        events = _event_queryset(user)

        start, end, errors = _date_range(request.query_params)

        if errors:
            return _bad_request(errors)

        if start is not None:
            events = [
                event
                for event in events.filter(date__lte=end)
                if next(occurrences(event, start, end), None)
            ]
        else:
            events = list(events[:MAX_FEED_EVENTS])

        return ics_response(
            build_calendar(events[:MAX_FEED_EVENTS]),
            "flobrain-calendar.ics",
        )


class UpcomingMeetingsView(APIView):
    """
    GET /api/calendar/meetings/upcoming/?days=14&limit=10
        Next meetings (organized or invited, not declined), soonest first,
        including one already in progress (is_live).
    """

    def get(self, request):
        user = authenticate(request)

        if not user:
            return unauthorized()

        from flobrain.api_support import parse_bounded_int

        days = parse_bounded_int(
            request.query_params.get("days"),
            default=14,
            minimum=1,
            maximum=90,
        )

        limit = parse_bounded_int(
            request.query_params.get("limit"),
            default=10,
            minimum=1,
            maximum=50,
        )

        if days is None or limit is None:
            return _bad_request(
                {"detail": "days and limit must be whole numbers."}
            )

        now = timezone.now()
        window_end = now + timedelta(days=days)

        events = (
            _event_queryset(user)
            .filter(
                event_type=CalendarEvent.TYPE_MEETING,
                date__lte=window_end.date(),
            )
            .exclude(
                attendees__user=user,
                attendees__response_status=MeetingAttendee.DECLINED,
            )
        )

        rows = []

        for event in events:
            for occurrence in occurrences_between(
                event,
                now,
                window_end,
            ):
                rows.append((occurrence[1], event, occurrence))

        rows.sort(key=lambda row: (row[0], row[1].id))

        return Response(
            [
                event_data(
                    event,
                    user,
                    occurrence=occurrence,
                    extra={
                        "is_live": occurrence[1] <= now < occurrence[2]
                    },
                )
                for _, event, occurrence in rows[:limit]
            ]
        )


class TodoListCreateView(APIView):
    """
    GET  /api/todos/ list user's todos (incomplete first, then complete)
    POST /api/todos/ create a todo
    """

    def get(self, request):
        user = get_user_from_request(request)

        if not user:
            return Response(
                {"detail": "Authentication required."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        todos = Todo.objects.filter(owner=user)

        return Response(
            TodoSerializer(todos, many=True).data
        )

    def post(self, request):
        user = get_user_from_request(request)

        if not user:
            return Response(
                {"detail": "Authentication required."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        serializer = TodoCreateSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )

        todo = serializer.save(owner=user)

        return Response(
            TodoSerializer(todo).data,
            status=status.HTTP_201_CREATED,
        )


class TodoDetailView(APIView):
    """
    PATCH /api/todos/{id}/ update title or completed flag
    DELETE /api/todos/{id}/ delete todo
    """

    def patch(self, request, todo_id):
        user = get_user_from_request(request)

        if not user:
            return Response(
                {"detail": "Authentication required."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        todo = get_object_or_404(
            Todo,
            id=todo_id,
            owner=user,
        )

        serializer = TodoUpdateSerializer(
            todo,
            data=request.data,
            partial=True,
        )

        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )

        todo = serializer.save()

        return Response(
            TodoSerializer(todo).data
        )

    def delete(self, request, todo_id):
        user = get_user_from_request(request)

        if not user:
            return Response(
                {"detail": "Authentication required."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        todo = get_object_or_404(
            Todo,
            id=todo_id,
            owner=user,
        )

        todo.delete()

        return Response(
            status=status.HTTP_204_NO_CONTENT
        )
