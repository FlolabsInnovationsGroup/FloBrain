"""The search tables beside ``um_memories`` (R3, 03-CONTRACTS.md section 9.2).

Copies made for search, never the original: each table can be rebuilt from its
source. Rows link to that source, so deleting a chat, room, file, team or
account deletes its copies too. On PostgreSQL each chunk table also has a
generated ``search`` column for keywords, see migration 0003.
"""
from django.db import models
from django.db.models import Q
from django.utils import timezone
from pgvector.django import VectorField

from universal_memory.events.emit import REFUSED_PAYLOAD_KEYS, refuse_text
from universal_memory.models.memories import CanonicalMemory

# The planner's queries are the user's question in other words: log how many, not which.
REFUSED_LOG_KEYS = REFUSED_PAYLOAD_KEYS | {"text", "question", "query", "queries"}


class SearchChunk(models.Model):
    # Order of the pieces of one source, from 0. Part of every unique key, so a
    # retried job cannot store a piece twice.
    position = models.PositiveIntegerField(default=0)
    text = models.TextField()
    # From retrieval.embeddings.embed(). Null means not embedded yet; always null on SQLite.
    embedding = VectorField(dimensions=384, null=True, editable=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        abstract = True

    def __str__(self):
        # Never the text: __str__ ends up in logs.
        return f"{self._meta.model_name} {self.pk}"


class KnowledgeChunk(SearchChunk):
    """One ``##`` section of one OKF file, or a part of a long one. Written by ``okf_ingest`` (R10)."""

    file_path = models.CharField(max_length=500)
    file_hash = models.CharField(max_length=64)
    heading_path = models.CharField(max_length=500, blank=True, default="")
    folder = models.CharField(max_length=255, blank=True, default="", db_index=True)
    type = models.CharField(max_length=64, db_index=True)
    tags = models.JSONField(default=list, blank=True)
    # Null means every team. CASCADE and not SET_NULL: otherwise deleting a team
    # would show its knowledge to everyone.
    team = models.ForeignKey("teams.Team", on_delete=models.CASCADE, null=True, blank=True, related_name="+")
    # No default: a file without this label is rejected, never guessed.
    data_class = models.SmallIntegerField(choices=CanonicalMemory.DataClass.choices, db_index=True)
    owner = models.CharField(max_length=255, blank=True, default="")
    review_by = models.DateField(null=True, blank=True)
    stale = models.BooleanField(default=False)

    class Meta:
        db_table = "rt_knowledge_chunks"
        constraints = [
            models.UniqueConstraint(fields=["file_path", "position"], name="rt_knowledge_unique_piece"),
        ]


class HistoryChunk(SearchChunk):
    """One chat turn, or one summary of a block of older turns (R8).

    Belongs to a main chat and its owner, or to a room, never both.
    """

    brain_chat = models.ForeignKey("brain.Chat", on_delete=models.CASCADE, null=True, blank=True, related_name="+")
    owner = models.ForeignKey("users.User", on_delete=models.CASCADE, null=True, blank=True, related_name="+")
    room = models.ForeignKey("chat.ChatRoom", on_delete=models.CASCADE, null=True, blank=True, related_name="+")
    is_summary = models.BooleanField(default=False)
    # brain.Message or chat.Message ids, both ends included.
    first_message_id = models.BigIntegerField()
    last_message_id = models.BigIntegerField()
    date = models.DateTimeField()

    class Meta:
        db_table = "rt_history_chunks"
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(brain_chat__isnull=False, owner__isnull=False, room__isnull=True)
                    | Q(brain_chat__isnull=True, owner__isnull=True, room__isnull=False)
                ),
                name="rt_history_main_chat_or_room",
            ),
            models.UniqueConstraint(
                fields=["brain_chat", "first_message_id", "is_summary", "position"],
                condition=Q(brain_chat__isnull=False),
                name="rt_history_unique_chat_piece",
            ),
            models.UniqueConstraint(
                fields=["room", "first_message_id", "is_summary", "position"],
                condition=Q(room__isnull=False),
                name="rt_history_unique_room_piece",
            ),
        ]


class DocumentChunk(SearchChunk):
    """One piece of an attachment's ``extracted_text`` (R8).

    Stored once per file. Which chats and rooms may read it is looked up in
    ``brain.Message.attachments`` and ``chat.ChatRoomResource`` at search time,
    so unsharing a file works at once.
    """

    attachment = models.ForeignKey("docs.DocumentAttachment", on_delete=models.CASCADE, related_name="+")
    owner = models.ForeignKey("users.User", on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "rt_document_chunks"
        constraints = [
            models.UniqueConstraint(fields=["attachment", "position"], name="rt_document_unique_piece"),
        ]


class RetrievalLog(models.Model):
    """One gateway request: ids, counts and timings, never the question or any text. Append-only."""

    class Reader(models.TextChoices):
        MAIN_CHAT = "main_chat"
        ROOM_BOT = "room_bot"
        WEBSITE = "website"
        BUDDY = "buddy"

    request_id = models.CharField(max_length=64, db_index=True)
    reader = models.CharField(max_length=16, choices=Reader.choices)
    user = models.ForeignKey("users.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    buddy_id = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    purpose = models.CharField(max_length=64, blank=True, default="")
    plan = models.JSONField(default=dict, blank=True)
    timings = models.JSONField(default=dict, blank=True)
    counts = models.JSONField(default=dict, blank=True)
    fallbacks = models.JSONField(default=list, blank=True)
    disclosure_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = "rt_retrieval_log"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError("RetrievalLog is append-only.")
        for payload in (self.plan, self.timings, self.counts, self.fallbacks):
            refuse_text(payload, REFUSED_LOG_KEYS)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"retrieval {self.request_id}"
