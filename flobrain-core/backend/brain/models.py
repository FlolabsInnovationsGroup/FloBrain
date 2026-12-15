
from django.db import models
from django.utils import timezone

class Chat(models.Model):
    """A chat conversation belonging to a user."""

    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="chats",
    )
    title = models.CharField(max_length=255, default="New Chat")
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "brain_chats"
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title


class Message(models.Model):
    """A single message in a chat (user or assistant)."""

    ROLE_USER = "user"
    ROLE_ASSISTANT = "assistant"
    ROLE_CHOICES = [(ROLE_USER, "User"), (ROLE_ASSISTANT, "Assistant")]

    chat = models.ForeignKey(
        Chat,
        on_delete=models.CASCADE,
        related_name="messages",
        db_column="chat_id",
    )
    role = models.CharField(max_length=16, choices=ROLE_CHOICES, db_index=True)
    text = models.TextField(blank=True, null=True)
    image = models.TextField(blank=True, null=True)  # optional base64 or URL

    attachments = models.ManyToManyField(
        "docs.DocumentAttachment",
        related_name="chat_messages",
        blank=True,
    )

    prompt_tokens = models.PositiveIntegerField(null=True, blank=True)
    completion_tokens = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = "brain_messages"
        ordering = ["created_at"]

    def __str__(self):
        preview = (self.text or "")[:50]
        return f"{self.role}: {preview}..."

class QuickPrompt(models.Model):
    """An admin-managed suggested prompt for the chat start screen."""

    CATEGORY_WRITING = "writing"
    CATEGORY_IDEAS = "ideas"
    CATEGORY_PLANNING = "planning"
    CATEGORY_SUMMARIZE = "summarize"

    CATEGORY_CHOICES = [
        (CATEGORY_WRITING, "Writing"),
        (CATEGORY_IDEAS, "Ideas"),
        (CATEGORY_PLANNING, "Planning"),
        (CATEGORY_SUMMARIZE, "Summarize"),
    ]

    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
    )
    title = models.CharField(max_length=255)
    description = models.TextField()
    prompt = models.TextField()
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "brain_quick_prompts"
        ordering = ["display_order", "id"]

    def __str__(self):
        return self.title