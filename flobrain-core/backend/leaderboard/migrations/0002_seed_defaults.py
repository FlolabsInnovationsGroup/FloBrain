from datetime import date

from django.db import migrations


BADGES = [
    {
        "slug": "welcome-aboard",
        "name": "Welcome Aboard",
        "description": "Complete your first task",
        "bonus_points": 100,
        "tier": "bronze",
        "goal_type": "tasks",
        "goal_target": 1,
    },
    {
        "slug": "masterclass-rookie",
        "name": "Masterclass Rookie",
        "description": "First masterclass done",
        "bonus_points": 75,
        "tier": "bronze",
        "goal_type": "masterclasses",
        "goal_target": 1,
    },
    {
        "slug": "masterclass-expert",
        "name": "Masterclass Expert",
        "description": "5 masterclasses done",
        "bonus_points": 250,
        "tier": "gold",
        "goal_type": "masterclasses",
        "goal_target": 5,
    },
    {
        "slug": "10-meetings",
        "name": "10 Meetings",
        "description": "10 meetings attended",
        "bonus_points": 50,
        "tier": "bronze",
        "goal_type": "meetings",
        "goal_target": 10,
    },
    {
        "slug": "100-hours",
        "name": "100 Hours",
        "description": "100 hours logged",
        "bonus_points": 100,
        "tier": "silver",
        "goal_type": "hours",
        "goal_target": 100,
    },
    {
        "slug": "early-bird",
        "name": "Early Bird",
        "description": "5 tasks before deadline",
        "bonus_points": 75,
        "tier": "silver",
        "goal_type": "tasks_before_deadline",
        "goal_target": 5,
    },
    {
        "slug": "250-hours",
        "name": "250 Hours",
        "description": "250 hours logged",
        "bonus_points": 250,
        "tier": "gold",
        "goal_type": "hours",
        "goal_target": 250,
    },
    {
        "slug": "century-club",
        "name": "Century Club",
        "description": "100 tasks completed",
        "bonus_points": 200,
        "tier": "gold",
        "goal_type": "tasks",
        "goal_target": 100,
    },
    {
        "slug": "full-term",
        "name": "Full Term",
        "description": "500 hours completed",
        "bonus_points": 500,
        "tier": "platinum",
        "goal_type": "hours",
        "goal_target": 500,
    },
]


CHALLENGES = [
    {
        "slug": "checklist-clear",
        "name": "Checklist Clear",
        "description": "Complete 10 tasks",
        "bonus_points": 100,
        "goal_type": "tasks",
        "goal_target": 10,
        "starts_on": date(2026, 12, 1),
        "ends_on": date(2027, 1, 31),
        "note": "Any task marked done in Tasks counts.",
    },
    {
        "slug": "masterclass-marathon",
        "name": "Masterclass Marathon",
        "description": "Finish 2 masterclasses",
        "bonus_points": 200,
        "goal_type": "masterclasses",
        "goal_target": 2,
        "starts_on": date(2027, 1, 11),
        "ends_on": date(2027, 2, 11),
        "note": "Counted when a masterclass is marked completed.",
    },
    {
        "slug": "perfect-attendance",
        "name": "Perfect Attendance",
        "description": "Attend 9 meetings",
        "bonus_points": 200,
        "goal_type": "meetings",
        "goal_target": 9,
        "starts_on": date(2026, 12, 1),
        "ends_on": date(2027, 1, 31),
        "note": "Counted from meetings marked attended.",
    },
]


def seed(apps, schema_editor):
    Badge = apps.get_model("leaderboard", "Badge")
    Challenge = apps.get_model("leaderboard", "Challenge")
    for row in BADGES:
        Badge.objects.get_or_create(slug=row["slug"], defaults=row)
    for row in CHALLENGES:
        Challenge.objects.get_or_create(slug=row["slug"], defaults=row)


def unseed(apps, schema_editor):
    Badge = apps.get_model("leaderboard", "Badge")
    Challenge = apps.get_model("leaderboard", "Challenge")
    Badge.objects.filter(slug__in=[row["slug"] for row in BADGES]).delete()
    Challenge.objects.filter(slug__in=[row["slug"] for row in CHALLENGES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("leaderboard", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
