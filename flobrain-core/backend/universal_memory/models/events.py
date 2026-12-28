from django.db import models
from django.utils import timezone


class MemoryEvent(models.Model):
    """Append-only audit log: ids, states and counts, never memory text.

    Written through ``events.emit.record_event``.
    """

    class Type(models.TextChoices):
        JOB_CREATED = "job.created"
        JOB_STATE_CHANGED = "job.state_changed"
        JOB_RETRIED = "job.retried"
        JOB_CANCELLED = "job.cancelled"
        CANDIDATES_PERSISTED = "candidates.persisted"
        CANDIDATE_REVIEWED = "candidate.reviewed"
        MEMORY_CREATED = "memory.created"
        MEMORY_APPROVED = "memory.approved"
        MEMORY_EDITED = "memory.edited"
        MEMORY_SUPERSEDED = "memory.superseded"
        MEMORY_REVOKED = "memory.revoked"
        MEMORY_DELETED = "memory.deleted"
        MEMORY_ACCESS_CHANGED = "memory.access_changed"
        MEMORY_EXPORTED = "memory.exported"
        MEMORY_DISCLOSED = "memory.disclosed"
        MEMORY_PROPOSED = "memory.proposed"
        UPLOAD_QUARANTINED = "upload.quarantined"
        UPLOAD_REJECTED = "upload.rejected"
        CAPTURE_ENABLED = "capture.enabled"
        CAPTURE_DISABLED = "capture.disabled"

    id = models.BigAutoField(primary_key=True)
    space = models.ForeignKey(
        "universal_memory.MemorySpace", on_delete=models.CASCADE, related_name="events"
    )
    event_type = models.CharField(max_length=48, choices=Type.choices, db_index=True)
    # Null for the system or a worker.
    actor = models.ForeignKey(
        "users.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="um_events"
    )
    memory = models.ForeignKey(
        "universal_memory.CanonicalMemory", on_delete=models.SET_NULL, null=True, blank=True
    )
    candidate = models.ForeignKey(
        "universal_memory.MemoryCandidate", on_delete=models.SET_NULL, null=True, blank=True
    )
    import_job = models.ForeignKey(
        "universal_memory.ImportJob", on_delete=models.SET_NULL, null=True, blank=True
    )
    payload = models.JSONField(default=dict, blank=True)
    request_id = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = "um_memory_events"
        indexes = [
            models.Index(fields=["space", "created_at"], name="um_event_space_created_idx"),
            models.Index(fields=["memory", "created_at"], name="um_event_memory_created_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError("MemoryEvent is append-only.")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.event_type} #{self.id}"
