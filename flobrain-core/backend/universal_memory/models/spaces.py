from django.db import models
from django.db.models import Q

from .base import UUIDModel
from .choices import Sensitivity


class MemorySpace(UUIDModel):
    """The owner boundary: every memory row belongs to exactly one space."""

    class Kind(models.TextChoices):
        PERSONAL = "personal"
        ORGANIZATION = "organization"
        # Reserved for ADR-021; um_space_exactly_one_owner refuses it until then.
        ROOM = "room"

    kind = models.CharField(max_length=16, choices=Kind.choices, db_index=True)
    owner_user = models.ForeignKey(
        "users.User", on_delete=models.CASCADE, null=True, blank=True, related_name="memory_spaces"
    )
    # ADR-011: deleting a team never cascades into its memories.
    owner_team = models.ForeignKey(
        "teams.Team", on_delete=models.PROTECT, null=True, blank=True, related_name="memory_spaces"
    )
    access_policy = models.JSONField(default=dict, blank=True)
    default_sensitivity = models.CharField(
        max_length=16, choices=Sensitivity.choices, default=Sensitivity.NORMAL
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "um_memory_spaces"
        constraints = [
            models.UniqueConstraint(
                fields=["owner_user"],
                condition=Q(kind="personal"),
                name="um_space_one_personal_per_user",
            ),
            models.UniqueConstraint(
                fields=["owner_team"],
                condition=Q(kind="organization"),
                name="um_space_one_org_per_team",
            ),
            models.CheckConstraint(
                condition=(
                    Q(kind="personal", owner_user__isnull=False, owner_team__isnull=True)
                    | Q(kind="organization", owner_team__isnull=False, owner_user__isnull=True)
                ),
                name="um_space_exactly_one_owner",
            ),
        ]

    def __str__(self):
        return f"{self.kind} space {self.id}"
