
import math
from datetime import date, datetime, timedelta
from datetime import timezone as dt_timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    inline_serializer,
)
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from calendar_app.models import CalendarEvent, MeetingAttendee
from calendar_app.recurrence import RecurrenceError, occurrences
from teams.models import Team, TeamMember
from users.display import public_name
from users.models import UserPreferences

from flobrain.api_support import (
    authenticate,
    not_found,
    unauthorized,
    validation_error,
)

from . import waiting
from .models import MeetingReminder


# ---------------------------------------------------------------------
# Authentication and visibility
# ---------------------------------------------------------------------

def _user(request):
    user = authenticate(request)
    return user if user else None


def _visible_events(user):
    """Meetings visible to organizer, non-declined invitees, or team members."""
    team_ids = TeamMember.objects.filter(
        user=user
    ).values_list("team_id", flat=True)

    return (
        CalendarEvent.objects.filter(event_type="meeting")
        .filter(
            Q(owner=user)
            | Q(attendees__user=user)
            | Q(team_id__in=team_ids)
        )
        .exclude(
            attendees__user=user,
            attendees__response_status="declined",
        )
        .select_related("owner", "team")
        .prefetch_related("attendees__user")
        .distinct()
    )


def _can_view(event, user):
    """Return whether the user is allowed to view this meeting."""
    if event.owner_id == user.id:
        return True

    attendee = MeetingAttendee.objects.filter(
        event=event,
        user=user,
    ).first()

    if attendee and attendee.response_status != "declined":
        return True

    if event.team_id and TeamMember.objects.filter(
        team_id=event.team_id,
        user=user,
    ).exists():
        return True

    return False


# ---------------------------------------------------------------------
# Serialization helpers
# ---------------------------------------------------------------------

def _person(user):
    name = public_name(user)

    return {
        "id": str(user.id),
        "name": name,
        "avatar_url": None,
    }


def _team(event):
    if not event.team:
        return None

    return {
        "id": str(event.team.id),
        "name": event.team.name,
        "color": event.team.color,
    }


def _reminder_keys(user, event_ids):
    """UTC instants this user has a personal reminder for."""
    if not event_ids:
        return set()

    rows = MeetingReminder.objects.filter(
        user=user,
        event_id__in=event_ids,
    ).values_list("event_id", "occurrence_start")

    return {
        (event_id, occurrence_start.astimezone(dt_timezone.utc))
        for event_id, occurrence_start in rows
    }


def _occurrence(event, start, end, user, reminder_keys=None):
    now = timezone.now()

    attendees = event.attendees.exclude(
        response_status="declined"
    )

    if reminder_keys is None:
        reminder_set = MeetingReminder.objects.filter(
            event=event,
            user=user,
            occurrence_start=start,
        ).exists()
    else:
        reminder_set = (
            event.id,
            start.astimezone(dt_timezone.utc),
        ) in reminder_keys

    return {
        "id": str(event.id),
        "occurrence_start": start.isoformat(),
        "starts_at": start.isoformat(),
        "ends_at": end.isoformat(),
        "timezone": event.timezone,
        "title": event.title,
        "team": _team(event),
        "recurrence": {
            "rule": event.recurrence or None,
            "readable": event.recurrence or "Does not repeat",
        },
        "join_url": event.join_url,
        "conference_provider": event.conference_provider,
        "attendee_count": attendees.count(),
        "attendees_preview": [
            _person(attendee.user)
            for attendee in attendees.select_related("user")[:3]
        ],
        "is_live": start <= now <= end,
        "can_join": bool(event.join_url) and start <= now <= end,
        "reminder_set": reminder_set,
    }


def _match_occurrence(event, at):
    """Return (start, end) when ``at`` is an occurrence of ``event``.

    Instants are compared in UTC, the same way meeting detail compares ``?at=``.
    """
    matches = list(_event_occurrences(event, at.date(), at.date()))
    target = at.astimezone(dt_timezone.utc)
    for start, end in matches:
        if start.astimezone(dt_timezone.utc) == target:
            return start, end
    return None


def _visible_meeting(meeting_id, user):
    event = (
        CalendarEvent.objects.filter(
            id=meeting_id,
            event_type="meeting",
        )
        .select_related("owner", "team")
        .prefetch_related("attendees__user")
        .first()
    )
    if not event or not _can_view(event, user):
        return None
    return event


def _reminder_payload(reminder):
    return {
        "occurrence_start": reminder.occurrence_start.isoformat(),
        "minutes_before": reminder.minutes_before,
    }


# ---------------------------------------------------------------------
# Recurrence and date helpers
# ---------------------------------------------------------------------

def _event_occurrences(event, start_date, end_date):
    """Expand an event's recurrence over an inclusive date range."""
    if not event.recurrence:
        if start_date <= event.date <= end_date:
            tz = ZoneInfo(event.timezone or "UTC")

            start = datetime.combine(
                event.date,
                event.start_time,
                tzinfo=tz,
            )

            end = datetime.combine(
                event.date,
                event.end_time,
                tzinfo=tz,
            )

            if end <= start:
                end += timedelta(days=1)

            yield start, end

        return

    for _, start, end in occurrences(
        event,
        start_date,
        end_date,
    ):
        yield start, end


def _parse_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _parse_occurrence(value):
    if not value:
        return None

    try:
        dt = parse_datetime(value)
    except (TypeError, ValueError):
        return None

    if not dt or timezone.is_naive(dt):
        return None

    return dt


def _bad_fields(message):
    return validation_error({"detail": message})


# ---------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------

def _pagination(request):
    raw_limit = request.query_params.get("limit", "20")
    raw_offset = request.query_params.get("offset", "0")

    try:
        limit = int(raw_limit)
        offset = int(raw_offset)
    except (TypeError, ValueError):
        return None, None, _bad_fields(
            "limit and offset must be integers"
        )

    if limit < 1 or limit > 100:
        return None, None, _bad_fields(
            "limit must be between 1 and 100"
        )

    if offset < 0:
        return None, None, _bad_fields(
            "offset must be zero or greater"
        )

    return limit, offset, None


# ---------------------------------------------------------------------
# GET /api/meetings/
# ---------------------------------------------------------------------

class MeetingListView(APIView):
    def get(self, request):
        user = _user(request)

        if not user:
            return unauthorized()

        start_date = _parse_date(
            request.query_params.get("from")
        )

        end_date = _parse_date(
            request.query_params.get("to")
        )

        if not start_date or not end_date:
            return _bad_fields(
                "from and to must be ISO dates"
            )

        if end_date < start_date:
            return _bad_fields(
                "to must be on or after from"
            )

        if (end_date - start_date).days > 366:
            return _bad_fields(
                "Date range cannot exceed 366 days"
            )

        limit, offset, error = _pagination(request)

        if error:
            return error

        queryset = _visible_events(user).filter(
            date__lte=end_date
        )

        team_id = request.query_params.get("team")

        if team_id:
            queryset = queryset.filter(team_id=team_id)

        events = list(queryset)
        reminder_keys = _reminder_keys(
            user,
            [event.id for event in events],
        )

        rows = []

        for event in events:
            try:
                for start, end in _event_occurrences(
                    event,
                    start_date,
                    end_date,
                ):
                    rows.append(
                        _occurrence(
                            event,
                            start,
                            end,
                            user,
                            reminder_keys,
                        )
                    )
            except (
                RecurrenceError,
                ValueError,
                ZoneInfoNotFoundError,
            ):
                continue

        rows.sort(
            key=lambda item: item["starts_at"]
        )

        total = len(rows)

        return Response({
            "results": rows[offset:offset + limit],
            "count": total,
            "limit": limit,
            "offset": offset,
        })


# ---------------------------------------------------------------------
# GET /api/meetings/calendar/
# ---------------------------------------------------------------------

class MeetingCalendarView(APIView):
    def get(self, request):
        user = _user(request)

        if not user:
            return unauthorized()

        month = request.query_params.get("month", "")

        try:
            year, month_num = map(
                int,
                month.split("-"),
            )

            first = date(
                year,
                month_num,
                1,
            )

        except (ValueError, TypeError):
            return _bad_fields(
                "month must be formatted YYYY-MM"
            )

        if month_num < 1 or month_num > 12:
            return _bad_fields(
                "month must be formatted YYYY-MM"
            )

        if month_num == 12:
            next_month = date(
                year + 1,
                1,
                1,
            )
        else:
            next_month = date(
                year,
                month_num + 1,
                1,
            )

        last = next_month - timedelta(days=1)

        rows = {}

        for event in _visible_events(user).filter(
            date__lte=last
        ):
            try:
                for start, _ in _event_occurrences(
                    event,
                    first,
                    last,
                ):
                    day = start.date().isoformat()
                    team = _team(event)

                    if team:
                        rows.setdefault(
                            day,
                            {},
                        )[team["id"]] = team

            except (
                RecurrenceError,
                ValueError,
                ZoneInfoNotFoundError,
            ):
                continue

        return Response({
            "month": month,
            "days": [
                {
                    "date": day,
                    "teams": list(teams.values()),
                }
                for day, teams in sorted(rows.items())
            ],
        })


# ---------------------------------------------------------------------
# GET /api/meetings/teams/
# ---------------------------------------------------------------------

class MeetingTeamsView(APIView):
    def get(self, request):
        user = _user(request)

        if not user:
            return unauthorized()

        team_ids = (
            _visible_events(user)
            .exclude(team__isnull=True)
            .values_list("team_id", flat=True)
            .distinct()
        )

        teams = Team.objects.filter(
            id__in=team_ids
        ).order_by("name")

        return Response([
            {
                "id": str(team.id),
                "name": team.name,
                "color": team.color,
            }
            for team in teams
        ])


# ---------------------------------------------------------------------
# GET /api/meetings/<id>/
# ---------------------------------------------------------------------

class MeetingDetailView(APIView):
    def get(self, request, meeting_id):
        user = _user(request)
        

        if not user:
            return unauthorized()

        event = (
            CalendarEvent.objects.filter(
                id=meeting_id,
                event_type="meeting",
            )
            .select_related("owner", "team")
            .prefetch_related("attendees__user")
            .first()
        )
        

        if not event:
            return not_found()
        
       
        # Resolve permissions explicitly.
        attendee = MeetingAttendee.objects.filter(
            event=event,
            user=user,
        ).first()

        is_host = event.owner_id == user.id

        is_attendee = (
            attendee is not None
            and attendee.response_status != "declined"
        )

        is_team_member = (
            event.team_id is not None
            and TeamMember.objects.filter(
                team_id=event.team_id,
                user=user,
            ).exists()
        )

        if not (is_host or is_attendee or is_team_member):
            return not_found()

        at_raw = request.query_params.get("at")
        at = _parse_occurrence(at_raw)

        if at_raw and not at:
            return _bad_fields(
                "at must be a timezone-aware ISO datetime"
            )

        # A non-recurring meeting has one occurrence on event.date.
        # For a recurring meeting, use the requested occurrence date.
        try:
            if at:
                match = _match_occurrence(event, at)
            else:
                matches = list(
                    _event_occurrences(
                        event,
                        event.date,
                        event.date,
                    )
                )
                match = matches[0] if matches else None
        except (
            RecurrenceError,
            ValueError,
            ZoneInfoNotFoundError,
        ):
            return _bad_fields(
                "Invalid meeting recurrence or timezone"
            )

        if not match:
            return not_found()

        start, end = match
        now = timezone.now()

        if is_host:
            role = "host"
        elif is_attendee:
            role = "attendee"
        else:
            role = "team_member"

        return Response({
            "id": str(event.id),
            "title": event.title,
            "starts_at": start.isoformat(),
            "ends_at": end.isoformat(),
            "timezone": event.timezone,
            "team": _team(event),
            "host": _person(event.owner),
            "my_role": role,
            "invited": [
                {
                    **_person(item.user),
                    "response_status": item.response_status,
                }
                for item in event.attendees.all()
            ],
            "join_url": event.join_url,
            "is_live": start <= now <= end,
            "can_join": (
                bool(event.join_url)
                and start <= now <= end
            ),
            "server_time": now.isoformat(),
        })


# ---------------------------------------------------------------------
# GET /api/meetings/upcoming/
# ---------------------------------------------------------------------

class UpcomingMeetingsView(APIView):
    def get(self, request):
        user = _user(request)

        if not user:
            return unauthorized()

        limit_raw = request.query_params.get(
            "limit",
            "4",
        )

        try:
            limit = int(limit_raw)
        except (TypeError, ValueError):
            return _bad_fields(
                "limit must be an integer"
            )

        if limit < 1 or limit > 100:
            return _bad_fields(
                "limit must be between 1 and 100"
            )

        now = timezone.now()
        start_date = now.date()
        end_date = start_date + timedelta(days=366)

        events = list(
            _visible_events(user).filter(date__lte=end_date)
        )
        reminder_keys = _reminder_keys(
            user,
            [event.id for event in events],
        )

        rows = []

        for event in events:
            try:
                for start, end in _event_occurrences(
                    event,
                    start_date,
                    end_date,
                ):
                    if end >= now:
                        rows.append(
                            _occurrence(
                                event,
                                start,
                                end,
                                user,
                                reminder_keys,
                            )
                        )

            except (
                RecurrenceError,
                ValueError,
                ZoneInfoNotFoundError,
            ):
                continue

        rows.sort(
            key=lambda item: item["starts_at"]
        )

        return Response({
            "results": rows[:limit],
            "total_count": len(rows),
        })


# ---------------------------------------------------------------------
# GET /api/meetings/preferences/
# PUT /api/meetings/preferences/
# ---------------------------------------------------------------------

class MeetingPreferencesView(APIView):
    ALLOWED_FIELDS = {
        "microphone_id",
        "speaker_id",
        "camera_id",
        "mute_microphone_on_join",
        "turn_off_video_on_join",
    }

    DEFAULTS = {
        "microphone_id": "",
        "speaker_id": "",
        "camera_id": "",
        "mute_microphone_on_join": False,
        "turn_off_video_on_join": False,
    }

    def get(self, request):
        user = _user(request)

        if not user:
            return unauthorized()

        prefs, _ = UserPreferences.objects.get_or_create(
            user=user
        )

        saved = prefs.overrides.get(
            "meetings",
            {},
        )

        return Response({
            **self.DEFAULTS,
            **saved,
        })

    def put(self, request):
        user = _user(request)

        if not user:
            return unauthorized()

        if not isinstance(request.data, dict):
            return _bad_fields(
                "Expected a JSON object"
            )

        unknown = (
            set(request.data)
            - self.ALLOWED_FIELDS
        )

        if unknown:
            return _bad_fields(
                f"Unknown fields: {', '.join(sorted(unknown))}"
            )

        current = {
            **self.DEFAULTS,
            **request.data,
        }

        for key in (
            "microphone_id",
            "speaker_id",
            "camera_id",
        ):
            value = current[key]

            if (
                not isinstance(value, str)
                or len(value) > 200
            ):
                return _bad_fields(
                    f"{key} must be a string up to 200 characters"
                )

        for key in (
            "mute_microphone_on_join",
            "turn_off_video_on_join",
        ):
            if not isinstance(current[key], bool):
                return _bad_fields(
                    f"{key} must be a boolean"
                )

        prefs, _ = UserPreferences.objects.get_or_create(
            user=user
        )

        prefs.overrides = {
            **prefs.overrides,
            "meetings": current,
        }

        prefs.save(
            update_fields=[
                "overrides",
                "updated_at",
            ]
        )

        return Response(current)


# ---------------------------------------------------------------------
# PUT /api/meetings/<id>/reminder/
# DELETE /api/meetings/<id>/reminder/?at=<occurrence_start>
# ---------------------------------------------------------------------

REMINDER_MINUTES = {5, 10, 15, 30}
REMINDER_FIELDS = {"occurrence_start", "minutes_before"}

MeetingReminderRequest = inline_serializer(
    name="MeetingReminderRequest",
    fields={
        "occurrence_start": serializers.DateTimeField(),
        "minutes_before": serializers.IntegerField(required=False, default=10),
    },
)

MeetingReminderResponse = inline_serializer(
    name="MeetingReminderResponse",
    fields={
        "occurrence_start": serializers.DateTimeField(),
        "minutes_before": serializers.IntegerField(),
    },
)


class MeetingReminderView(APIView):
    """Personal reminder for one user and one occurrence."""

    @extend_schema(
        summary="Set a personal reminder for one meeting occurrence",
        description=(
            "Upserts a reminder for the signed-in user. minutes_before defaults "
            "to 10 and must be 5, 10, 15, or 30. occurrence_start must be a real "
            "occurrence of this meeting. Unknown fields are rejected. A meeting "
            "the caller cannot see returns 404."
        ),
        request=MeetingReminderRequest,
        responses={
            200: MeetingReminderResponse,
            400: OpenApiResponse(
                description="Unknown field, bad minutes, or a naive datetime."
            ),
            401: OpenApiResponse(description="Missing or invalid bearer token."),
            404: OpenApiResponse(
                description="Meeting is hidden or the occurrence does not exist."
            ),
        },
    )
    def put(self, request, meeting_id):
        user = _user(request)
        if not user:
            return unauthorized()

        if not isinstance(request.data, dict):
            return _bad_fields("Expected a JSON object")

        unknown = set(request.data) - REMINDER_FIELDS
        if unknown:
            return _bad_fields(
                f"Unknown fields: {', '.join(sorted(unknown))}"
            )

        if "occurrence_start" not in request.data:
            return _bad_fields(
                "occurrence_start must be a timezone-aware ISO datetime"
            )

        at = _parse_occurrence(request.data.get("occurrence_start"))
        if not at:
            return _bad_fields(
                "occurrence_start must be a timezone-aware ISO datetime"
            )

        if "minutes_before" in request.data:
            minutes = request.data["minutes_before"]
            if (
                isinstance(minutes, bool)
                or not isinstance(minutes, int)
                or minutes not in REMINDER_MINUTES
            ):
                return _bad_fields(
                    "minutes_before must be 5, 10, 15, or 30"
                )
        else:
            minutes = 10

        event = _visible_meeting(meeting_id, user)
        if not event:
            return not_found()

        try:
            match = _match_occurrence(event, at)
        except (
            RecurrenceError,
            ValueError,
            ZoneInfoNotFoundError,
        ):
            return _bad_fields(
                "Invalid meeting recurrence or timezone"
            )

        if not match:
            return not_found()

        start, _end = match
        reminder, _created = MeetingReminder.objects.update_or_create(
            event=event,
            user=user,
            occurrence_start=start,
            defaults={"minutes_before": minutes},
        )
        return Response(_reminder_payload(reminder))

    @extend_schema(
        summary="Remove a personal reminder for one meeting occurrence",
        description=(
            "Deletes the signed-in user's reminder for this occurrence. "
            "A meeting they can see with no stored reminder still returns 204. "
            "A hidden meeting or an occurrence that does not exist returns 404."
        ),
        parameters=[
            OpenApiParameter(
                name="at",
                type=OpenApiTypes.DATETIME,
                location=OpenApiParameter.QUERY,
                required=True,
                description="Timezone-aware start of the occurrence.",
            ),
        ],
        responses={
            204: OpenApiResponse(
                description="Removed, or no reminder was stored."
            ),
            400: OpenApiResponse(description="Missing or naive at."),
            401: OpenApiResponse(description="Missing or invalid bearer token."),
            404: OpenApiResponse(
                description="Meeting is hidden or the occurrence does not exist."
            ),
        },
    )
    def delete(self, request, meeting_id):
        user = _user(request)
        if not user:
            return unauthorized()

        at = _parse_occurrence(request.query_params.get("at"))
        if not at:
            return _bad_fields(
                "at must be a timezone-aware ISO datetime"
            )

        event = _visible_meeting(meeting_id, user)
        if not event:
            return not_found()

        try:
            match = _match_occurrence(event, at)
        except (
            RecurrenceError,
            ValueError,
            ZoneInfoNotFoundError,
        ):
            return _bad_fields(
                "Invalid meeting recurrence or timezone"
            )

        if not match:
            return not_found()

        start, _end = match
        MeetingReminder.objects.filter(
            event=event,
            user=user,
            occurrence_start=start,
        ).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------
# GET/POST/DELETE /api/meetings/<id>/waiting-room/?at=<occurrence_start>
# ---------------------------------------------------------------------

def _current_room_meeting(event, target_start, now):
    """The earlier occurrence still using this meeting's room or join link."""
    location = (event.location or "").strip()
    join_url = (event.join_url or "").strip()

    room_filter = Q()
    if location:
        room_filter |= Q(location__iexact=location)
    if join_url:
        room_filter |= Q(join_url=join_url)
    if not room_filter:
        return None

    day = now.date()
    candidates = (
        CalendarEvent.objects.filter(
            event_type="meeting",
            date__lte=day + timedelta(days=1),
        )
        .filter(room_filter)
        .exclude(id=event.id)
    )

    chosen = None
    for candidate in candidates:
        try:
            for start, end in _event_occurrences(
                candidate,
                day - timedelta(days=1),
                day + timedelta(days=1),
            ):
                if not (start <= now < end):
                    continue
                if start >= target_start:
                    continue
                if chosen is None or start > chosen[0]:
                    chosen = (start, end, candidate)
        except (
            RecurrenceError,
            ValueError,
            ZoneInfoNotFoundError,
        ):
            continue

    return chosen


def _waiting_room_snapshot(event, start, now=None):
    now = now or timezone.now()
    current = _current_room_meeting(event, start, now)

    if current:
        current_start, current_end, current_event = current
        current_meeting = {
            "title": current_event.title,
            "started_at": current_start.isoformat(),
            "scheduled_end_at": current_end.isoformat(),
        }
        estimated_wait_minutes = max(
            0,
            math.ceil((current_end - now).total_seconds() / 60),
        )
    else:
        current_meeting = None
        estimated_wait_minutes = 0

    return {
        "server_time": now.isoformat(),
        "current_meeting": current_meeting,
        "estimated_wait_minutes": estimated_wait_minutes,
        "participants": waiting.active_participants(
            event.id,
            start,
            now,
        ),
        "invited_count": event.attendees.count(),
    }


class MeetingWaitingRoomView(APIView):
    """Who is waiting for one meeting occurrence and the room it needs."""

    def _context(self, request, meeting_id, *, allow_body=False):
        user = _user(request)
        if not user:
            return None, unauthorized()

        raw_at = request.query_params.get("at")
        if not raw_at and allow_body and isinstance(request.data, dict):
            raw_at = request.data.get("at") or request.data.get(
                "occurrence_start"
            )

        at = _parse_occurrence(raw_at)
        if not at:
            return None, _bad_fields(
                "at must be a timezone-aware ISO datetime"
            )

        event = _visible_meeting(meeting_id, user)
        if not event:
            return None, not_found()

        try:
            match = _match_occurrence(event, at)
        except (
            RecurrenceError,
            ValueError,
            ZoneInfoNotFoundError,
        ):
            return None, _bad_fields(
                "Invalid meeting recurrence or timezone"
            )

        if not match:
            return None, not_found()

        return (user, event, match), None

    def _response(self, snapshot, user):
        return {
            **snapshot,
            "participants": waiting.participants_for_user(
                snapshot["participants"],
                user.id,
            ),
        }

    def get(self, request, meeting_id):
        context, error = self._context(request, meeting_id)
        if error:
            return error

        user, event, (start, _end) = context
        snapshot = _waiting_room_snapshot(event, start)
        return Response(self._response(snapshot, user))

    def post(self, request, meeting_id):
        context, error = self._context(
            request,
            meeting_id,
            allow_body=True,
        )
        if error:
            return error

        user, event, (start, _end) = context
        now = timezone.now()
        waiting.mark_waiting(event.id, start, user, now)
        snapshot = _waiting_room_snapshot(event, start, now)
        waiting.broadcast(event.id, start, snapshot)
        return Response(self._response(snapshot, user))

    def delete(self, request, meeting_id):
        context, error = self._context(
            request,
            meeting_id,
            allow_body=True,
        )
        if error:
            return error

        user, event, (start, _end) = context
        now = timezone.now()
        waiting.clear_waiting(event.id, start, user, now)
        snapshot = _waiting_room_snapshot(event, start, now)
        waiting.broadcast(event.id, start, snapshot)
        return Response(status=status.HTTP_204_NO_CONTENT)
