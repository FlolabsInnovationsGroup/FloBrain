
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from rest_framework.response import Response
from rest_framework.views import APIView

from calendar_app.models import CalendarEvent, MeetingAttendee
from calendar_app.recurrence import RecurrenceError, occurrences
from teams.models import Team, TeamMember
from users.models import UserPreferences

from flobrain.api_support import (
    authenticate,
    not_found,
    unauthorized,
    validation_error,
)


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
    name = user.username or user.email or "User"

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


def _occurrence(event, start, end):
    now = timezone.now()

    attendees = event.attendees.exclude(
        response_status="declined"
    )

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
        "reminder_set": False,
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

        rows = []

        for event in queryset:
            try:
                for start, end in _event_occurrences(
                    event,
                    start_date,
                    end_date,
                ):
                    rows.append(
                        _occurrence(event, start, end)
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
        if at:
            start_date = at.date()
        else:
            start_date = event.date

        try:
            matches = list(
                _event_occurrences(
                    event,
                    start_date,
                    start_date,
                )
            )
        except (
            RecurrenceError,
            ValueError,
            ZoneInfoNotFoundError,
        ):
            return _bad_fields(
                "Invalid meeting recurrence or timezone"
            )

        if at:
            match = next(
                (
                    (start, end)
                    for start, end in matches
                    if start.astimezone(timezone.utc)
                    == at.astimezone(timezone.utc)
                ),
                None,
            )
        else:
            match = matches[0] if matches else None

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

        rows = []

        for event in _visible_events(user).filter(
            date__lte=end_date
        ):
            try:
                for start, end in _event_occurrences(
                    event,
                    start_date,
                    end_date,
                ):
                    if end >= now:
                        rows.append(
                            _occurrence(event, start, end)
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
