
from django.db import models


class CalendarEvent(models.Model):
    """A calendar entry: a personal life/work block or a meeting.

    ``date``/``start_time``/``end_time`` are wall-clock values in ``timezone``
    (IANA). ``recurrence`` holds an RFC 5545 RRULE value (without the
    ``RRULE:`` prefix); occurrences are expanded on read. ``owner`` is the
    organizer; invitees are ``MeetingAttendee`` rows.
    """

    TYPE_LIFE = "life"
    TYPE_WORK = "work"
    TYPE_MEETING = "meeting"
    TYPE_CHOICES = [(TYPE_LIFE, "Life"), (TYPE_WORK, "Work"), (TYPE_MEETING, "Meeting")]

    PROVIDER_NONE = "none"
    PROVIDER_ZOOM = "zoom"
    PROVIDER_GOOGLE_MEET = "google_meet"
    PROVIDER_TEAMS = "teams"
    PROVIDER_CHOICES = [
        (PROVIDER_NONE, "None"),
        (PROVIDER_ZOOM, "Zoom"),
        (PROVIDER_GOOGLE_MEET, "Google Meet"),
        (PROVIDER_TEAMS, "Microsoft Teams"),
    ]

    title = models.CharField(max_length=255)
    event_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default=TYPE_WORK)
    date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    owner = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="calendar_events",
    )
    description = models.TextField(blank=True, default="")
    location = models.CharField(max_length=255, blank=True, default="")
    timezone = models.CharField(max_length=64, default="UTC")
    all_day = models.BooleanField(default=False)
    recurrence = models.CharField(max_length=255, blank=True, default="")
    reminders = models.JSONField(default=list, blank=True)
    team = models.ForeignKey(
        "teams.Team",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="calendar_events",
    )
    conference_provider = models.CharField(
        max_length=20, choices=PROVIDER_CHOICES, default=PROVIDER_NONE
    )
    join_url = models.URLField(max_length=500, blank=True, default="")
    # Set only for meetings FloBrain created through the Zoom API.
    conference_id = models.CharField(max_length=64, blank=True, default="")
    conference_passcode = models.CharField(max_length=32, blank=True, default="")
    # RFC 5545 SEQUENCE: bumped when the time changes so calendar clients update.
    sequence = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "calendar_events"
        ordering = ["date", "start_time"]
        indexes = [models.Index(fields=["event_type", "date"], name="cal_event_type_date_idx")]

    def __str__(self):
        return f"{self.title} ({self.date})"


class MeetingAttendee(models.Model):
    """An invitee of a calendar event, with their RSVP and attendance."""

    NEEDS_ACTION = "needs_action"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    TENTATIVE = "tentative"
    RESPONSE_CHOICES = [
        (NEEDS_ACTION, "Needs action"),
        (ACCEPTED, "Accepted"),
        (DECLINED, "Declined"),
        (TENTATIVE, "Tentative"),
    ]

    event = models.ForeignKey(CalendarEvent, on_delete=models.CASCADE, related_name="attendees")
    user = models.ForeignKey(
        "users.User", on_delete=models.CASCADE, related_name="meeting_invitations"
    )
    response_status = models.CharField(
        max_length=20, choices=RESPONSE_CHOICES, default=NEEDS_ACTION
    )
    is_organizer = models.BooleanField(default=False)
    # None = not recorded yet; set by the organizer after the meeting.
    attended = models.BooleanField(null=True, blank=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "calendar_meeting_attendees"
        ordering = ["-is_organizer", "created_at"]
        constraints = [
            models.UniqueConstraint(fields=["event", "user"], name="calendar_attendee_unique_user"),
        ]
        indexes = [models.Index(fields=["user", "response_status"], name="cal_attendee_user_resp_idx")]

    def __str__(self):
        return f"{self.user_id} -> {self.event_id} ({self.response_status})"


class Todo(models.Model):
    title = models.CharField(max_length=255)
    completed = models.BooleanField(default=False)
    owner = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="todos",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "todos"
        ordering = ["completed", "-created_at"]

    def __str__(self):
        return self.title

class CalendarReminderLog(models.Model):
    """Tracks reminder emails sent for a specific event occurrence."""

    event = models.ForeignKey(
        CalendarEvent,
        on_delete=models.CASCADE,
        related_name="reminder_logs",
    )
    occurrence_start = models.DateTimeField()
    reminder_minutes = models.PositiveIntegerField()
    recipient_email = models.EmailField()
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "calendar_reminder_logs"
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "event",
                    "occurrence_start",
                    "reminder_minutes",
                    "recipient_email",
                ],
                name="calendar_reminder_once_per_recipient",
            ),
        ]
        indexes = [
            models.Index(
                fields=["event", "occurrence_start"],
                name="cal_reminder_event_occ_idx",
            ),
        ]

    def __str__(self):
        return (
            f"Reminder for event {self.event_id} "
            f"at {self.occurrence_start} to {self.recipient_email}"
        )