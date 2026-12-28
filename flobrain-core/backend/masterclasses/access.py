"""
Who can see / assign which masterclass, and what counts as "assigned to me".

The masterclass endpoints and the intern dashboard (leadership.views) both
read from here so their numbers always agree.
"""
from django.conf import settings
from django.db.models import Q

from notion_sync import services as notion
from notion_sync.models import NotionMasterclass, NotionMember
from teams.models import Team, TeamMember
from users.directory_views import is_admin

from .models import MasterclassAssignment


def live_masterclasses():
    """Masterclasses still present in Notion (archived ones keep progress
    rows but are hidden everywhere)."""
    return NotionMasterclass.objects.filter(archived=False)


def _trusted_notion_member(user):
    """The Notion Members row that is safe to base *access* on.

    Matches the company ``email`` only. ``notion.member_for_user`` also
    accepts ``personal_email`` and ``NotionMember.user`` (which
    ``link_members_to_users`` also sets from personal_email), but FloBrain
    registration does not verify email: anyone could sign up with an
    intern's personal address and inherit their Notion teams. The loose
    matcher is still used for the dashboard's other read-only numbers.
    """
    email = (user.email or "").strip().lower()
    if not email or getattr(user, "email_verified_at", None) is None:
        return None
    return (
        NotionMember.objects.filter(email=email)
        .order_by("-last_edited_time")
        .first()
    )


def user_notion_team_ids(user):
    """Notion team IDs the user belongs to, for visibility and writes.

    Two sources, because either can be missing: FloBrain teams carry an
    optional ``notion_team_id`` (only settable in Django admin), and the
    Notion Members database links the person (matched by company email, see
    ``_trusted_notion_member``) to teams. /masterclass and the intern
    dashboard's learning card both use this set, so they agree.
    """
    ids = set(
        Team.objects.filter(members__user=user)
        .exclude(notion_team_id__isnull=True)
        .exclude(notion_team_id="")
        .values_list("notion_team_id", flat=True)
    )
    ids.update(notion.team_ids_for_member(_trusted_notion_member(user)))
    return ids


def lead_memberships(user):
    """FloBrain teams the user leads. Leads are only modelled in FloBrain
    (Notion has no reliable lead role), so this ignores notion_team_id."""
    return TeamMember.objects.filter(user=user, role="lead")


def visible_masterclasses(user):
    """Masterclasses the user may see: all for admins; otherwise those linked
    to one of the user's Notion teams or explicitly assigned to them.

    Anything outside this set must answer 404 (not 403). This is what the
    user can learn from (progress PATCH); leads and admins browse the wider
    ``catalogue_masterclasses`` on list/detail."""
    qs = live_masterclasses()
    if is_admin(user):
        return qs
    team_ids = user_notion_team_ids(user)
    return qs.filter(
        Q(team_links__team_notion_id__in=team_ids) | Q(assignments__user=user)
    ).distinct()


def can_assign(user):
    """Workspace admins and FloBrain team leads may assign masterclasses."""
    return is_admin(user) or lead_memberships(user).exists()


def catalogue_masterclasses(user):
    """What list/detail show. People who can assign see the whole live
    catalogue: a lead must be able to find a masterclass that is not linked
    to their team yet, and many FloBrain teams have no Notion link at all.
    Who a lead may assign *to* is the real permission, checked in the
    assign view. Everyone else sees only ``visible_masterclasses``."""
    if can_assign(user):
        return live_masterclasses()
    return visible_masterclasses(user)


def assigned_rows(user):
    """Everything assigned to ``user``, one entry per masterclass.

    Returns a list of ``(masterclass, assignment_or_None, source)`` where
    source is ``"explicit"`` when a MasterclassAssignment row exists and
    ``"notion_team"`` when the masterclass is only linked to the user's team
    in Notion (no row yet: not started, 0%). A masterclass that is both
    team-linked and has a row appears once, with the row's progress.
    """
    assignments = {
        a.masterclass_id: a
        for a in MasterclassAssignment.objects.filter(
            user=user, masterclass__archived=False
        ).select_related("masterclass", "assigned_by")
    }
    rows = [(a.masterclass, a, "explicit") for a in assignments.values()]

    team_ids = user_notion_team_ids(user)
    if team_ids:
        linked = (
            live_masterclasses()
            .filter(team_links__team_notion_id__in=team_ids)
            .exclude(notion_id__in=list(assignments))
            .distinct()
        )
        rows.extend((m, None, "notion_team") for m in linked)

    rows.sort(key=lambda row: ((row[0].name or "").lower(), row[0].notion_id))
    return rows


def masterclass_mirror_available():
    """True once the Masterclasses data source is configured or mirrored.

    Before that, the only masterclass signal is NotionTeam.masterclass_count
    (the Teams database's "MasterClasses" relation size)."""
    return bool(
        getattr(settings, "NOTION_MASTERCLASSES_DATA_SOURCE_ID", "")
    ) or NotionMasterclass.objects.exists()


def learning_summary(user):
    """Numbers for the intern dashboard's learning card.

    ``masterclasses_progress`` is the average progress over every assigned
    masterclass; team-linked ones without a row count as 0%.
    """
    if not masterclass_mirror_available():
        # Legacy fallback: we only know how many masterclasses the user's
        # teams link to, not which ones, so progress cannot be measured.
        # Note this sum can double-count a masterclass linked to two teams.
        # Nothing can be started without a mirror row, so every assigned one
        # is "not started". masterclasses_tracked=False tells the UI not to
        # show a breakdown or link to /masterclass, which is empty here.
        assigned = notion.masterclass_count(list(user_notion_team_ids(user)))
        return {
            "masterclasses_tracked": False,
            "masterclasses_assigned": assigned,
            "masterclasses_not_started": assigned,
            "masterclasses_completed": 0,
            "masterclasses_in_progress": 0,
            "masterclasses_progress": 0,
        }

    rows = assigned_rows(user)
    statuses = [
        a.status if a else MasterclassAssignment.STATUS_NOT_STARTED
        for _, a, _ in rows
    ]
    total_progress = sum(a.progress for _, a, _ in rows if a)
    assigned = len(rows)
    return {
        "masterclasses_tracked": True,
        "masterclasses_assigned": assigned,
        "masterclasses_not_started": statuses.count(
            MasterclassAssignment.STATUS_NOT_STARTED
        ),
        "masterclasses_completed": statuses.count(
            MasterclassAssignment.STATUS_COMPLETED
        ),
        "masterclasses_in_progress": statuses.count(
            MasterclassAssignment.STATUS_IN_PROGRESS
        ),
        "masterclasses_progress": (
            round(total_progress / assigned) if assigned else 0
        ),
    }
