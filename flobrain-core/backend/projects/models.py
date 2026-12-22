from django.db import models


class Project(models.Model):
    STATUS_ON_TRACK = "on_track"
    STATUS_AT_RISK = "at_risk"
    STATUS_COMPLETED = "completed"

    STATUS_CHOICES = [
        (STATUS_ON_TRACK, "On Track"),
        (STATUS_AT_RISK, "At Risk"),
        (STATUS_COMPLETED, "Completed"),
    ]

    PRIORITY_LOW = "low"
    PRIORITY_MEDIUM = "medium"
    PRIORITY_HIGH = "high"
    PRIORITY_CHOICES = [
        (PRIORITY_LOW, "Low"),
        (PRIORITY_MEDIUM, "Medium"),
        (PRIORITY_HIGH, "High"),
    ]

    name = models.CharField(max_length=255)
    team = models.ForeignKey(
        "teams.Team",
        on_delete=models.CASCADE,
        related_name="team_projects",
    )
    team_lead = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="led_projects",
    )
    progress = models.IntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_ON_TRACK,
        db_index=True,
    )
    target_date = models.DateField(null=True, blank=True)
    description = models.TextField(blank=True, default="")
    project_type = models.CharField(max_length=100, blank=True, default="")
    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default=PRIORITY_MEDIUM,
    )
    members = models.ManyToManyField(
        "users.User",
        blank=True,
        related_name="member_projects",
    )
    created_by = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_projects",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "projects"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class ProjectGoal(models.Model):
    """A checklist item in the project overview ("Finalize project scope")."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="goals")
    label = models.CharField(max_length=255)
    done = models.BooleanField(default=False)
    position = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        "users.User", on_delete=models.SET_NULL, null=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "project_goals"
        ordering = ["position", "id"]


class ProjectMilestone(models.Model):
    """
    A project milestone with its own completion (0-100). Milestones with a
    target date also form the project timeline.
    """

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="milestones")
    label = models.CharField(max_length=255)
    progress = models.PositiveSmallIntegerField(default=0)
    target_date = models.DateField(null=True, blank=True)
    position = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        "users.User", on_delete=models.SET_NULL, null=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "project_milestones"
        ordering = ["position", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(progress__lte=100), name="project_milestone_progress_0_100"
            ),
        ]
