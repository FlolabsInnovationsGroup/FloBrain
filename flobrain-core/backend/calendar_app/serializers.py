from rest_framework import serializers

from flobrain.sanitize import PlainTextField
from .models import CalendarEvent, Todo


class CalendarEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = CalendarEvent
        fields = [
            "id",
            "title",
            "event_type",
            "date",
            "start_time",
            "end_time",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class CalendarEventCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CalendarEvent
        fields = ["title", "event_type", "date", "start_time", "end_time"]


class CalendarEventUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CalendarEvent
        fields = ["title", "event_type", "date", "start_time", "end_time"]
        extra_kwargs = {
            "title": {"required": False},
            "event_type": {"required": False},
            "date": {"required": False},
            "start_time": {"required": False},
            "end_time": {"required": False},
        }


class TodoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Todo
        fields = ["id", "title", "completed", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class TodoCreateSerializer(serializers.ModelSerializer):
    title = PlainTextField(multiline=False, max_length=255)

    class Meta:
        model = Todo
        fields = ["title"]


class TodoUpdateSerializer(serializers.ModelSerializer):
    title = PlainTextField(multiline=False, max_length=255, required=False)

    class Meta:
        model = Todo
        fields = ["title", "completed"]
        extra_kwargs = {
            "title": {"required": False},
            "completed": {"required": False},
        }


# ─── Meetings (V2) ────────────────────────────────────────────────────────────
#
# One write serializer for create and update of any event type, and a read
# builder (``event_data``) that keeps the original fields and adds the meeting
# fields. Text is stored as sanitised plain text; links are validated against
# the conferencing provider's own domain.

from datetime import time as _time  # noqa: E402

from teams.models import Team, TeamMember  # noqa: E402


from .conferencing import provider_for_url, validate_join_url  # noqa: E402
from .models import MeetingAttendee  # noqa: E402
from .recurrence import RecurrenceError, get_zone, parse_rule  # noqa: E402

MAX_ATTENDEES = 200
MAX_REMINDERS = 5
MAX_REMINDER_MINUTES = 4 * 7 * 24 * 60  # four weeks
EVENT_TYPES = [choice for choice, _ in CalendarEvent.TYPE_CHOICES]
PROVIDERS = [choice for choice, _ in CalendarEvent.PROVIDER_CHOICES]
RSVP_CHOICES = [MeetingAttendee.ACCEPTED, MeetingAttendee.DECLINED, MeetingAttendee.TENTATIVE]


class EventWriteSerializer(serializers.Serializer):
    title = PlainTextField(multiline=False, max_length=255)
    event_type = serializers.ChoiceField(choices=EVENT_TYPES, required=False)
    date = serializers.DateField()
    start_time = serializers.TimeField(required=False)
    end_time = serializers.TimeField(required=False)
    all_day = serializers.BooleanField(required=False)
    timezone = serializers.CharField(max_length=64, required=False)
    description = PlainTextField(max_length=5000, required=False, allow_blank=True)
    location = PlainTextField(multiline=False, max_length=255, required=False, allow_blank=True)
    recurrence = serializers.CharField(max_length=200, required=False, allow_blank=True)
    reminders = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=MAX_REMINDER_MINUTES),
        max_length=MAX_REMINDERS,
        required=False,
    )
    team_id = serializers.IntegerField(required=False, allow_null=True)
    attendee_ids = serializers.ListField(
        child=serializers.UUIDField(), max_length=MAX_ATTENDEES, required=False
    )
    conference_provider = serializers.ChoiceField(choices=PROVIDERS, required=False)
    join_url = serializers.CharField(max_length=500, required=False, allow_blank=True)
    passcode = PlainTextField(multiline=False, max_length=32, required=False, allow_blank=True)

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError({"detail": "Expected a JSON object."})
        unknown = sorted(set(data) - set(self.fields))
        if unknown:
            raise serializers.ValidationError({key: ["Unknown field."] for key in unknown})
        return super().to_internal_value(data)

    def validate_timezone(self, value):
        try:
            get_zone(value)
        except RecurrenceError:
            raise serializers.ValidationError("Use an IANA time zone, like Africa/Lagos.")
        return value

    def validate_reminders(self, value):
        return sorted(set(value))

    def validate_team_id(self, value):
        if value is None:
            return None
        team = Team.objects.filter(id=value).first()
        # Same rule as GET /api/teams/: members and the team's creator.
        is_member = team and (
            team.created_by_id == self.user.id
            or TeamMember.objects.filter(team=team, user=self.user).exists()
        )
        from users.directory_views import is_admin

        if not team or not (is_member or is_admin(self.user)):
            raise serializers.ValidationError("Team not found.")
        return team

    def validate_attendee_ids(self, value):
        from users.directory_views import directory_scope

        ids = list(dict.fromkeys(value))
        visible = set(directory_scope(self.user).filter(id__in=ids).values_list("id", flat=True))
        hidden = [str(uid) for uid in ids if uid not in visible]
        if hidden:
            raise serializers.ValidationError(f"Unknown user id(s): {', '.join(hidden)}")
        return [uid for uid in ids if uid != self.user.id]

    def validate(self, attrs):
        instance = self.instance

        def current(name, default=None):
            if name in attrs:
                return attrs[name]
            return getattr(instance, name, default) if instance is not None else default

        errors = {}
        all_day = current("all_day", False)
        if all_day:
            attrs.setdefault("start_time", _time(0, 0))
            attrs.setdefault("end_time", _time(23, 59, 59))
        start, end = current("start_time"), current("end_time")
        if start is None:
            errors["start_time"] = ["This field is required."]
        if end is None:
            errors["end_time"] = ["This field is required."]
        if start is not None and end is not None and not all_day and end == start:
            errors["end_time"] = ["End time must differ from the start time."]

        tz_name = current("timezone", "UTC") or "UTC"
        if "recurrence" in attrs or "all_day" in attrs or "timezone" in attrs:
            raw = current("recurrence", "")
            if raw:
                try:
                    attrs["recurrence"] = parse_rule(raw, all_day=all_day, tz_name=tz_name).to_string()
                except RecurrenceError as exc:
                    errors["recurrence"] = [str(exc)]

        provider = attrs.get("conference_provider")
        join_url = attrs.get("join_url")
        if join_url:
            if provider is None:
                provider = provider_for_url(join_url) or current(
                    "conference_provider", CalendarEvent.PROVIDER_NONE
                )
            if provider == CalendarEvent.PROVIDER_NONE:
                errors["join_url"] = ["Pick the meeting provider (Zoom, Google Meet or Teams)."]
            else:
                try:
                    attrs["join_url"] = validate_join_url(join_url, provider)
                    attrs["conference_provider"] = provider
                except ValueError as exc:
                    errors["join_url"] = [str(exc)]
        if attrs.get("conference_provider") == CalendarEvent.PROVIDER_NONE:
            attrs["join_url"] = ""
            attrs["passcode"] = ""

        if errors:
            raise serializers.ValidationError(errors)
        return attrs


def _person(user):
    from chat.serializers import display_name, initials

    name = display_name(user)
    return {"id": str(user.id), "name": name, "initials": initials(name)}


def event_data(event, viewer, *, occurrence=None, extra=None):
    """API shape of a calendar event (or one occurrence of a recurring one).

    The first eight keys are the original V1 shape, so existing clients keep
    working; ``date`` is the occurrence's local date when expanded.
    """
    attendees = list(event.attendees.all())
    mine = next((a for a in attendees if a.user_id == viewer.id), None)
    is_organizer = event.owner_id == viewer.id
    data = {
        "id": event.id,
        "title": event.title,
        "event_type": event.event_type,
        "date": (occurrence[0] if occurrence else event.date).isoformat(),
        "start_time": event.start_time.isoformat(),
        "end_time": event.end_time.isoformat(),
        "created_at": event.created_at.isoformat(),
        "updated_at": event.updated_at.isoformat(),
        "description": event.description,
        "location": event.location,
        "timezone": event.timezone,
        "all_day": event.all_day,
        "recurrence": event.recurrence,
        "is_recurring": bool(event.recurrence),
        "series_date": event.date.isoformat(),
        "reminders": event.reminders or [],
        "team_id": event.team_id,
        "organizer": _person(event.owner),
        "is_organizer": is_organizer,
        "my_response": (
            MeetingAttendee.ACCEPTED if is_organizer else (mine.response_status if mine else None)
        ),
        "conferencing": {
            "provider": event.conference_provider,
            "join_url": event.join_url or None,
            "meeting_id": event.conference_id or None,
            "passcode": event.conference_passcode or None,
            "managed": bool(event.conference_id),
        },
        "attendee_count": len(attendees),
        "attendees": [
            {
                **_person(a.user),
                "response_status": a.response_status,
                "is_organizer": a.is_organizer,
                "attended": a.attended,
                "responded_at": a.responded_at.isoformat() if a.responded_at else None,
            }
            for a in attendees
        ],
    }
    if occurrence:
        data["occurrence_key"] = f"{event.id}:{occurrence[0].isoformat()}"
        data["occurrence_start"] = occurrence[1].isoformat()
        data["occurrence_end"] = occurrence[2].isoformat()
    if extra:
        data.update(extra)
    return data
