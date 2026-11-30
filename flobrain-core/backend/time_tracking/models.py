from django.db import models
from django.db.models import F, Q


class TimeEntry(models.Model):
    """
    One stretch of work on a task.

    A timer is a row with stopped_at = NULL. Stopping it fills stopped_at and
    duration_seconds together. Reports only count stopped entries.

    How an entry joins to everything a report needs (all many-to-one, so a
    join can never multiply rows):

        TimeEntry.user                       -> users.User
        TimeEntry.task                       -> tasks.Task
        TimeEntry.task.board                 -> tasks.Board
        TimeEntry.task.board.team            -> teams.Team   (NULL on personal boards)
        TimeEntry.project                    -> projects.Project (optional)

    Tasks and boards have no link to a project, so the project is recorded on
    the entry itself when the timer is started.
    """

    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="time_entries",
    )
    task = models.ForeignKey(
        "tasks.Task",
        on_delete=models.CASCADE,
        related_name="time_entries",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="time_entries",
    )
    started_at = models.DateTimeField()
    stopped_at = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "time_entries"
        ordering = ["-started_at", "-id"]
        indexes = [
            models.Index(
                fields=["user", "started_at"],
                name="time_entry_user_start_idx",
            ),
            models.Index(
                fields=["task", "started_at"],
                name="time_entry_task_start_idx",
            ),
        ]
        constraints = [
            # At most one running timer per user, enforced by the database so
            # two simultaneous start requests cannot both succeed.
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(stopped_at__isnull=True),
                name="time_entry_one_running_per_user",
            ),
            models.CheckConstraint(
                condition=(
                    Q(stopped_at__isnull=True, duration_seconds__isnull=True)
                    | Q(stopped_at__isnull=False, duration_seconds__isnull=False)
                ),
                name="time_entry_stop_fields_together",
            ),
            models.CheckConstraint(
                condition=Q(stopped_at__isnull=True)
                | Q(stopped_at__gte=F("started_at")),
                name="time_entry_stop_after_start",
            ),
        ]

    @property
    def is_running(self):
        return self.stopped_at is None

    def __str__(self):
        state = "running" if self.is_running else f"{self.duration_seconds}s"
        return f"{self.user_id} on task {self.task_id} ({state})"
