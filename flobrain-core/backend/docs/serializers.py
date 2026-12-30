import os
from django.conf import settings
from rest_framework import serializers

from chat.attachments import safe_name
from flobrain.sanitize import PlainTextField, RichHTMLField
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


DEFAULT_DOC_TITLE = "Untitled Document"
# About 1 MB of editor HTML; far more than a written doc needs.
MAX_DOC_CONTENT = 1_000_000


class DocumentWriteMixin(serializers.Serializer):
    """Title is stored as plain text; content as allow-listed editor HTML."""

    title = PlainTextField(multiline=False, max_length=255, required=False, allow_blank=True)
    content = RichHTMLField(max_length=MAX_DOC_CONTENT, required=False, allow_blank=True)

    def validate_title(self, value):
        return value or DEFAULT_DOC_TITLE


class DocumentCreateSerializer(DocumentWriteMixin, serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = ["title", "content"]
        extra_kwargs = {
            "title": {"required": False},
            "content": {"required": False},
        }


class DocumentUpdateSerializer(DocumentWriteMixin, serializers.ModelSerializer):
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


# The types the upload page offers (NewAttachmentUpload.tsx). HTML, SVG and
# scripts are not on the list: they could run in the browser if ever opened inline.
ZIP_MAGIC = (b"PK\x03\x04",)
OLE_MAGIC = (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",)
ATTACHMENT_SIGNATURES = {
    ".pdf": (b"%PDF-",),
    ".docx": ZIP_MAGIC,
    ".xlsx": ZIP_MAGIC,
    ".pptx": ZIP_MAGIC,
    ".zip": ZIP_MAGIC + (b"PK\x05\x06",),
    ".doc": OLE_MAGIC,
    ".xls": OLE_MAGIC,
    ".ppt": OLE_MAGIC,
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".txt": None,  # plain text: checked below
    ".csv": None,
}
ALLOWED_ATTACHMENT_EXTENSIONS = tuple(ATTACHMENT_SIGNATURES)
_TEXT_SNIFF_BYTES = 64 * 1024
_MARKUP_PREFIXES = (b"<!doctype", b"<html", b"<svg", b"<script", b"<?xml")


def _check_attachment_content(upload, extension):
    """The file's first bytes must match its extension (content sniffing)."""
    upload.seek(0)
    head = upload.read(_TEXT_SNIFF_BYTES)
    upload.seek(0)
    signatures = ATTACHMENT_SIGNATURES[extension]
    if signatures is not None:
        return any(head.startswith(sig) for sig in signatures)
    if b"\x00" in head:
        return False
    try:
        # A multi-byte character may be cut at the end of the sample.
        head.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        if exc.start < len(head) - 4:
            return False
    return not head.lstrip().lower().startswith(_MARKUP_PREFIXES)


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
        extension = os.path.splitext(upload.name or "")[1].lower()
        if extension not in ATTACHMENT_SIGNATURES:
            raise serializers.ValidationError(
                "This file type is not allowed. Allowed: "
                + ", ".join(ALLOWED_ATTACHMENT_EXTENSIONS) + "."
            )
        if not _check_attachment_content(upload, extension):
            raise serializers.ValidationError(
                f"The file's content does not match its {extension} extension."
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
