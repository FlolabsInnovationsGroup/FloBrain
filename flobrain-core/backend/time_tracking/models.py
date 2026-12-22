
import uuid

from decimal import ROUND_HALF_UP, Decimal

from django.db import models
from django.db.models import F, Q


class TimeEntry(models.Model):
    """
    Records time spent working on a Task, Calendar To-Do,
    Calendar Event, or an independent activity.

    A running entry has no end_time or duration.
    A completed entry has both end_time and duration.
    """

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"

    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="time_entries",
    )

    # Existing FloBrain Task relationship (preserved).
    task = models.ForeignKey(
        "tasks.Task",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="time_entries",
    )

    # Existing Calendar To-Do relationship.
    todo = models.ForeignKey(
        "calendar_app.Todo",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="time_entries",
    )

    # Existing Calendar Event relationship.
    calendar_event = models.ForeignKey(
        "calendar_app.CalendarEvent",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="time_entries",
    )

    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="time_entries",
    )

    # Optional Flo-Chat room the session was spent in (e.g. a team room).
    room = models.ForeignKey(
        "chat.ChatRoom",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="time_entries",
    )

    # What the member typed when the work is not an existing task
    # ("+ Enter task by hand").
    task_label = models.CharField(max_length=255, blank=True, default="")

    source = models.CharField(
        max_length=10,
        choices=[("timer", "Timer"), ("manual", "Manual")],
        default="timer",
    )

    start_time = models.DateTimeField()
    end_time = models.DateTimeField(null=True, blank=True)
    # Worked seconds: wall-clock time minus paused time.
    duration = models.PositiveIntegerField(null=True, blank=True)

    # Pause/resume (Kimai has no native pause: every worked stretch is a
    # TimeSegment, mirrored to Kimai as its own timesheet).
    paused_at = models.DateTimeField(null=True, blank=True)
    paused_seconds = models.PositiveIntegerField(default=0)

    description = models.TextField(blank=True, default="")

    # Kimai sync bookkeeping (FloBrain stays the source of truth).
    kimai_pending = models.BooleanField(default=False, db_index=True)
    kimai_attempts = models.PositiveSmallIntegerField(default=0)
    kimai_error = models.CharField(max_length=500, blank=True, default="")
    kimai_next_attempt_at = models.DateTimeField(null=True, blank=True)
    kimai_synced_at = models.DateTimeField(null=True, blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.RUNNING,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "time_entries"
        ordering = ["-start_time", "-id"]

        indexes = [
            models.Index(
                fields=["user", "start_time"],
                name="time_entry_user_start_idx",
            ),
            models.Index(
                fields=["task", "start_time"],
                name="time_entry_task_start_idx",
            ),
            models.Index(
                fields=["todo", "start_time"],
                name="time_entry_todo_start_idx",
            ),
            models.Index(
                fields=["calendar_event", "start_time"],
                name="time_entry_event_start_idx",
            ),
        ]

        constraints = [
            # One running timer per user.
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(status="running"),
                name="time_entry_one_running_per_user",
            ),

            # Running entries have no end_time or duration.
            # Completed entries must have both.
            models.CheckConstraint(
                condition=(
                    Q(
                        status="running",
                        end_time__isnull=True,
                        duration__isnull=True,
                    )
                    | Q(
                        status="completed",
                        end_time__isnull=False,
                        duration__isnull=False,
                    )
                ),
                name="time_entry_status_consistency",
            ),

            # End time cannot be earlier than start time.
            models.CheckConstraint(
                condition=(
                    Q(end_time__isnull=True)
                    | Q(end_time__gte=F("start_time"))
                ),
                name="time_entry_end_after_start",
            ),

            # An entry can reference at most one work item.
            models.CheckConstraint(
                condition=(
                    Q(task__isnull=True) | Q(todo__isnull=True)
                )
                & (
                    Q(task__isnull=True)
                    | Q(calendar_event__isnull=True)
                )
                & (
                    Q(todo__isnull=True)
                    | Q(calendar_event__isnull=True)
                ),
                name="time_entry_single_work_item",
            ),

            # Only a running entry can be paused.
            models.CheckConstraint(
                condition=Q(paused_at__isnull=True) | Q(status="running"),
                name="time_entry_pause_only_running",
            ),
        ]

    @property
    def is_running(self):
        return self.status == self.Status.RUNNING

    @property
    def is_paused(self):
        return self.is_running and self.paused_at is not None

    def worked_seconds(self, now):
        """Seconds worked so far (pauses excluded)."""
        end = self.end_time or self.paused_at or now
        total = int((end - self.start_time).total_seconds()) - self.paused_seconds
        return max(0, total)

    def __str__(self):
        if self.task_id:
            item = f"task {self.task_id}"
        elif self.todo_id:
            item = f"todo {self.todo_id}"
        elif self.calendar_event_id:
            item = f"event {self.calendar_event_id}"
        else:
            item = "independent session"

        state = (
            "running"
            if self.is_running
            else f"{self.duration}s"
        )

        return f"{self.user_id} on {item} ({state})"


class TimeSegment(models.Model):
    """
    One uninterrupted stretch of work inside a TimeEntry.

    A paused-and-resumed session has several segments. Each segment is
    one Kimai timesheet, so Kimai's own totals exclude the pauses.
    """

    entry = models.ForeignKey(
        TimeEntry,
        on_delete=models.CASCADE,
        related_name="segments",
    )
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)

    kimai_id = models.PositiveIntegerField(null=True, blank=True, unique=True)
    # True when Kimai does not match this row yet. ``revision`` goes up on
    # every change so a sync only clears the flag for what it actually sent.
    kimai_dirty = models.BooleanField(default=True)
    revision = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "time_segments"
        ordering = ["started_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(ended_at__isnull=True) | Q(ended_at__gte=F("started_at")),
                name="time_segment_end_after_start",
            ),
        ]

    def __str__(self):
        return f"segment {self.id} of entry {self.entry_id}"


class KimaiTombstone(models.Model):
    """A Kimai timesheet that still has to be deleted in Kimai."""

    kimai_id = models.PositiveIntegerField(unique=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "kimai_tombstones"


class KimaiLink(models.Model):
    """Maps a FloBrain record to its Kimai counterpart."""

    KIND_USER = "user"
    KIND_CUSTOMER = "customer"
    KIND_PROJECT = "project"
    KIND_ACTIVITY = "activity"

    kind = models.CharField(
        max_length=10,
        choices=[
            (KIND_USER, "User"),
            (KIND_CUSTOMER, "Customer"),
            (KIND_PROJECT, "Project"),
            (KIND_ACTIVITY, "Activity"),
        ],
    )
    # FloBrain id (user UUID, team id, project id, or a fixed key).
    local_id = models.CharField(max_length=64)
    kimai_id = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "kimai_links"
        constraints = [
            models.UniqueConstraint(fields=["kind", "local_id"], name="kimai_link_unique_local"),
            models.UniqueConstraint(fields=["kind", "kimai_id"], name="kimai_link_unique_remote"),
        ]

    def __str__(self):
        return f"{self.kind} {self.local_id} -> kimai {self.kimai_id}"


class TimeGoal(models.Model):
    """
    A member's time goal (Timer > Goals).

    A goal measures completed time entries in an inclusive date range. The
    modern shape is scope-based:

    - general: all of the user's entries;
    - project: entries linked to `project`;
    - task: entries linked to `task`.

    Older deadline/weekly/monthly goals predate `scope` and `start_date`;
    `goals.goal_window()` still derives their range so they keep working.
    """

    SCOPE_GENERAL = "general"
    SCOPE_PROJECT = "project"
    SCOPE_TASK = "task"
    SCOPE_CHOICES = [
        (SCOPE_GENERAL, "General"),
        (SCOPE_PROJECT, "Project"),
        (SCOPE_TASK, "Task"),
    ]

    PERIOD_DEADLINE = "deadline"
    PERIOD_WEEKLY = "weekly"
    PERIOD_MONTHLY = "monthly"
    PERIOD_CHOICES = [
        (PERIOD_DEADLINE, "Deadline"),
        (PERIOD_WEEKLY, "Weekly"),
        (PERIOD_MONTHLY, "Monthly"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey("users.User", on_delete=models.CASCADE, related_name="time_goals")
    title = models.CharField(max_length=120)
    scope = models.CharField(max_length=10, choices=SCOPE_CHOICES, default=SCOPE_GENERAL)
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="time_goals",
    )
    task = models.ForeignKey(
        "tasks.Task",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="time_goals",
    )
    # Both fields hold the same target; target_seconds is the original
    # deadline/weekly/monthly storage and is kept in sync in save().
    target_seconds = models.PositiveIntegerField(null=True, blank=True)
    target_hours = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    # Inclusive range for scope-based goals. Legacy period goals leave these
    # null and derive a rolling window instead.
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    note = models.TextField(blank=True, default="")
    period = models.CharField(max_length=10, choices=PERIOD_CHOICES, default=PERIOD_DEADLINE)
    # Deadline goals only. Tracking counts from created_at to the deadline.
    deadline = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "time_goals"
        ordering = ["-created_at"]
        constraints = [
            # A deadline goal needs a deadline (legacy) or an explicit range.
            models.CheckConstraint(
                condition=(
                    Q(period="deadline", deadline__isnull=False)
                    | Q(
                        period="deadline",
                        start_date__isnull=False,
                        end_date__isnull=False,
                    )
                    | ~Q(period="deadline")
                ),
                name="time_goal_deadline_required",
            ),
            models.CheckConstraint(
                condition=(
                    Q(end_date__isnull=True)
                    | Q(start_date__isnull=True)
                    | Q(end_date__gte=F("start_date"))
                ),
                name="time_goal_end_after_start",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.target_hours is None and self.target_seconds is not None:
            self.target_hours = (Decimal(self.target_seconds) / 3600).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        elif self.target_hours is not None:
            self.target_seconds = int(
                (Decimal(self.target_hours) * 3600).to_integral_value(
                    rounding=ROUND_HALF_UP
                )
            )
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title
