from rest_framework import serializers

from flobrain.sanitize import PlainTextField, SafeURLField
from notion_sync.models import NotionMasterclass

from .models import MasterclassAssignment


class MasterclassSerializer(serializers.ModelSerializer):
    name = PlainTextField(required=False, allow_blank=True)
    url = SafeURLField(required=False, allow_blank=True)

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
        return obj.assigned_by.username or obj.assigned_by.email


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


class MasterclassProgressSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=MasterclassAssignment.STATUS_CHOICES,
    )
    progress = serializers.IntegerField(
        min_value=0,
        max_value=100,
    )

    def validate(self, attrs):
        status_value = attrs["status"]
        progress_value = attrs["progress"]

        if status_value == MasterclassAssignment.STATUS_COMPLETED:
            if progress_value != 100:
                raise serializers.ValidationError(
                    "Completed masterclasses must have 100% progress."
                )

        return attrs