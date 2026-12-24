from rest_framework import serializers

from flobrain.sanitize import PlainTextField, SafeURLField, clean_text
from notion_sync import parsing
from notion_sync.models import NotionMasterclass

from .models import MasterclassAssignment


class _CleanTextOutputField(PlainTextField):
    """PlainTextField that also cleans on output.

    Names are already cleaned when the sync stores them, but rows can also be
    written by admin or fixtures; cleaning again on the way out guarantees no
    HTML/script ever reaches the frontend.
    """

    def to_representation(self, value):
        return clean_text(super().to_representation(value)) or ""


class _NotionURLOutputField(SafeURLField):
    """SafeURLField that, on output, only lets https notion.so / notion.com
    links through (same rule as the sync); anything else becomes ""."""

    def to_representation(self, value):
        return parsing.page_url({"url": super().to_representation(value) or ""})


class MasterclassSerializer(serializers.ModelSerializer):
    name = _CleanTextOutputField(required=False, allow_blank=True)
    # Link to the masterclass page in Notion ("" when unknown).
    url = _NotionURLOutputField(required=False, allow_blank=True)

    class Meta:
        model = NotionMasterclass
        fields = ["notion_id", "name", "url"]


class MasterclassAssignmentSerializer(serializers.ModelSerializer):
    masterclass = MasterclassSerializer(read_only=True)
    assigned_by_name = serializers.SerializerMethodField()

    class Meta:
        model = MasterclassAssignment
        fields = [
            "id",
            "masterclass",
            "assigned_by_name",
            "due_date",
            "status",
            "progress",
            "completed_at",
        ]

    def get_assigned_by_name(self, obj):
        if not obj.assigned_by:
            return None
        return clean_text(obj.assigned_by.username or obj.assigned_by.email)


class MasterclassAssignRequestSerializer(serializers.Serializer):
    user_ids = serializers.ListField(
        child=serializers.UUIDField(),
        min_length=1,
        max_length=100,
    )
    due_date = serializers.DateField(
        required=False,
        allow_null=True,
    )


class _StatusField(serializers.ChoiceField):
    """Accepts the spec values and, for old clients, the spaced spelling."""

    def to_internal_value(self, data):
        if isinstance(data, str):
            data = MasterclassAssignment.LEGACY_STATUS_ALIASES.get(data, data)
        return super().to_internal_value(data)


class MasterclassProgressSerializer(serializers.Serializer):
    status = _StatusField(
        choices=MasterclassAssignment.STATUS_CHOICES,
        # The default message echoes the submitted value back; keep user
        # input (possibly markup) out of error responses.
        error_messages={
            "invalid_choice": (
                "Status must be one of: not_started, in_progress, completed."
            ),
        },
    )
    progress = serializers.IntegerField(
        min_value=0,
        max_value=100,
    )

    def validate(self, attrs):
        # Status and progress must agree, otherwise the dashboard counts
        # (by status) and the progress bar (by percent) contradict each other.
        status_value = attrs["status"]
        progress_value = attrs["progress"]

        if (
            status_value == MasterclassAssignment.STATUS_COMPLETED
            and progress_value != 100
        ):
            raise serializers.ValidationError(
                "Completed masterclasses must have 100% progress."
            )
        if (
            status_value == MasterclassAssignment.STATUS_NOT_STARTED
            and progress_value != 0
        ):
            raise serializers.ValidationError(
                "Masterclasses not started must have 0% progress."
            )
        if (
            status_value == MasterclassAssignment.STATUS_IN_PROGRESS
            and progress_value == 100
        ):
            raise serializers.ValidationError(
                "Mark the masterclass completed to record 100% progress."
            )

        return attrs
