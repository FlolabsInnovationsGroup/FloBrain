import hashlib

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from pgvector.django import VectorField

from .base import SameSpaceMixin, UUIDModel
from .choices import MemoryKind, Sensitivity


def claim_hash(kind: str, subject: str, predicate: str, value: str) -> str:
    """Case- and whitespace-insensitive fingerprint of a claim.

    Used for ``CanonicalMemory.content_hash`` and ``MemoryCandidate.dedup_key``.
    Same normalisation as ``memory.sorter.normalize_content``, copied because
    importing that module loads the legacy models.
    """
    normalized = "|".join(" ".join(part.split()).lower() for part in (kind, subject, predicate, value))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class CanonicalMemory(SameSpaceMixin, UUIDModel):
    """An approved memory. Written only by ``services/domain.py``."""

    class Status(models.TextChoices):
        ACTIVE = "active"
        SUPERSEDED = "superseded"
        ARCHIVED = "archived"
        REVOKED = "revoked"
        DELETED = "deleted"

    class Verification(models.TextChoices):
        USER_CONFIRMED = "user_confirmed"
        EXPLICIT = "explicit"
        INFERRED = "inferred"
        ASSISTANT_SUGGESTED = "assistant_suggested"
        IMPORTED_SUMMARY = "imported_summary"
        UNVERIFIED = "unverified"

    class DataClass(models.IntegerChoices):
        """ADR-017. A buddy receives nothing above its ceiling."""

        PUBLIC = 0
        INTERNAL = 1
        PERSONAL = 2
        REGULATED = 3

    same_space_fields = ("import_job", "policy", "superseded_by", "category")

    space = models.ForeignKey(
        "universal_memory.MemorySpace", on_delete=models.CASCADE, related_name="memories"
    )
    created_by = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="um_memories_created",
    )
    kind = models.CharField(max_length=32, choices=MemoryKind.choices, db_index=True)
    subject = models.CharField(max_length=255, db_index=True)
    predicate = models.CharField(max_length=255)
    value = models.TextField()
    language = models.CharField(max_length=8, default="en")
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True
    )
    # Assigned by the backend, never taken from a request: sensitivity,
    # verification_status, data_class, proposed_by_buddy.
    sensitivity = models.CharField(
        max_length=16, choices=Sensitivity.choices, default=Sensitivity.NORMAL, db_index=True
    )
    verification_status = models.CharField(
        max_length=24, choices=Verification.choices, default=Verification.UNVERIFIED
    )
    data_class = models.SmallIntegerField(
        choices=DataClass.choices, default=DataClass.PERSONAL, db_index=True
    )
    # Deleting a category keeps its memories.
    category = models.ForeignKey(
        "universal_memory.MemoryCategory",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="memories",
    )
    proposed_by_buddy = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    confidence = models.FloatField(
        default=0.5, validators=[MinValueValidator(0.0), MaxValueValidator(1.0)]
    )
    valid_from = models.DateTimeField(null=True, blank=True)
    valid_until = models.DateTimeField(null=True, blank=True)
    observed_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    tags = models.JSONField(default=list, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    policy = models.ForeignKey(
        "universal_memory.ProcessingPolicy", on_delete=models.SET_NULL, null=True, blank=True
    )
    superseded_by = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="supersedes"
    )
    content_hash = models.CharField(max_length=64, db_index=True)
    import_job = models.ForeignKey(
        "universal_memory.ImportJob",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="memories",
    )
    updated_at = models.DateTimeField(auto_now=True)
    # From retrieval.embeddings.embed(), filled by a worker (R4). Null means "not
    # indexed yet" or "not active". Always null on SQLite. PostgreSQL also has a
    # generated ``search`` column for keywords, see migration 0002.
    embedding = VectorField(dimensions=384, null=True, editable=False)

    class Meta:
        db_table = "um_memories"
        verbose_name_plural = "canonical memories"
        constraints = [
            # Makes concurrent approvals of the same claim safe.
            models.UniqueConstraint(
                fields=["space", "content_hash"],
                condition=Q(status="active"),
                name="um_memory_unique_active_claim_per_space",
            ),
        ]
        indexes = [
            models.Index(fields=["space", "status"], name="um_memory_space_status_idx"),
            models.Index(fields=["space", "kind"], name="um_memory_space_kind_idx"),
            models.Index(fields=["space", "subject"], name="um_memory_space_subject_idx"),
            models.Index(fields=["space", "category"], name="um_memory_space_category_idx"),
        ]

    def __str__(self):
        # Never the text: __str__ ends up in logs and the admin.
        return f"memory {self.id} ({self.status})"
