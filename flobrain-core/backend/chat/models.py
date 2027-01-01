# Create your models here.
import os
import uuid

from django.db import models
from django.utils import timezone


class ChatRoom(models.Model):
    KIND_GROUP = "group"
    KIND_DIRECT = "direct"
    KIND_CHOICES = [
        (KIND_GROUP, "Group chat"),
        (KIND_DIRECT, "Direct message"),
    ]

    title = models.CharField(max_length=255, default="New Chat Room")
    kind = models.CharField(
        max_length=10,
        choices=KIND_CHOICES,
        default=KIND_GROUP,
        db_index=True,
    )

    # "<smaller user id>:<larger user id>" for direct rooms.
    # Null for group rooms.
    direct_key = models.CharField(
        max_length=80,
        unique=True,
        null=True,
        blank=True,
    )

    # A meeting chat room belongs to one meeting occurrence.
    # Existing non-meeting rooms leave both fields null.
    meeting_event = models.ForeignKey(
        "calendar_app.CalendarEvent",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="meeting_chat_rooms",
    )
    occurrence_start = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_by = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="created_chat_rooms",
    )

    members = models.ManyToManyField(
        "users.User",
        through="ChatRoomMember",
        related_name="chat_rooms",
        blank=True,
    )

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "chat_rooms"
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["meeting_event", "occurrence_start"],
                condition=models.Q(meeting_event__isnull=False),
                name="chat_meeting_occurrence_unique",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        meeting_event__isnull=True,
                        occurrence_start__isnull=True,
                    )
                    | models.Q(
                        meeting_event__isnull=False,
                        occurrence_start__isnull=False,
                    )
                ),
                name="chat_meeting_occurrence_pair",
            ),
        ]

    def __str__(self):
        return self.title


class ChatRoomMember(models.Model):
    ROLE_ADMIN = "admin"
    ROLE_MEMBER = "member"

    ROLE_CHOICES = [
        (ROLE_ADMIN, "Admin"),
        (ROLE_MEMBER, "Member"),
    ]

    room = models.ForeignKey(
        ChatRoom,
        on_delete=models.CASCADE,
        related_name="room_members",
    )

    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="chat_room_memberships",
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default=ROLE_MEMBER,
    )

    joined_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "chat_room_members"
        unique_together = [["room", "user"]]

    def __str__(self):
        return f"{self.user} - {self.room}"


class Message(models.Model):
    SENDER_USER = "user"
    SENDER_BOT = "bot"

    SENDER_CHOICES = [
        (SENDER_USER, "User"),
        (SENDER_BOT, "Bot"),
    ]

    CHANNEL_GROUP = "group"
    CHANNEL_PERSONAL = "personal"

    CHANNEL_CHOICES = [
        (CHANNEL_GROUP, "Group"),
        (CHANNEL_PERSONAL, "Personal"),
    ]

    room = models.ForeignKey(
        ChatRoom,
        on_delete=models.CASCADE,
        related_name="messages",
    )

    sender = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="room_messages",
    )

    sender_type = models.CharField(
        max_length=10,
        choices=SENDER_CHOICES,
        default=SENDER_USER,
    )

    content = models.TextField()

    # Group messages are visible to all authorized room participants.
    # Personal messages are visible only to sender and recipient.
    channel = models.CharField(
        max_length=10,
        choices=CHANNEL_CHOICES,
        default=CHANNEL_GROUP,
        db_index=True,
    )

    recipient = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="received_chat_messages",
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
    )

    class Meta:
        db_table = "chat_room_messages"
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        channel="group",
                        recipient__isnull=True,
                    )
                    | (
                        models.Q(
                            channel="personal",
                            recipient__isnull=False,
                            sender__isnull=False,
                        )
                        & ~models.Q(
                            recipient_id=models.F("sender_id"),
                        )
                    )
                ),
                name="chat_message_channel_recipient_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["room", "channel", "created_at"],
                name="chat_msg_room_channel_idx",
            ),
        ]

    def __str__(self):
        return f"{self.sender_type}: {self.content[:50]}"


class ChatRoomResource(models.Model):
    """A FloBrain document or attachment linked into a chat room (BE-16).

    Exactly one of document / attachment is set.
    Linking does not change the doc's owner; room members read it
    through the room API only.
    """

    room = models.ForeignKey(
        ChatRoom,
        on_delete=models.CASCADE,
        related_name="resources",
    )

    document = models.ForeignKey(
        "docs.Document",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="chat_room_links",
    )

    attachment = models.ForeignKey(
        "docs.DocumentAttachment",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="chat_room_links",
    )

    added_by = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="chat_room_resources",
    )

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "chat_room_resources"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        document__isnull=False,
                        attachment__isnull=True,
                    )
                    | models.Q(
                        document__isnull=True,
                        attachment__isnull=False,
                    )
                ),
                name="chat_resource_exactly_one_target",
            ),
            models.UniqueConstraint(
                fields=["room", "document"],
                condition=models.Q(document__isnull=False),
                name="chat_resource_unique_room_document",
            ),
            models.UniqueConstraint(
                fields=["room", "attachment"],
                condition=models.Q(attachment__isnull=False),
                name="chat_resource_unique_room_attachment",
            ),
        ]

    @property
    def resource_type(self):
        return "document" if self.document_id else "attachment"

    def __str__(self):
        target = self.document or self.attachment
        return f"{self.room} -> {target}"


def chat_attachment_path(instance, filename):
    """chat_attachments/<room_id>/<uuid>.<ext>: never the uploader's file name."""
    ext = os.path.splitext(filename)[1].lower().lstrip(".")
    ext = ext if ext.isalnum() and len(ext) <= 10 else "bin"
    return f"chat_attachments/{instance.room_id}/{uuid.uuid4().hex}.{ext}"


class ChatAttachment(models.Model):
    """A file uploaded to a room, then attached to one message when sent.

    message stays null until the uploader sends a message that claims it;
    unclaimed uploads are deleted by cleanup_orphan_chat_attachments.
    """

    KIND_IMAGE = "image"
    KIND_FILE = "file"

    KIND_CHOICES = [
        (KIND_IMAGE, "Image"),
        (KIND_FILE, "File"),
    ]

    room = models.ForeignKey(
        ChatRoom,
        on_delete=models.CASCADE,
        related_name="attachments",
    )

    message = models.ForeignKey(
        Message,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="attachments",
    )

    uploaded_by = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="chat_attachments",
    )

    file = models.FileField(
        upload_to=chat_attachment_path,
        max_length=255,
    )

    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=150)
    size = models.PositiveBigIntegerField()

    kind = models.CharField(
        max_length=10,
        choices=KIND_CHOICES,
        default=KIND_FILE,
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
    )

    class Meta:
        db_table = "chat_attachments"
        ordering = ["id"]
        indexes = [
            models.Index(
                fields=["room", "uploaded_by", "message"],
            ),
        ]

    def __str__(self):
        return self.original_name