from django.db import models

from .base import UUIDModel
from .choices import Provider


class SourceEvidence(UUIDModel):
    """Where a memory came from. Written only by ``services/domain.py``."""

    MANUAL = "manual"

    class Retention(models.TextChoices):
        RETAINED = "retained"
        EXPIRED = "expired"
        DELETED = "deleted"

    memory = models.ForeignKey(
        "universal_memory.CanonicalMemory", on_delete=models.CASCADE, related_name="evidence"
    )
    import_job = models.ForeignKey(
        "universal_memory.ImportJob", on_delete=models.SET_NULL, null=True, blank=True
    )
    provider = models.CharField(max_length=24, choices=[*Provider.choices, (MANUAL, "Manual")])
    source_record_id = models.CharField(max_length=255, blank=True, default="")
    conversation_id = models.CharField(max_length=255, blank=True, default="")
    message_id = models.CharField(max_length=255, blank=True, default="")
    # Character offsets in the normalized record text.
    span_start = models.IntegerField(null=True, blank=True)
    span_end = models.IntegerField(null=True, blank=True)
    # Emptied when retention_state leaves "retained".
    quote = models.TextField(blank=True, default="")
    source_timestamp = models.DateTimeField(null=True, blank=True)
    retention_state = models.CharField(
        max_length=16, choices=Retention.choices, default=Retention.RETAINED
    )

    class Meta:
        db_table = "um_source_evidence"
        verbose_name_plural = "source evidence"

    def __str__(self):
        return f"evidence {self.id} for memory {self.memory_id}"
