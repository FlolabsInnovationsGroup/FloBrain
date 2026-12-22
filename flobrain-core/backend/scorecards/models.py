from django.db import models

BLOCKS = ("quality", "team-goals", "initiative", "learning",
          "collaboration", "communication", "mentorship")
SECTIONS = {
    "work": ("quality", "team-goals"),
    "growth": ("initiative", "learning"),
    "people": ("collaboration", "communication", "mentorship"),
}
RATING_VALUES = ("1", "2", "3", "4", "no")
METRICS = ("deliverables", "hours", "tasks", "reviews", "meetings", "flags")
DECISIONS = ("confirm", "flag")


class Scorecard(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_SUBMITTED = "submitted"
    STATUS_CHOICES = [(STATUS_DRAFT, "Draft"), (STATUS_SUBMITTED, "Submitted")]

    intern = models.ForeignKey("users.User",
                               on_delete=models.CASCADE, related_name="scorecards")
    team = models.ForeignKey("teams.Team", on_delete=models.CASCADE, related_name="scorecards")
    week_start = models.DateField()
    reviewer = models.ForeignKey("users.User", on_delete=models.SET_NULL, null=True,
                                 related_name="scorecards_reviewed")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    ratings = models.JSONField(default=dict, blank=True)
    comments = models.JSONField(default=dict, blank=True)
    decisions = models.JSONField(default=dict, blank=True)
    strengths = models.TextField(blank=True, default="")
    focus = models.TextField(blank=True, default="")
    overall_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    work_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    growth_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    people_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "scorecards"
        ordering = ["-week_start", "id"]
        constraints = [
            models.UniqueConstraint(fields=["intern", "team", "week_start"],
                                    name="scorecard_unique_intern_team_week"),
        ]
        indexes = [models.Index(fields=["team", "week_start"])]

    def __str__(self):
        return f"Scorecard {self.intern_id} {self.week_start} ({self.status})"
