import re

from rest_framework import serializers

from flobrain.sanitize import PlainTextField
from memory.models import MemoryNode
from memory.serializers import MAX_CONTENT_CHARS, MAX_NAME_CHARS

MAX_IMPORT_ITEMS = 100
MAX_QUERY_CHARS = 1000
MAX_RAW_LABEL_CHARS = 1000
MAX_TEXT_CHARS = 200_000

SOURCE_PATTERN = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
SOURCE_HELP = (
    "Use 1 to 32 lower case letters, digits, '_' or '-', starting with a letter or digit."
)
MEMORY_TYPES = [value for value, _label in MemoryNode._meta.get_field("memory_type").choices]
IMPORT_VIAS = ["mcp", "paste", "file", "api"]


def is_source(value) -> bool:
    return isinstance(value, str) and SOURCE_PATTERN.fullmatch(value) is not None


class TextField(serializers.CharField):
    """CharField that takes JSON strings only (no numbers turned into text)."""

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")
        return super().to_internal_value(data)


class SourceField(TextField):
    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        if not is_source(value):
            raise serializers.ValidationError(SOURCE_HELP)
        return value


class ImportanceField(serializers.FloatField):
    """A real number from 0 to 1. Also refuses NaN, which passes min/max checks."""

    def to_internal_value(self, data):
        if isinstance(data, bool) or not isinstance(data, (int, float)) or not 0 <= data <= 1:
            raise serializers.ValidationError("Must be a number from 0 to 1.")
        return float(data)


def _choice_field(choices, default):
    # DRF's own message repeats the submitted value.
    message = f"Must be one of: {', '.join(choices)}."
    return serializers.ChoiceField(
        choices=choices, default=default, error_messages={"invalid_choice": message}
    )


class LabelField(PlainTextField):
    """PlainTextField checks the length only after cleaning, which is slow on long hostile text."""

    def to_internal_value(self, data):
        if isinstance(data, str) and len(data) > MAX_RAW_LABEL_CHARS:
            self.fail("max_length", max_length=self.max_length)
        return super().to_internal_value(data)


class AccessTokenCreateSerializer(serializers.Serializer):
    label = LabelField(multiline=False, max_length=100)
    can_write = serializers.BooleanField(default=True)
    expires_in_days = serializers.IntegerField(
        min_value=1, max_value=365, allow_null=True, default=None
    )


class SearchSerializer(serializers.Serializer):
    q = TextField(max_length=MAX_QUERY_CHARS)


class ImportItemSerializer(serializers.Serializer):
    content = TextField(max_length=MAX_CONTENT_CHARS)
    title = TextField(max_length=MAX_NAME_CHARS, required=False, allow_blank=True)
    type = _choice_field(MEMORY_TYPES, "chunk")
    importance = ImportanceField(default=0.5)


class ImportSerializer(serializers.Serializer):
    source = SourceField()
    via = _choice_field(IMPORT_VIAS, "api")
    # Items are checked one by one later, so that a bad one does not fail the batch.
    memories = serializers.ListField(allow_empty=False, max_length=MAX_IMPORT_ITEMS)


class ImportTextSerializer(serializers.Serializer):
    source = SourceField()
    text = TextField(max_length=MAX_TEXT_CHARS)
    dry_run = serializers.BooleanField(default=False)


class ImportFileSerializer(serializers.Serializer):
    source = SourceField()
    file = serializers.FileField()
    dry_run = serializers.BooleanField(default=False)
