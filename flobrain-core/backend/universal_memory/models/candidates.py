from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from .base import SameSpaceMixin, UUIDModel
from .choices import MemoryKind, Sensitivity


class MemoryCandidate(SameSpaceMixin, UUIDModel):
    """An extracted claim waiting for review. It is not a memory until approved."""

    class ClaimType(models.TextChoices):
        EXPLICIT = "explicit"
        INFERRED = "inferred"
        ASSISTANT_SUGGESTED = "assistant_suggested"
        THIRD_PARTY = "third_party"
        HYPOTHETICAL = "hypothetical"
        IMPORTED_SUMMARY = "imported_summary"

    class Status(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        APPLIED = "applied"
        REJECTED = "rejected"
        SKIPPED = "skipped"
        DEFERRED = "deferred"
        CONFLICTED = "conflicted"
        FAILED = "failed"

    class Action(models.TextChoices):
        ADD = "add"
        MERGE = "merge"
        SKIP_DUPLICATE = "skip_duplicate"
        REVIEW = "review"

    same_space_fields = ("import_job",)

    import_job = models.ForeignKey(
        "universal_memory.ImportJob", on_delete=models.CASCADE, related_name="candidates"
    )
    # Copied from the job so scope queries need no join.
    space = models.ForeignKey(
        "universal_memory.MemorySpace", on_delete=models.CASCADE, related_name="candidates"
    )
    kind = models.CharField(max_length=32, choices=MemoryKind.choices)
    subject = models.CharField(max_length=255)
    predicate = models.CharField(max_length=255)
    value = models.TextField()
    language = models.CharField(max_length=8, default="en")
    # Suggestions from extraction. The name becomes a MemoryCategory only when the
    # candidate is approved; space_is_new says the owner does not have it yet.
    category = models.CharField(max_length=64, blank=True, default="")
    space_is_new = models.BooleanField(default=False)
    tags = models.JSONField(default=list, blank=True)
    claim_type = models.CharField(max_length=24, choices=ClaimType.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    confidence = models.FloatField(validators=[MinValueValidator(0.0), MaxValueValidator(1.0)])
    # List of EvidenceRef (03-CONTRACTS.md section 5).
    evidence = models.JSONField(default=list, blank=True)
    recommended_action = models.CharField(
        max_length=16, choices=Action.choices, default=Action.REVIEW
    )
    requires_review = models.BooleanField(default=True)
    conflicts = models.JSONField(default=list, blank=True)
    sensitivity = models.CharField(
        max_length=16, choices=Sensitivity.choices, default=Sensitivity.NORMAL
    )
    # claim_hash() of the extracted claim; makes persisting a chunk twice harmless.
    dedup_key = models.CharField(max_length=64)
    # The memory this candidate became, or the existing one it duplicated.
    committed_memory = models.ForeignKey(
        "universal_memory.CanonicalMemory",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="from_candidates",
    )
    reviewed_by = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="um_candidates_reviewed",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=500, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "um_memory_candidates"
        constraints = [
            models.UniqueConstraint(
                fields=["import_job", "dedup_key"], name="um_candidate_unique_per_job"
            ),
        ]
        indexes = [
            models.Index(fields=["import_job", "status"], name="um_candidate_job_status_idx"),
            models.Index(fields=["space", "status"], name="um_candidate_space_status_idx"),
        ]

    def __str__(self):
        return f"candidate {self.id} ({self.status})"
