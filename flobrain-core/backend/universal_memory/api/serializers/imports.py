"""Request serializers for the import API (S1.3, M3). Contract: ``03-CONTRACTS.md`` 2.1.

Hard rule: the backend assigns owner, space, sensitivity and permissions.
None of those are fields here, and any key a serializer does not declare is
rejected with a validation error, so a forged ``owner`` fails loudly instead
of being dropped silently (security test 3).

``content`` is imported text: it is stored as sent, minus invisible control
characters. HTML is NOT stripped, because evidence quotes are later checked
against this exact text (``03-CONTRACTS.md`` section 5, rule 2).
"""
import re

from django.conf import settings
from django.core.validators import MaxLengthValidator
from rest_framework import serializers

from flobrain.sanitize import PlainTextField, PlainTextListField
from universal_memory.models import ImportJob
from universal_memory.models.choices import MemoryKind, Provider

# Methods a client may start through POST {p}/imports/ (03-CONTRACTS.md 2.1); the
# other ImportJob.Method values are created by uploads, capture and proposals.
METHODS = (ImportJob.Method.PASTE, ImportJob.Method.TEXT, ImportJob.Method.MANUAL)

# Same set as flobrain.sanitize: control characters except \t, \n, \r.
# DRF's default choice error repeats the submitted value; ours does not.
_NO_ECHO = {"invalid_choice": "Not a valid choice."}
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class RejectUnknownFieldsMixin:
    """Fail validation on any key the serializer does not declare."""

    def to_internal_value(self, data):
        if isinstance(data, dict):
            unknown = sorted(set(data) - set(self.fields))
            if unknown:
                raise serializers.ValidationError(
                    {name: ["This field is not allowed."] for name in unknown}
                )
        return super().to_internal_value(data)


class ImportContentField(serializers.CharField):
    """Imported text: control characters removed, nothing else changed."""

    def __init__(self, **kwargs):
        kwargs.setdefault("trim_whitespace", False)
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        if isinstance(data, bool) or not isinstance(data, str):
            self.fail("invalid")
        value = _CONTROL_CHARS.sub("", super().to_internal_value(data))
        if not value.strip():
            self.fail("blank")
        return value


class ImportPolicySerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    require_review = serializers.BooleanField(required=False)
    allow_external_extraction = serializers.BooleanField(required=False)


class CandidateClaimSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    """A user-written memory for ``method="manual"`` (ADR-012).

    No ``claim_type``, ``confidence`` or ``evidence``: the backend sets them.
    VERIFY: the pack never spells out ``CandidateClaim``; fields follow section 5.
    """

    kind = serializers.ChoiceField(choices=MemoryKind.choices, error_messages=_NO_ECHO)
    subject = PlainTextField(max_length=255, multiline=False)
    predicate = PlainTextField(max_length=255, multiline=False)
    value = PlainTextField(max_length=4000)
    # PROPOSED caps: 20 tags of up to 64 characters.
    tags = PlainTextListField(item_max_length=64, max_items=20, required=False)


class CreateImportSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    """Body of ``POST {p}/imports/``."""

    method = serializers.ChoiceField(choices=METHODS, error_messages=_NO_ECHO)
    content = ImportContentField(required=False)
    title = PlainTextField(max_length=255, multiline=False, required=False)  # PROPOSED cap
    source_provider = serializers.ChoiceField(
        choices=Provider.choices, default=Provider.OTHER, error_messages=_NO_ECHO
    )
    policy = ImportPolicySerializer(required=False)
    claim = CandidateClaimSerializer(required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Read at construction so override_settings works in tests.
        cap = settings.UM_IMPORT_MAX_TEXT_CHARS
        content = self.fields["content"]
        content.max_length = cap
        content.validators.append(
            MaxLengthValidator(cap, message=f"Ensure this field has no more than {cap} characters.")
        )

    def validate(self, attrs):
        if attrs["method"] == "manual":
            if "content" in attrs:
                raise serializers.ValidationError({"content": ["Not allowed when method is 'manual'."]})
            if "claim" not in attrs:
                raise serializers.ValidationError({"claim": ["This field is required when method is 'manual'."]})
        else:
            if "claim" in attrs:
                raise serializers.ValidationError({"claim": ["Only allowed when method is 'manual'."]})
            if "content" not in attrs:
                raise serializers.ValidationError({"content": ["This field is required."]})
        return attrs


_COUNT_KEYS = ("candidates", "approved", "applied", "skipped", "rejected", "conflicted", "failed")
_PROGRESS_KEYS = ("total", "processed", "succeeded", "skipped", "failed")
_POLICY_KEYS = ("require_review", "allow_external_extraction", "retain_raw_archive")


class ImportJobSerializer(serializers.ModelSerializer):
    """The ``ImportJob`` representation of ``03-CONTRACTS.md`` section 2.1. Never the submitted text."""

    space_id = serializers.UUIDField(read_only=True)
    progress = serializers.SerializerMethodField()
    counts = serializers.SerializerMethodField()
    error = serializers.SerializerMethodField()
    policy = serializers.SerializerMethodField()

    class Meta:
        model = ImportJob
        fields = (
            "id", "space_id", "method", "source_provider", "state", "attempt", "progress",
            "counts", "error", "policy", "created_at", "started_at", "finished_at", "updated_at",
        )
        read_only_fields = fields

    def get_progress(self, job):
        progress = job.progress or {}
        return {**{key: progress.get(key, 0) for key in _PROGRESS_KEYS},
                "checkpoint": progress.get("checkpoint")}

    def get_counts(self, job):
        counts = job.counts or {}
        return {key: counts.get(key, 0) for key in _COUNT_KEYS}

    def get_error(self, job):
        if not job.error:
            return None
        return {key: job.error.get(key) for key in ("code", "message", "retryable")}

    def get_policy(self, job):
        snapshot = job.policy_snapshot or {}
        return {key: snapshot.get(key) for key in _POLICY_KEYS}
