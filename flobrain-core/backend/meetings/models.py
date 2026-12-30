from django.db import models


class MeetingReminder(models.Model):
    """A personal reminder for one user and one meeting occurrence.

    This is not ``CalendarEvent.reminders``. That list is event-wide and the
    calendar sweep emails every non-declined attendee. A row here is only the
    signed-in user, and only the occurrence in ``occurrence_start``.
    """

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
            models.Index(fields=["occurrence_start"], name="meeting_reminder_occ_idx"),
        ]

    def __str__(self):
        return (
            f"Reminder for user {self.user_id} "
            f"event {self.event_id} at {self.occurrence_start}"
        )
