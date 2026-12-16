
from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from flobrain.sanitize import PlainTextField

from calendar_app.models import CalendarEvent, Todo
from projects.models import Project
from tasks.models import Task

from .models import TimeEntry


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


class TimeGoalSerializer(serializers.Serializer):
    title = PlainTextField(multiline=False, max_length=120)
    project_id = serializers.IntegerField(required=False, allow_null=True)
    target_hours = serializers.DecimalField(
        max_digits=6, decimal_places=2, min_value=Decimal("0.25"), max_value=Decimal("1000")
    )
    period = serializers.ChoiceField(choices=["deadline", "weekly", "monthly"], required=False)
    deadline = serializers.DateField(required=False, allow_null=True)

    def validate(self, attrs):
        unknown = set(self.initial_data) - set(self.fields)
        if unknown:
            raise serializers.ValidationError({key: ["Unknown field."] for key in sorted(unknown)})
        instance = self.instance
        period = attrs.get("period", getattr(instance, "period", None) or "deadline")
        deadline = attrs.get("deadline", getattr(instance, "deadline", None))
        if period == "deadline" and deadline is None:
            raise serializers.ValidationError({"deadline": ["Pick a deadline, or choose a weekly or monthly goal."]})
        if period != "deadline":
            attrs["deadline"] = None
        if (
            period == "deadline"
            and "deadline" in attrs
            and instance is None
            and deadline < timezone.localdate()
        ):
            raise serializers.ValidationError({"deadline": ["The deadline cannot be in the past."]})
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