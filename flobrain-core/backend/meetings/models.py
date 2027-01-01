from django.db import models


class MeetingReminder(models.Model):
    """A personal reminder for one user and one meeting occurrence."""

    MINUTES_BEFORE = (5, 10, 15, 30)

    event = models.ForeignKey(
        "calendar_app.CalendarEvent",
        on_delete=models.CASCADE,
        related_name="meeting_reminders",
    )
    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="meeting_reminders",
    )
    occurrence_start = models.DateTimeField()
    minutes_before = models.PositiveSmallIntegerField(default=10)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "meeting_reminders"
        constraints = [
            models.UniqueConstraint(
                fields=["event", "user", "occurrence_start"],
                name="meeting_reminder_unique_occurrence",
            ),
            models.CheckConstraint(
                condition=models.Q(minutes_before__in=[5, 10, 15, 30]),
                name="meeting_reminder_minutes_before_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["occurrence_start"],
                name="meeting_reminder_occ_idx",
            ),
        ]

    def __str__(self):
        return (
            f"Reminder for user {self.user_id} "
            f"event {self.event_id} at {self.occurrence_start}"
        )


class MeetingRecording(models.Model):
    """A private recording for one occurrence of a meeting."""

    SUMMARY_PENDING = "pending"
    SUMMARY_READY = "ready"
    SUMMARY_FAILED = "failed"

    SUMMARY_STATUS_CHOICES = [
        (SUMMARY_PENDING, "Pending"),
        (SUMMARY_READY, "Ready"),
        (SUMMARY_FAILED, "Failed"),
    ]

    event = models.ForeignKey(
        "calendar_app.CalendarEvent",
        on_delete=models.CASCADE,
        related_name="recordings",
    )
    occurrence_start = models.DateTimeField()

    host = models.ForeignKey(
        "users.User",
        on_delete=models.PROTECT,
        related_name="hosted_meeting_recordings",
    )
    team = models.ForeignKey(
        "teams.Team",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="meeting_recordings",
    )

    recorded_at = models.DateTimeField(db_index=True)
    duration_seconds = models.PositiveIntegerField(default=0)
    participant_count = models.PositiveIntegerField(default=0)

    # Relative key in Django's configured private default storage.
    storage_key = models.CharField(max_length=1024, unique=True)
    transcript_key = models.CharField(
        max_length=1024,
        blank=True,
        default="",
    )

    summary = models.TextField(blank=True, default="")
    summary_status = models.CharField(
        max_length=12,
        choices=SUMMARY_STATUS_CHOICES,
        default=SUMMARY_PENDING,
        db_index=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "meeting_recordings"
        ordering = ["-recorded_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "occurrence_start"],
                name="meeting_recording_unique_occurrence",
            ),
        ]
        indexes = [
            models.Index(
                fields=["team", "recorded_at"],
                name="mtg_rec_team_date_idx",
            ),
            models.Index(
                fields=["event", "recorded_at"],
                name="mtg_rec_event_date_idx",
            ),
        ]

    def __str__(self):
        return f"Recording {self.pk} for meeting {self.event_id}"