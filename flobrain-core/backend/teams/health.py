"""
Team health shown on the leaderboard and leadership dashboard.

  blocked   - at least a quarter of the team's open tasks are blocked
  at_risk   - any open task is overdue, or any active project is marked at risk
  on_track  - otherwise
"""
from django.utils import timezone

STATUS_LABELS = {"on_track": "On track", "at_risk": "At risk", "blocked": "Blocked"}


def team_health(team, today=None):
    from projects.models import Project
    from tasks.models import Task

    today = today or timezone.localdate()
    open_tasks = Task.objects.filter(board__team=team).exclude(status=Task.STATUS_DONE)
    open_count = open_tasks.count()
    blocked = open_tasks.filter(status=Task.STATUS_BLOCKED).count()
    if open_count and blocked * 4 >= open_count:
        return "blocked"
    overdue = open_tasks.filter(due_date__lt=today).exists()
    risky_project = team.team_projects.filter(status=Project.STATUS_AT_RISK).exists()
    if overdue or risky_project:
        return "at_risk"
    return "on_track"
