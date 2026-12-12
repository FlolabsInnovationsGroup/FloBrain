# Create your models here.
from django.db import models
from django.utils import timezone


class ChatRoom(models.Model):
    title = models.CharField(max_length=255, default="New Chat Room")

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

    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = "chat_room_messages"
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.sender_type}: {self.content[:50]}"

class ChatRoomResource(models.Model):
    """A FloBrain document or attachment linked into a chat room (BE-16).

    Exactly one of ``document`` / ``attachment`` is set. Linking does not
    change the doc's owner; room members read it through the room API only.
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
                    models.Q(document__isnull=False, attachment__isnull=True)
                    | models.Q(document__isnull=True, attachment__isnull=False)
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
