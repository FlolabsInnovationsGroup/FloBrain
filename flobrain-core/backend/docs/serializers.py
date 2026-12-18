from django.conf import settings
from rest_framework import serializers

from chat.attachments import safe_name
from .models import Document, DocumentAttachment


class DocumentListSerializer(serializers.ModelSerializer):
    """Compact read serializer for the library list view."""

    class Meta:
        model = Document
        fields = ["id", "title", "is_favorite", "updated_at"]
        read_only_fields = fields


class DocumentDetailSerializer(serializers.ModelSerializer):
    """Full read serializer including content, used for the editor view."""

    class Meta:
        model = Document
        fields = ["id", "title", "content", "is_favorite", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class DocumentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = ["title", "content"]
        extra_kwargs = {
            "title": {"required": False},
            "content": {"required": False},
        }


class DocumentUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = ["title", "content", "is_favorite"]
        extra_kwargs = {
            "title": {"required": False},
            "content": {"required": False},
            "is_favorite": {"required": False},
        }


def attachment_download_path(attachment_id):
    return f"/api/docs/attachments/{attachment_id}/download/"


class AttachmentSerializer(serializers.ModelSerializer):
    # Authenticated, owner-only download endpoint. Files are never served
    # from a public /media/ URL.
    file_url = serializers.SerializerMethodField()

    def get_file_url(self, obj):
        return attachment_download_path(obj.id) if obj.file else None

    class Meta:
        model = DocumentAttachment
        fields = ["id", "name", "file_url", "is_favorite", "created_at"]
        read_only_fields = fields


DEFAULT_ATTACHMENT_MAX_BYTES = 25 * 1024 * 1024


def attachment_max_bytes():
    return int(getattr(settings, "DOCS_ATTACHMENT_MAX_BYTES", DEFAULT_ATTACHMENT_MAX_BYTES))


class AttachmentCreateSerializer(serializers.Serializer):
    file = serializers.FileField()
    name = serializers.CharField(max_length=255, required=False, allow_blank=True)

    def validate_file(self, upload):
        if upload.size == 0:
            raise serializers.ValidationError("The file is empty.")
        limit = attachment_max_bytes()
        if upload.size > limit:
            raise serializers.ValidationError(
                f"The file is too large (max {limit // (1024 * 1024)} MB)."
            )
        return upload

    def validate(self, attrs):
        # Display name: no path, control or bidi characters.
        attrs["name"] = safe_name(attrs.get("name") or attrs["file"].name)
        return attrs


class AttachmentUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentAttachment
        fields = ["name", "is_favorite"]
        extra_kwargs = {
            "name": {"required": False},
            "is_favorite": {"required": False},
        }
