from django.db import models
from django.db.models import Q

from .base import UUIDModel
from .choices import Sensitivity


class ProcessingPolicy(UUIDModel):
    """How imports into a space are processed. A row without a space is a global default."""

    space = models.ForeignKey(
        "universal_memory.MemorySpace",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="policies",
    )
    name = models.CharField(max_length=64)
    require_review = models.BooleanField(default=True)
    allow_external_extraction = models.BooleanField(default=True)
    retain_raw_archive = models.BooleanField(default=False)
    default_sensitivity = models.CharField(
        max_length=16, choices=Sensitivity.choices, default=Sensitivity.NORMAL
    )
    settings = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "um_processing_policies"
        constraints = [
            models.UniqueConstraint(fields=["space", "name"], name="um_policy_unique_name_per_space"),
            # SQL treats null spaces as distinct, so global names need their own rule.
            models.UniqueConstraint(
                fields=["name"],
                condition=Q(space__isnull=True),
                name="um_policy_unique_global_name",
            ),
        ]

    def __str__(self):
        return self.name
