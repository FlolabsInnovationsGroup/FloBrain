from django.db import models
from django.db.models import Q

from .base import SameSpaceMixin, UUIDModel
from .choices import Provider


class ImportJob(SameSpaceMixin, UUIDModel):
    """One ingestion request. Its state machine is 03-CONTRACTS.md section 4 (S1.3)."""

    class Method(models.TextChoices):
        PASTE = "paste"
        TEXT = "text"
        MANUAL = "manual"
        ARCHIVE_UPLOAD = "archive_upload"
        BROWSER_CAPTURE = "browser_capture"
        SCHEDULED = "scheduled"
        EXTERNAL_PROPOSAL = "external_proposal"
        NATIVE_CAPTURE = "native_capture"

    class State(models.TextChoices):
        CREATED = "created"
        VALIDATING = "validating"
        PARSING = "parsing"
        EXTRACTING = "extracting"
        RECONCILING = "reconciling"
        REVIEW_REQUIRED = "review_required"
        COMMITTING = "committing"
        COMPLETED = "completed"
        PARTIALLY_COMPLETED = "partially_completed"
        FAILED = "failed"
        CANCELLED = "cancelled"

    same_space_fields = ("policy",)

    space = models.ForeignKey(
        "universal_memory.MemorySpace", on_delete=models.CASCADE, related_name="import_jobs"
    )
    created_by = models.ForeignKey(
        "users.User", on_delete=models.CASCADE, related_name="um_import_jobs"
    )
    method = models.CharField(max_length=24, choices=Method.choices)
    source_provider = models.CharField(max_length=24, choices=Provider.choices)
    state = models.CharField(
        max_length=24, choices=State.choices, default=State.CREATED, db_index=True
    )
    policy = models.ForeignKey(
        "universal_memory.ProcessingPolicy", on_delete=models.SET_NULL, null=True, blank=True
    )
    policy_snapshot = models.JSONField(default=dict, blank=True)
    # Submitted text; emptied at a terminal state unless the policy retains it (ADR-007).
    input_text = models.TextField(blank=True, default="")
    input_ref = models.CharField(max_length=512, blank=True, default="")
    idempotency_key = models.CharField(max_length=128, null=True, blank=True)
    request_fingerprint = models.CharField(max_length=64, blank=True, default="")
    progress = models.JSONField(default=dict, blank=True)
    counts = models.JSONField(default=dict, blank=True)
    error = models.JSONField(null=True, blank=True)
    attempt = models.PositiveIntegerField(default=1)
    max_attempts = models.PositiveIntegerField(default=3)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "um_import_jobs"
        constraints = [
            models.UniqueConstraint(
                fields=["created_by", "idempotency_key"],
                condition=Q(idempotency_key__isnull=False),
                name="um_job_unique_idempotency_key_per_user",
            ),
        ]
        indexes = [
            models.Index(fields=["space", "state"], name="um_job_space_state_idx"),
            models.Index(fields=["created_by", "created_at"], name="um_job_creator_created_idx"),
        ]

    def __str__(self):
        return f"{self.method} job {self.id} ({self.state})"
