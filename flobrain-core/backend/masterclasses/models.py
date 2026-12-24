from django.db import models
from django.db.models import Q

from users.models import User


class MasterclassAssignment(models.Model):
    """One user's assignment to (and progress on) a Notion masterclass.

    A masterclass linked in Notion to the user's team counts as assigned even
    without a row here; a row is created the first time the user records
    progress, or when a lead/admin assigns it explicitly (with a due date).
    """

    # Wire values match the API spec (not_started / in_progress / completed).
    # Migration 0003 rewrote rows stored with the earlier spaced spelling.
    STATUS_NOT_STARTED = "not_started"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_COMPLETED = "completed"

    # Earlier spelling, still accepted on input so old clients keep working.
    LEGACY_STATUS_ALIASES = {
        "not started": STATUS_NOT_STARTED,
        "in progress": STATUS_IN_PROGRESS,
    }

    STATUS_CHOICES = [
        (STATUS_NOT_STARTED, "Not Started"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_COMPLETED, "Completed"),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="masterclass_assignments",
    )

    # PROTECT, not CASCADE: this row holds the user's own progress, which
    # must outlive the Notion mirror. The sync archives masterclasses that
    # disappear from Notion instead of deleting them (notion_sync.sync).
    masterclass = models.ForeignKey(
        "notion_sync.NotionMasterclass",
        on_delete=models.PROTECT,
        related_name="assignments",
    )

    assigned_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="masterclasses_assigned_by",
    )

    due_date = models.DateField(null=True, blank=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_NOT_STARTED,
    )

    progress = models.PositiveSmallIntegerField(default=0)

    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "masterclass_assignments"
        ordering = ["due_date", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "masterclass"],
                name="mclass_assign_user_masterclass_uniq",
            ),
            models.CheckConstraint(
                condition=Q(progress__gte=0, progress__lte=100),
                name="mclass_assign_progress_0_100",
            ),
        ]

    def __str__(self):
        return f"{self.masterclass} - {self.user}"