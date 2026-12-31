"""``POST /api/v2/memory/context/`` request (10-RETRIEVAL-PLAN.md section 7)."""
from rest_framework import serializers

from flobrain.sanitize import PlainTextField
from universal_memory.api.serializers.imports import _NO_ECHO, RejectUnknownFieldsMixin


class ContextRequestSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    query = PlainTextField(max_length=2000)
    purpose = serializers.RegexField(r"^[a-z_]{1,48}$", required=False, default="answer_question",
                                     error_messages={"invalid": "Use lower-case letters and _."})
    scope = serializers.ChoiceField(choices=("personal", "organization"), error_messages=_NO_ECHO)
    org_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    room = serializers.IntegerField(required=False, allow_null=True)
    model = serializers.RegexField(r"^[\w.:/-]{1,100}$", required=False, default="",
                                   error_messages={"invalid": "Not a model id."})
    ceiling_tokens = serializers.IntegerField(min_value=1, max_value=200000, required=False, allow_null=True)

    def validate(self, data):
        if (data["scope"] == "organization") != bool(data.get("org_id")):
            raise serializers.ValidationError({"org_id": ["Give org_id with scope organization, and only then."]})
        if data.get("room") is not None:  # room spaces wait for ADR-021
            raise serializers.ValidationError({"room": ["Rooms cannot be read here yet."]})
        return data
