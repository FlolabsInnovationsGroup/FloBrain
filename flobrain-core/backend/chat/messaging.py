"""Saving a user's message, shared by the REST endpoint and the WebSocket consumer."""
import re

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from flobrain.sanitize import clean_text

from .attachments import AttachmentError, attachment_data, claim_attachments, parse_attachment_ids
from .models import ChatRoom, ChatRoomMember, Message
from .serializers import initials

MENTION_FLOBRAIN = re.compile(r"(?<!\w)@flobrain\b", re.IGNORECASE)


class MessageRejected(ValueError):
    """User-facing reason a message was not saved; ``field`` names the bad input."""

    def __init__(self, message, field="content"):
        super().__init__(message)
        self.field = field


class NotAMember(Exception):
    """The sender is not (or no longer) a member of the room."""


def clean_message_input(raw_content, raw_attachment_ids):
    """Validate content and attachment ids; returns (content, ids)."""
    if raw_content is None:
        raw_content = ""
    if not isinstance(raw_content, str):
        raise MessageRejected("Message content must be a string")
    content = clean_text(raw_content)
    try:
        ids = parse_attachment_ids(raw_attachment_ids)
    except AttachmentError as exc:
        raise MessageRejected(str(exc), field="attachment_ids") from exc
    if not content and not ids:
        raise MessageRejected("Message content cannot be empty")
    if len(content) > settings.CHAT_MESSAGE_MAX_LENGTH:
        raise MessageRejected(
            f"Message is longer than {settings.CHAT_MESSAGE_MAX_LENGTH} characters"
        )
    return content, ids


def create_user_message(room_id, user_id, content, attachment_ids):
    """Save the message and claim its attachments atomically.

    Returns the ``message.created`` payload. Raises NotAMember or
    MessageRejected (bad attachment ids; nothing is saved).
    """
    with transaction.atomic():
        member = (
            ChatRoomMember.objects.select_related("user")
            .filter(room_id=room_id, user_id=user_id)
            .first()
        )
        if member is None:
            raise NotAMember()
        user = member.user
        message = Message.objects.create(
            room_id=room_id, sender=user, sender_type=Message.SENDER_USER, content=content,
        )
        try:
            attached = claim_attachments(message, user, attachment_ids)
        except AttachmentError as exc:
            # Leaving the atomic block with an exception rolls the message back.
            raise MessageRejected(str(exc), field="attachment_ids") from exc
        # Keep room lists sorted by latest activity.
        ChatRoom.objects.filter(pk=room_id).update(updated_at=timezone.now())

    sender_name = getattr(user, "full_name", None) or user.username or user.email
    return {
        "event": "message.created",
        "id": message.id,
        "sender_id": str(user.id),
        "sender_name": sender_name,
        "sender_initials": initials(sender_name),
        "sender_type": message.sender_type,
        "content": message.content,
        "attachments": [attachment_data(a) for a in attached],
        "created_at": message.created_at.isoformat(),
    }
