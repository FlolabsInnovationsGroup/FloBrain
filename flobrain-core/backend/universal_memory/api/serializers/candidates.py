"""Candidate review formats (S1.5, M3). Contract: ``03-CONTRACTS.md`` 2.2.

Nothing here can set status, owner, space (the owner's container), sensitivity or evidence.
``category`` is the area of life the app calls a "space".
"""
from rest_framework import serializers

from flobrain.sanitize import PlainTextField, PlainTextListField
from universal_memory.api.serializers.imports import _NO_ECHO, RejectUnknownFieldsMixin
from universal_memory.models import MemoryCandidate
from universal_memory.models.choices import MemoryKind

CLAIM_FIELDS = ("kind", "subject", "predicate", "value")


class _SpaceAndTags(RejectUnknownFieldsMixin, serializers.Serializer):
    tags = PlainTextListField(item_max_length=64, max_items=20, required=False)  # PROPOSED caps
    category = PlainTextField(max_length=64, multiline=False, required=False)
    space_is_new = serializers.BooleanField(required=False)


class CandidateEditSerializer(_SpaceAndTags):
    """PATCH: tags and the space. A wording change goes with approve, so M1 counts it as an edit."""

    def to_internal_value(self, data):
        if isinstance(data, dict) and (wording := sorted(set(data) & set(CLAIM_FIELDS))):
            raise serializers.ValidationError(
                {name: ["Send wording changes with approve, in edits."] for name in wording}
            )
        return super().to_internal_value(data)


class ApprovalEditsSerializer(_SpaceAndTags):
    kind = serializers.ChoiceField(choices=MemoryKind.choices, required=False, error_messages=_NO_ECHO)
    subject = PlainTextField(max_length=255, multiline=False, required=False)
    predicate = PlainTextField(max_length=255, multiline=False, required=False)
    value = PlainTextField(max_length=4000, required=False)


class ApproveSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    edits = ApprovalEditsSerializer(required=False)


class RejectSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    reason = PlainTextField(max_length=500, required=False)


class EmptySerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    pass


class CandidateSerializer(serializers.ModelSerializer):
    import_job_id = serializers.UUIDField(read_only=True)
    committed_memory_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = MemoryCandidate
        fields = (
            "id", "import_job_id", "status", "kind", "subject", "predicate", "value", "language",
            "category", "space_is_new", "tags", "claim_type", "confidence", "evidence", "recommended_action",
            "requires_review", "conflicts", "sensitivity", "committed_memory_id", "reviewed_at",
            "created_at", "updated_at",
        )
        read_only_fields = fields


class BatchDecisionSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    candidate_id = serializers.UUIDField()
    action = serializers.ChoiceField(choices=("approve", "reject", "skip", "defer"), error_messages=_NO_ECHO)
    edits = ApprovalEditsSerializer(required=False)
    reason = PlainTextField(max_length=500, required=False)

    def validate(self, data):
        if "edits" in data and data["action"] != "approve":
            raise serializers.ValidationError({"edits": ["Only an approval takes edits."]})
        if "reason" in data and data["action"] != "reject":
            raise serializers.ValidationError({"reason": ["Only a rejection takes a reason."]})
        return data


class BatchSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    decisions = BatchDecisionSerializer(many=True, allow_empty=False, max_length=200)  # PROPOSED cap


class SpaceSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    description = serializers.CharField()
    memory_count = serializers.IntegerField()
    created_at = serializers.DateTimeField()


class SpaceRenameSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    name = PlainTextField(max_length=64, multiline=False, required=False)
    description = PlainTextField(max_length=500, required=False, allow_blank=True)

    def validate(self, data):
        if not data:
            raise serializers.ValidationError({"name": ["Send a name or a description."]})
        return data
