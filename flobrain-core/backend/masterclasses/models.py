from django.db import models
from django.db.models import Q

from users.models import User


class MasterclassAssignment(models.Model):
    STATUS_NOT_STARTED = "not started"
    STATUS_IN_PROGRESS = "in progress"
    STATUS_COMPLETED = "completed"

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

    masterclass = models.ForeignKey(
        "notion_sync.NotionMasterclass",
        on_delete=models.CASCADE,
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