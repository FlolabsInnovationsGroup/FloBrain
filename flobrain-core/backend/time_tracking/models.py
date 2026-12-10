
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

    start_time = models.DateTimeField()
    end_time = models.DateTimeField(null=True, blank=True)
    duration = models.PositiveIntegerField(null=True, blank=True)

    description = models.TextField(blank=True, default="")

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
        ]

    @property
    def is_running(self):
        return self.status == self.Status.RUNNING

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

class TimeGoal(models.Model):
    """
    A number of hours a user wants to track between two dates (inclusive).

    Progress is never stored: goals.goals_with_progress() computes it from
    the user's completed time entries.
    """

    class Scope(models.TextChoices):
        PROJECT = "project", "Project"
        TASK = "task", "Task"
        GENERAL = "general", "General"

    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="time_goals",
    )
    title = models.CharField(max_length=255)
    scope = models.CharField(max_length=20, choices=Scope.choices)

    # A goal has no meaning without the work it measures, so it is deleted
    # together with its project or task.
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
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

    target_hours = models.DecimalField(max_digits=6, decimal_places=2)
    start_date = models.DateField()
    end_date = models.DateField()
    note = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "time_goals"
        ordering = ["end_date", "id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(
                        scope="project",
                        project__isnull=False,
                        task__isnull=True,
                    )
                    | Q(
                        scope="task",
                        project__isnull=True,
                        task__isnull=False,
                    )
                    | Q(
                        scope="general",
                        project__isnull=True,
                        task__isnull=True,
                    )
                ),
                name="time_goal_scope_matches_link",
            ),
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="time_goal_end_not_before_start",
            ),
            models.CheckConstraint(
                condition=Q(target_hours__gt=0, target_hours__lte=1000),
                name="time_goal_target_hours_range",
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.target_hours}h)"
