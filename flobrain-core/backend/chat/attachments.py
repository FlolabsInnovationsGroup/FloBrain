"""
Flo-Chat file attachments.

Flow: the client uploads each file to
``POST /api/chat/rooms/{room_id}/attachments/`` and gets an id back, then
sends a message (REST or WebSocket) with ``attachment_ids``. Only the
uploader's own, not-yet-sent attachments in that room can be claimed, and
each one can be claimed once.
"""
import os
import re
import unicodedata

from django.conf import settings
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import ChatAttachment

MAX_ATTACHMENTS_PER_MESSAGE = 10
DEFAULT_MAX_BYTES = 25 * 1024 * 1024
# Raster images only: SVG can carry script, so it is never inline.
INLINE_TYPES = {"image/png", "image/jpeg", "image/gif", "image/webp"}


class AttachmentError(ValueError):
    """Raised with a user-facing message when attachment_ids are invalid."""


def max_bytes():
    return int(getattr(settings, "CHAT_ATTACHMENT_MAX_BYTES", DEFAULT_MAX_BYTES))


def safe_name(name):
    """Display name: no path, no control/bidi characters, at most 200 chars."""
    base = os.path.basename((name or "").replace("\\", "/"))
    base = unicodedata.normalize("NFC", base)
    base = "".join(ch for ch in base if unicodedata.category(ch)[0] != "C")
    base = re.sub(r"\s+", " ", base).strip().lstrip(".")
    if len(base) > 200:
        stem, ext = os.path.splitext(base)
        base = stem[: 200 - len(ext)] + ext
    return base or "file"


def size_label(size):
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"  # pragma: no cover


def attachment_data(attachment):
    return {
        "id": attachment.id,
        "name": attachment.original_name,
        "size": attachment.size,
        "size_label": size_label(attachment.size),
        "content_type": attachment.content_type,
        "kind": attachment.kind,
        "url": f"/api/chat/rooms/{attachment.room_id}/attachments/{attachment.id}/download/",
    }


def parse_attachment_ids(raw):
    """Validate the shape of attachment_ids; returns a de-duplicated list of ints."""
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise AttachmentError("attachment_ids must be a list of ids.")
    ids = []
    for value in raw:
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise AttachmentError("attachment_ids must be a list of ids.")
        if value not in ids:
            ids.append(value)
    if len(ids) > MAX_ATTACHMENTS_PER_MESSAGE:
        raise AttachmentError(f"At most {MAX_ATTACHMENTS_PER_MESSAGE} attachments per message.")
    return ids


def claim_attachments(message, user, ids):
    """Attach the user's unsent uploads in the message's room to ``message``.

    Must run inside a transaction. Rows are locked so the same upload can't
    be claimed by two messages sent at the same moment.
    """
    if not ids:
        return []
    rows = list(
        ChatAttachment.objects.select_for_update()
        .filter(id__in=ids, room_id=message.room_id, uploaded_by=user, message__isnull=True)
        .order_by("id")
    )
    if len(rows) != len(ids):
        raise AttachmentError("One or more attachments were not found or were already sent.")
    ChatAttachment.objects.filter(id__in=[r.id for r in rows]).update(message=message)
    for row in rows:
        row.message = message
    return rows


@receiver(post_delete, sender=ChatAttachment)
def _delete_stored_file(sender, instance, **kwargs):
    """Remove the stored bytes once the row is gone (message/room deleted)."""
    if instance.file:
        name = instance.file.name
        storage = instance.file.storage
        transaction.on_commit(lambda: storage.delete(name))
