"""
Read helpers the V2 dashboards use to include Notion data.

Everything here reads the local mirror only; no request ever waits on Notion.
Notion tasks are returned in the same shape as FloBrain tasks, with
``source: "notion"`` and a link back to the Notion page.
"""
from django.db.models import Q
from django.utils import timezone

from .client import is_configured
from .models import (
    NotionMember,
    NotionMemberTeam,
    NotionSyncState,
    NotionTask,
    NotionTeam,
)
from .sync import emails_for_user

# Notion status -> FloBrain task status.
STATUS_MAP = {
    NotionTask.STATUS_NOT_STARTED: "todo",
    NotionTask.STATUS_IN_PROGRESS: "in_progress",
    NotionTask.STATUS_ON_HOLD: "blocked",
    NotionTask.STATUS_DONE: "done",
}
OPEN_STATUSES = [NotionTask.STATUS_NOT_STARTED, NotionTask.STATUS_IN_PROGRESS, NotionTask.STATUS_ON_HOLD]


def integration_status():
    """Small, non-sensitive summary for API responses."""
    last = (
        NotionSyncState.objects.exclude(last_success_at=None)
        .order_by("-last_success_at")
        .values_list("last_success_at", flat=True)
        .first()
    )
    return {"enabled": is_configured(), "last_synced_at": last}


def live_tasks():
    """Notion tasks that are not archived."""
    return NotionTask.objects.exclude(status=NotionTask.STATUS_ARCHIVED)


def tasks_for_user(user, *, relations=None):
    """Notion tasks where ``user`` is an assignee, owner or linked member."""
    emails = emails_for_user(user)
    if not emails:
        return NotionTask.objects.none()
    people = Q(people__email__in=emails)
    if relations:
        people &= Q(people__relation__in=relations)
    return live_tasks().filter(people).distinct()


def tasks_for_teams(notion_team_ids):
    ids = [t for t in notion_team_ids if t]
    if not ids:
        return NotionTask.objects.none()
    return live_tasks().filter(team_links__team_notion_id__in=ids).distinct()


def member_for_user(user):
    # Email-matched Notion data needs a confirmed address (see link_members_to_users).
    if not user.email or getattr(user, "email_verified_at", None) is None:
        return None
    email = user.email.lower()
    return (
        NotionMember.objects.filter(Q(user=user) | Q(email=email) | Q(personal_email=email))
        .order_by("-last_edited_time")
        .first()
    )


def team_ids_for_member(member):
    if member is None:
        return []
    return list(member.team_links.values_list("team_notion_id", flat=True))


def interns_in_teams(notion_team_ids):
    ids = [t for t in notion_team_ids if t]
    if not ids:
        return NotionMember.objects.none()
    member_ids = NotionMemberTeam.objects.filter(team_notion_id__in=ids).values("member_id")
    return NotionMember.objects.filter(
        notion_id__in=member_ids, role__iexact="Intern"
    ).exclude(status__in=["Terminated", "Graduated"])


def masterclass_count(notion_team_ids):
    return sum(
        NotionTeam.objects.filter(notion_id__in=[t for t in notion_team_ids if t])
        .values_list("masterclass_count", flat=True)
    )


def team_names(notion_team_ids):
    return dict(
        NotionTeam.objects.filter(notion_id__in=notion_team_ids).values_list("notion_id", "name")
    )


def serialize_task(task):
    due = task.due_date
    return {
        "id": f"notion:{task.notion_id}",
        "source": "notion",
        "title": task.title,
        "status": STATUS_MAP.get(task.status, "todo"),
        "notion_status": task.status,
        "priority": (task.priority or "").lower() or None,
        "due_date": due.isoformat() if due else None,
        "project": None,
        "url": task.url,
        "blocked": task.status == NotionTask.STATUS_ON_HOLD or task.blocked_by_count > 0,
        "created_at": task.created_time.isoformat() if task.created_time else None,
    }


def hours_logged(member):
    """Hours logged in Notion's Time Entries (the "Total s" rollup)."""
    if member is None or not member.total_seconds:
        return 0.0
    return round(member.total_seconds / 3600, 2)


def today():
    return timezone.localdate()
