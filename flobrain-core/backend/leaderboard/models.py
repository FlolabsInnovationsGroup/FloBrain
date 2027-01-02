import uuid

from django.db import models
from django.db.models import Q
from django.utils import timezone


class PointLedger(models.Model):
    """One award or manual adjustment. Totals are always summed from this table."""

    SOURCE_TASK = "task"
    SOURCE_TIME = "time"
    SOURCE_MASTERCLASS = "masterclass"
    SOURCE_CHALLENGE = "challenge"
    SOURCE_BADGE = "badge"
    SOURCE_MANUAL = "manual"

    SOURCE_CHOICES = [
        (SOURCE_TASK, "Task"),
        (SOURCE_TIME, "Time"),
        (SOURCE_MASTERCLASS, "Masterclass"),
        (SOURCE_CHALLENGE, "Challenge"),
        (SOURCE_BADGE, "Badge"),
        (SOURCE_MANUAL, "Manual"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="point_ledger",
    )
    points = models.IntegerField(
        help_text="Positive for an award, negative for a manual removal.",
    )
    reason = models.CharField(max_length=255)
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES)
    # Identifies the originating event (task id, time entry id, …). Empty for
    # manual rows so a lead can award more than once.
    source_key = models.CharField(max_length=64, blank=True, default="")
    awarded_by = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="point_ledger_awarded",
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "leaderboard_point_ledger"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "created_at"]),
            models.Index(fields=["source", "created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(points=0),
                name="leaderboard_ledger_points_nonzero",
            ),
            # The same task, time entry, masterclass, badge or challenge
            # can pay a user only once.
            models.UniqueConstraint(
                fields=["user", "source", "source_key"],
                condition=~Q(source_key=""),
                name="leaderboard_ledger_unique_source_event",
            ),
        ]

    def __str__(self):
        return f"{self.user_id}: {self.points} ({self.source})"


class Badge(models.Model):
    TIER_BRONZE = "bronze"
    TIER_SILVER = "silver"
    TIER_GOLD = "gold"
    TIER_PLATINUM = "platinum"
    TIER_CHOICES = [
        (TIER_BRONZE, "Bronze"),
        (TIER_SILVER, "Silver"),
        (TIER_GOLD, "Gold"),
        (TIER_PLATINUM, "Platinum"),
    ]

    GOAL_HOURS = "hours"
    GOAL_TASKS = "tasks"
    GOAL_MASTERCLASSES = "masterclasses"
    GOAL_MEETINGS = "meetings"
    GOAL_TASKS_BEFORE_DEADLINE = "tasks_before_deadline"
    GOAL_CHOICES = [
        (GOAL_HOURS, "Hours logged"),
        (GOAL_TASKS, "Tasks completed"),
        (GOAL_MASTERCLASSES, "Masterclasses finished"),
        (GOAL_MEETINGS, "Meetings attended"),
        (GOAL_TASKS_BEFORE_DEADLINE, "Tasks finished before the deadline"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    bonus_points = models.PositiveIntegerField(default=0)
    tier = models.CharField(max_length=20, choices=TIER_CHOICES, default=TIER_BRONZE)
    goal_type = models.CharField(max_length=32, choices=GOAL_CHOICES)
    goal_target = models.PositiveIntegerField()
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "leaderboard_badges"
        ordering = ["tier", "name"]

    def __str__(self):
        return self.name


class UserBadge(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="leaderboard_badges",
    )
    badge = models.ForeignKey(Badge, on_delete=models.CASCADE, related_name="earners")
    earned_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "leaderboard_user_badges"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "badge"],
                name="leaderboard_user_badge_unique",
            ),
        ]

    def __str__(self):
        return f"{self.user_id} earned {self.badge_id}"


class Challenge(models.Model):
    GOAL_HOURS = Badge.GOAL_HOURS
    GOAL_TASKS = Badge.GOAL_TASKS
    GOAL_MASTERCLASSES = Badge.GOAL_MASTERCLASSES
    GOAL_MEETINGS = Badge.GOAL_MEETINGS
    GOAL_TASKS_BEFORE_DEADLINE = Badge.GOAL_TASKS_BEFORE_DEADLINE
    GOAL_CHOICES = Badge.GOAL_CHOICES

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    bonus_points = models.PositiveIntegerField(default=0)
    tier = models.CharField(
        max_length=20,
        choices=Badge.TIER_CHOICES,
        default=Badge.TIER_BRONZE,
    )
    goal_type = models.CharField(max_length=32, choices=GOAL_CHOICES)
    goal_target = models.PositiveIntegerField()
    starts_on = models.DateField()
    ends_on = models.DateField()
    note = models.CharField(max_length=255, blank=True, default="")
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "leaderboard_challenges"
        ordering = ["starts_on", "name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_on__gte=models.F("starts_on")),
                name="leaderboard_challenge_ends_on_or_after_start",
            ),
        ]

    def __str__(self):
        return self.name


class UserChallenge(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="leaderboard_challenges",
    )
    challenge = models.ForeignKey(
        Challenge,
        on_delete=models.CASCADE,
        related_name="completions",
    )
    completed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "leaderboard_user_challenges"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "challenge"],
                name="leaderboard_user_challenge_unique",
            ),
        ]

    def __str__(self):
        return f"{self.user_id} completed {self.challenge_id}"
