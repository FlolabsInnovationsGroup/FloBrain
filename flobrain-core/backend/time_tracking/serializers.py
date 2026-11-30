from rest_framework import serializers

from .models import TimeEntry


class TimeEntrySerializer(serializers.ModelSerializer):
    task_id = serializers.IntegerField(read_only=True)
    task_title = serializers.CharField(source="task.title", read_only=True)
    board_id = serializers.IntegerField(source="task.board_id", read_only=True)
    board_name = serializers.CharField(
        source="task.board.name", read_only=True
    )
    project_id = serializers.IntegerField(read_only=True)
    project_name = serializers.SerializerMethodField()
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
    task_id = serializers.IntegerField()
    project_id = serializers.IntegerField(required=False, allow_null=True)
