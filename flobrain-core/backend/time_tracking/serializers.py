
from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from flobrain.sanitize import PlainTextField

from calendar_app.models import CalendarEvent, Todo
from projects.models import Project
from tasks.models import Task

from .goals import (
    goal_hours,
    goal_label,
    goal_note,
    goal_percent,
    goal_status,
    goal_window,
)
from .models import TimeEntry, TimeGoal


class TimeEntrySerializer(serializers.ModelSerializer):
    """
    Serializer for the existing /api/time/ endpoints.

    Keeps the old response field names for backward compatibility.
    """

    task_id = serializers.IntegerField(read_only=True)
    task_title = serializers.CharField(
        source="task.title",
        read_only=True,
        allow_null=True,
    )
    board_id = serializers.IntegerField(
        source="task.board_id",
        read_only=True,
        allow_null=True,
    )
    board_name = serializers.CharField(
        source="task.board.name",
        read_only=True,
        allow_null=True,
    )
    project_id = serializers.IntegerField(read_only=True)
    project_name = serializers.SerializerMethodField()

    started_at = serializers.DateTimeField(
        source="start_time",
        read_only=True,
    )
    stopped_at = serializers.DateTimeField(
        source="end_time",
        read_only=True,
        allow_null=True,
    )
    duration_seconds = serializers.IntegerField(
        source="duration",
        read_only=True,
        allow_null=True,
    )

    is_running = serializers.BooleanField(read_only=True)
    is_paused = serializers.BooleanField(read_only=True)
    state = serializers.SerializerMethodField()
    title = serializers.SerializerMethodField()
    room_id = serializers.IntegerField(read_only=True, allow_null=True)
    room_name = serializers.SerializerMethodField()
    paused_at = serializers.DateTimeField(read_only=True, allow_null=True)
    paused_seconds = serializers.IntegerField(read_only=True)
    elapsed_seconds = serializers.SerializerMethodField()
    kimai_sync = serializers.SerializerMethodField()

    class Meta:
        model = TimeEntry
        fields = [
            "id",
            "task_id",
            "task_title",
            "task_label",
            "title",
            "description",
            "board_id",
            "board_name",
            "project_id",
            "project_name",
            "room_id",
            "room_name",
            "source",
            "started_at",
            "stopped_at",
            "duration_seconds",
            "elapsed_seconds",
            "paused_at",
            "paused_seconds",
            "is_running",
            "is_paused",
            "state",
            "kimai_sync",
        ]
        read_only_fields = fields

    def get_project_name(self, obj):
        return obj.project.name if obj.project_id else None

    def get_room_name(self, obj):
        return obj.room.title if obj.room_id else None

    def get_title(self, obj):
        if obj.task_id:
            return obj.task.title
        return obj.task_label or obj.description[:80] or "Untitled session"

    def get_state(self, obj):
        if not obj.is_running:
            return "stopped"
        return "paused" if obj.paused_at else "running"

    def get_elapsed_seconds(self, obj):
        """Worked seconds so far; the UI ticks it forward while running."""
        return obj.worked_seconds(timezone.now())

    def get_kimai_sync(self, obj):
        from .kimai.client import kimai_enabled

        if not kimai_enabled():
            return "disabled"
        if not obj.kimai_pending:
            return "synced"
        if obj.kimai_attempts and obj.kimai_next_attempt_at is None:
            return "failed"
        return "pending"


class StartTimerSerializer(serializers.Serializer):
    """
    POST /api/time/start/.

    Pick an assigned task (``task_id``) or type what you are working on
    (``task_label``); ``description``, ``room_id`` and ``project_id`` are
    optional.
    """

    task_id = serializers.IntegerField(required=False, allow_null=True)
    task_label = PlainTextField(multiline=False, max_length=255, required=False, allow_blank=True)
    description = PlainTextField(max_length=2000, required=False, allow_blank=True)
    room_id = serializers.IntegerField(required=False, allow_null=True)
    project_id = serializers.IntegerField(required=False, allow_null=True)

    def validate(self, attrs):
        # Unknown keys (e.g. a client-sent start time) are ignored: the
        # server always sets the start time.
        if not attrs.get("task_id") and not attrs.get("task_label") and not attrs.get("description"):
            raise serializers.ValidationError({
                "task_id": ["Pick a task, or type what you are working on."],
            })
        return attrs


class SessionUpdateSerializer(serializers.Serializer):
    """PATCH /api/time/current/ and PATCH /api/time/entries/{id}/."""

    task_id = serializers.IntegerField(required=False, allow_null=True)
    task_label = PlainTextField(multiline=False, max_length=255, required=False, allow_blank=True)
    description = PlainTextField(max_length=2000, required=False, allow_blank=True)
    room_id = serializers.IntegerField(required=False, allow_null=True)
    project_id = serializers.IntegerField(required=False, allow_null=True)
    # Completed entries only.
    start_time = serializers.DateTimeField(required=False)
    end_time = serializers.DateTimeField(required=False)

    def validate(self, attrs):
        unknown = set(self.initial_data) - set(self.fields)
        if unknown:
            raise serializers.ValidationError({key: ["Unknown field."] for key in sorted(unknown)})
        if not attrs:
            raise serializers.ValidationError({"detail": ["Nothing to update."]})
        return attrs


class ManualEntrySerializer(serializers.Serializer):
    """
    POST /api/time/entries/ ("Log time").

    Either ``start_time``/``end_time`` (ISO date-times) or ``date`` with
    ``start``/``end`` clock times (``HH:MM``) in the report time zone.
    """

    task_id = serializers.IntegerField(required=False, allow_null=True)
    task_label = PlainTextField(multiline=False, max_length=255, required=False, allow_blank=True)
    description = PlainTextField(max_length=2000, required=False, allow_blank=True)
    room_id = serializers.IntegerField(required=False, allow_null=True)
    project_id = serializers.IntegerField(required=False, allow_null=True)
    start_time = serializers.DateTimeField(required=False)
    end_time = serializers.DateTimeField(required=False)
    date = serializers.DateField(required=False)
    start = serializers.TimeField(required=False, format="%H:%M")
    end = serializers.TimeField(required=False, format="%H:%M")

    def validate(self, attrs):
        from datetime import datetime

        from .periods import get_report_timezone

        unknown = set(self.initial_data) - set(self.fields)
        if unknown:
            raise serializers.ValidationError({key: ["Unknown field."] for key in sorted(unknown)})
        if not attrs.get("task_id") and not attrs.get("task_label") and not attrs.get("description"):
            raise serializers.ValidationError({
                "task_id": ["Pick a task, or type what you worked on."],
            })

        if attrs.get("date") is not None:
            if attrs.get("start") is None or attrs.get("end") is None:
                raise serializers.ValidationError({"start": ["Start and end times are required."]})
            tz = get_report_timezone()
            attrs["start_time"] = datetime.combine(attrs["date"], attrs["start"], tzinfo=tz)
            attrs["end_time"] = datetime.combine(attrs["date"], attrs["end"], tzinfo=tz)
        elif attrs.get("start_time") is None or attrs.get("end_time") is None:
            raise serializers.ValidationError({
                "start_time": ["Give start_time and end_time, or date with start and end."],
            })
        for key in ("date", "start", "end"):
            attrs.pop(key, None)
        return attrs


class TimeGoalSerializer(serializers.ModelSerializer):
    """
    Reads and writes scope-based goals.

    The original deadline/weekly/monthly fields are still accepted so existing
    clients (and stored goals) keep working. Reading needs goals from
    `goals.goals_with_progress()`, which adds `tracked_seconds`.
    """

    title = PlainTextField(multiline=False, max_length=120)
    project_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    project_name = serializers.CharField(source="project.name", read_only=True, default=None)
    task_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    task_title = serializers.CharField(source="task.title", read_only=True, default=None)
    target_hours = serializers.DecimalField(
        max_digits=7,
        decimal_places=2,
        min_value=Decimal("0.01"),
        max_value=Decimal("1000"),
        coerce_to_string=False,
    )
    tracked_seconds = serializers.IntegerField(read_only=True)
    tracked_hours = serializers.SerializerMethodField()
    percent = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    # Legacy response fields kept so the older Timer screen keeps rendering.
    progress = serializers.SerializerMethodField()
    date_label = serializers.SerializerMethodField()

    class Meta:
        model = TimeGoal
        fields = [
            "id",
            "title",
            "scope",
            "project_id",
            "project_name",
            "task_id",
            "task_title",
            "target_hours",
            "target_seconds",
            "start_date",
            "end_date",
            "note",
            "period",
            "deadline",
            "created_at",
            "tracked_seconds",
            "tracked_hours",
            "percent",
            "progress",
            "status",
            "date_label",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "target_seconds",
            "tracked_seconds",
            "tracked_hours",
            "percent",
            "progress",
            "status",
            "date_label",
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Legacy goals have no stored note; keep showing their generated text.
        data["note"] = goal_note(instance)
        return data

    def get_tracked_hours(self, goal):
        return goal_hours(getattr(goal, "tracked_seconds", 0))

    def get_percent(self, goal):
        return goal_percent(getattr(goal, "tracked_seconds", 0), goal.target_hours)

    def get_status(self, goal):
        start, end = goal_window(goal)
        return goal_status(
            getattr(goal, "tracked_seconds", 0),
            goal.target_hours,
            start,
            end,
        )

    def get_progress(self, goal):
        return min(100, int(self.get_percent(goal)))

    def get_date_label(self, goal):
        return goal_label(goal)

    def validate(self, attrs):
        instance = self.instance

        def effective(name):
            if name in attrs:
                return attrs[name]
            return getattr(instance, name, None) if instance else None

        project_id = effective("project_id")
        task_id = effective("task_id")

        if "scope" in attrs:
            scope = attrs["scope"]
        elif instance is not None:
            scope = instance.scope
        elif task_id is not None:
            scope = TimeGoal.SCOPE_TASK
        elif project_id is not None:
            scope = TimeGoal.SCOPE_PROJECT
        else:
            scope = TimeGoal.SCOPE_GENERAL

        scope_changed = instance is not None and scope != instance.scope

        if project_id is not None and task_id is not None and scope_changed:
            raise serializers.ValidationError(
                {"detail": "A goal can be linked to only one project or task."}
            )

        if scope == TimeGoal.SCOPE_PROJECT:
            if "task_id" in attrs and attrs["task_id"] is not None:
                raise serializers.ValidationError(
                    {"task_id": "A project goal cannot be linked to a task."}
                )
            if project_id is None:
                raise serializers.ValidationError(
                    {"project_id": "A project goal requires a project."}
                )
            # Only send the link when it has to change, so a goal remains
            # editable after its owner loses access to the project.
            if instance is None or scope_changed or "project_id" in attrs:
                attrs["project_id"] = project_id
            if instance is not None and instance.task_id is not None:
                attrs["task_id"] = None
        elif scope == TimeGoal.SCOPE_TASK:
            if "project_id" in attrs and attrs["project_id"] is not None:
                raise serializers.ValidationError(
                    {"project_id": "A task goal cannot be linked to a project."}
                )
            if task_id is None:
                raise serializers.ValidationError(
                    {"task_id": "A task goal requires a task."}
                )
            if instance is None or scope_changed or "task_id" in attrs:
                attrs["task_id"] = task_id
            if instance is not None and instance.project_id is not None:
                attrs["project_id"] = None
        elif scope == TimeGoal.SCOPE_GENERAL:
            if (
                ("project_id" in attrs and attrs["project_id"] is not None)
                or ("task_id" in attrs and attrs["task_id"] is not None)
            ):
                raise serializers.ValidationError(
                    {"detail": "A general goal cannot be linked to a project or task."}
                )
            if instance is not None and (instance.project_id or instance.task_id):
                attrs["project_id"] = None
                attrs["task_id"] = None

        attrs["scope"] = scope

        start_date = effective("start_date")
        end_date = effective("end_date")

        if (start_date is None) != (end_date is None):
            raise serializers.ValidationError(
                {"end_date": "Give both a start date and an end date."}
            )

        if start_date is not None and end_date is not None:
            if end_date < start_date:
                raise serializers.ValidationError(
                    {"end_date": "End date cannot be earlier than start date."}
                )
            # A date range is a deadline goal; the constraint needs a deadline.
            if "period" not in attrs and instance is None:
                attrs["period"] = TimeGoal.PERIOD_DEADLINE
            if attrs.get("period", effective("period")) == TimeGoal.PERIOD_DEADLINE:
                attrs["deadline"] = end_date
            return attrs

        # Legacy deadline/weekly/monthly goals without stored dates.
        period = attrs.get("period", effective("period") or TimeGoal.PERIOD_DEADLINE)
        deadline = attrs.get("deadline", effective("deadline"))

        if period == TimeGoal.PERIOD_DEADLINE:
            if deadline is None:
                raise serializers.ValidationError(
                    {"deadline": "Pick a deadline, or choose a weekly or monthly goal."}
                )
            if instance is None and deadline < timezone.localdate():
                raise serializers.ValidationError(
                    {"deadline": "The deadline cannot be in the past."}
                )
        elif "period" in attrs or ("deadline" in attrs and attrs["deadline"] is not None):
            attrs["deadline"] = None

        attrs["period"] = period
        return attrs


class TimeEntryAPISerializer(serializers.ModelSerializer):
    """
    Serializer for the new /api/time-entries/ endpoints.

    Supports:
    - Existing FloBrain Tasks
    - Calendar To-Dos
    - Calendar Events
    - Independent time entries
    - Running timers
    - Completed manual entries
    """

    task_id = serializers.PrimaryKeyRelatedField(
        source="task",
        queryset=Task.objects.all(),
        required=False,
        allow_null=True,
    )

    todo_id = serializers.PrimaryKeyRelatedField(
        source="todo",
        queryset=Todo.objects.all(),
        required=False,
        allow_null=True,
    )

    calendar_event_id = serializers.PrimaryKeyRelatedField(
        source="calendar_event",
        queryset=CalendarEvent.objects.all(),
        required=False,
        allow_null=True,
    )

    project_id = serializers.PrimaryKeyRelatedField(
        source="project",
        queryset=Project.objects.all(),
        required=False,
        allow_null=True,
    )

    task_title = serializers.CharField(
        source="task.title",
        read_only=True,
        allow_null=True,
    )

    todo_title = serializers.CharField(
        source="todo.title",
        read_only=True,
        allow_null=True,
    )

    calendar_event_title = serializers.CharField(
        source="calendar_event.title",
        read_only=True,
        allow_null=True,
    )

    project_name = serializers.CharField(
        source="project.name",
        read_only=True,
        allow_null=True,
    )

    is_running = serializers.BooleanField(read_only=True)

    class Meta:
        model = TimeEntry
        fields = [
            "id",
            "task_id",
            "task_title",
            "todo_id",
            "todo_title",
            "calendar_event_id",
            "calendar_event_title",
            "project_id",
            "project_name",
            "start_time",
            "end_time",
            "duration",
            "description",
            "status",
            "is_running",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "is_running",
        ]

        extra_kwargs = {
            "start_time": {"required": False},
            "end_time": {"required": False, "allow_null": True},
            "duration": {"required": False, "allow_null": True},
            "description": {"required": False},
            "status": {"required": False},
        }

    def validate(self, attrs):
        """
        Validate linked records and time-entry state.

        The authenticated user must be passed explicitly through
        serializer context because this project uses custom
        Bearer-token authentication.
        """

        user = self.context.get("user")

        if user is None:
            raise serializers.ValidationError(
                "Authenticated user context is required."
            )

        # Resolve effective relationships, including existing
        # relationships during PATCH.
        task = attrs.get(
            "task",
            getattr(self.instance, "task", None),
        )

        todo = attrs.get(
            "todo",
            getattr(self.instance, "todo", None),
        )

        calendar_event = attrs.get(
            "calendar_event",
            getattr(self.instance, "calendar_event", None),
        )

        attrs.get(
            "project",
            getattr(self.instance, "project", None),
        )

        # A time entry can be linked to at most one work item.
        linked_items = [
            item
            for item in (task, todo, calendar_event)
            if item is not None
        ]

        if len(linked_items) > 1:
            raise serializers.ValidationError({
                "detail": (
                    "A time entry can be linked to only one Task, "
                    "To-Do, or Calendar Event."
                )
            })

        # Calendar To-Dos must belong to the authenticated user.
        if todo is not None and todo.owner_id != user.id:
            raise serializers.ValidationError({
                "todo_id": "You do not have access to this To-Do."
            })

        # Calendar Events must belong to the authenticated user.
        if (
            calendar_event is not None
            and calendar_event.owner_id != user.id
        ):
            raise serializers.ValidationError({
                "calendar_event_id": (
                    "You do not have access to this Calendar Event."
                )
            })

        # Resolve effective time values.
        start_time = attrs.get(
            "start_time",
            getattr(self.instance, "start_time", None),
        )

        end_time = attrs.get(
            "end_time",
            getattr(self.instance, "end_time", None),
        )

        duration = attrs.get(
            "duration",
            getattr(self.instance, "duration", None),
        )

        status_value = attrs.get(
            "status",
            getattr(self.instance, "status", None),
        )

        # Infer the state for a new entry if the client did not
        # explicitly provide one.
        if status_value is None:
            if end_time is not None:
                status_value = TimeEntry.Status.COMPLETED
            else:
                status_value = TimeEntry.Status.RUNNING

            attrs["status"] = status_value

        # Validate the state value.
        valid_statuses = {
            TimeEntry.Status.RUNNING,
            TimeEntry.Status.COMPLETED,
        }

        if status_value not in valid_statuses:
            raise serializers.ValidationError({
                "status": "Invalid time entry status."
            })

        # Every entry must have a start time.
        if start_time is None:
            raise serializers.ValidationError({
                "start_time": "A start time is required."
            })

        # Validate the time range.
        if end_time is not None and end_time < start_time:
            raise serializers.ValidationError({
                "end_time": (
                    "End time cannot be earlier than start time."
                )
            })

        if status_value == TimeEntry.Status.RUNNING:
            if end_time is not None:
                raise serializers.ValidationError({
                    "end_time": (
                        "A running entry cannot have an end time."
                    )
                })

            if duration is not None:
                raise serializers.ValidationError({
                    "duration": (
                        "A running entry cannot have a duration."
                    )
                })

        elif status_value == TimeEntry.Status.COMPLETED:
            if end_time is None:
                raise serializers.ValidationError({
                    "end_time": (
                        "A completed entry must have an end time."
                    )
                })

            calculated_duration = int(
                (end_time - start_time).total_seconds()
            )

            if calculated_duration < 0:
                raise serializers.ValidationError({
                    "end_time": "Invalid time range."
                })

            # Only reject a mismatch when the client explicitly
            # supplied duration. During PATCH, an existing duration
            # should not prevent start_time/end_time from being edited.
            if (
                "duration" in attrs
                and attrs["duration"] is not None
                and attrs["duration"] != calculated_duration
            ):
                raise serializers.ValidationError({
                    "duration": (
                        "Duration must match the start and end times."
                    )
                })

            # Always calculate duration on the server.
            attrs["duration"] = calculated_duration

        return attrs