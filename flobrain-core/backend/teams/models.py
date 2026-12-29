from django.db import models
from django.utils import timezone
from users.models import User
from django.core.validators import RegexValidator


class Team(models.Model):
    name = models.CharField(max_length=255)
    color = models.CharField(
        max_length=7,
        default="#6366F1",
        validators=[
            RegexValidator(
                regex=r"^#[0-9A-Fa-f]{6}$",
                message="Enter a valid hex color, for example #6366F1.",
            )
        ],
    )
    description = models.TextField(blank=True, null=True)
    # BE-07: department shown on the create-team form.
    department = models.CharField(max_length=100, blank=True, default="")
    # Link to the matching row in the Notion "Teams" data source, so V2
    # dashboards can include that team's Notion tasks (see notion_sync).
    notion_team_id = models.CharField(
        max_length=36,
        blank=True,
        null=True,
        unique=True,
    )
    created_by = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="led_teams",
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "teams"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class TeamMember(models.Model):
    ROLE_CHOICES = [
        ("lead", "Lead"),
        ("member", "Member"),
        ("intern", "Intern"),
    ]

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="team_memberships")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    joined_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "team_members"
        unique_together = [["team", "user"]]

    def __str__(self):
        return f"{self.user} - {self.team} ({self.role})"
