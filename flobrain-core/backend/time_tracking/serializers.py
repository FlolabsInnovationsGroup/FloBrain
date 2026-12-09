
from rest_framework import serializers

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

    class Meta:
        model = TimeEntry
        fields = [
            "id",
            "task_id",
            "task_title",
            "board_id",
            "board_name",
            "project_id",
            "project_name",
            "started_at",
            "stopped_at",
            "duration_seconds",
            "is_running",
        ]
        read_only_fields = fields

    def get_project_name(self, obj):
        return obj.project.name if obj.project_id else None


class StartTimerSerializer(serializers.Serializer):
    """Input serializer for the existing task timer endpoint."""

    task_id = serializers.IntegerField()
    project_id = serializers.IntegerField(
        required=False,
        allow_null=True,
    )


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