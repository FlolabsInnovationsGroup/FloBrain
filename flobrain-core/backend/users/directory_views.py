"""
BE-01  GET /api/users/        people directory (create team/task, add people)
BE-10  GET /api/interns/      interns list with real project/hours/specialization

Visibility (no org-wide email harvesting by ordinary accounts):
- admins see everyone;
- team leads see everyone (they build teams and assign work);
- everyone else sees only people who share a team with them.
Interns: admins see all interns; others see interns of teams they belong to.
"""
import uuid
from collections import defaultdict
from datetime import timedelta

from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from flobrain.api_support import authenticate, paginate, unauthorized
from flobrain.sanitize import clean_text
from teams.models import Team, TeamMember

from .models import User, UserProfile, UserRole

TEAM_ROLES = ("lead", "member", "intern")


def is_admin(user):
    return user.roles.filter(name="admin").exists()


def _display_name(user):
    return user.username or user.email


def directory_scope(user):
    """Users the requester may look up."""
    if is_admin(user) or TeamMember.objects.filter(user=user, role="lead").exists():
        return User.objects.all()
    my_teams = TeamMember.objects.filter(user=user).values("team_id")
    co_member_ids = TeamMember.objects.filter(team_id__in=my_teams).values("user_id")
    return User.objects.filter(Q(id__in=co_member_ids) | Q(id=user.id))


class UserDirectoryView(APIView):
    """GET /api/users/?search=&team_id=&role=&page=&page_size="""

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        params = request.query_params
        qs = directory_scope(user)
        errors = {}

        search = clean_text(params.get("search", ""), multiline=False)
        if len(search) > 100:
            errors["search"] = ["At most 100 characters."]
        elif search:
            qs = qs.filter(Q(username__icontains=search) | Q(email__icontains=search))

        role = params.get("role")
        if role and role not in TEAM_ROLES:
            errors["role"] = [f"Must be one of: {', '.join(TEAM_ROLES)}."]

        team_id = params.get("team_id")
        if team_id:
            if not team_id.isdigit():
                errors["team_id"] = ["Must be an integer."]
            else:
                team = Team.objects.filter(id=int(team_id)).first()
                visible = team is not None and (
                    is_admin(user) or TeamMember.objects.filter(team=team, user=user).exists()
                )
                if not visible:
                    return Response({"detail": "Team not found."}, status=status.HTTP_404_NOT_FOUND)
                members = TeamMember.objects.filter(team=team)
                if role:
                    members = members.filter(role=role)
                qs = qs.filter(id__in=members.values("user_id"))
        elif role:
            qs = qs.filter(id__in=TeamMember.objects.filter(role=role).values("user_id"))

        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        items, meta, error = paginate(qs.order_by("username", "email"), request, default_size=50)
        if error:
            return error
        return Response({"results": _directory_rows(items), "pagination": meta})


def _directory_rows(users):
    ids = [u.id for u in users]
    teams = defaultdict(list)
    for m in TeamMember.objects.filter(user_id__in=ids).select_related("team").order_by("team__name"):
        teams[m.user_id].append({"id": m.team_id, "name": m.team.name, "role": m.role})
    profiles = {p.user_id: p for p in UserProfile.objects.filter(user_id__in=ids)}
    notion_roles = _notion_roles(ids)
    from chat.presence import online_ids
    from chat.serializers import handle, initials

    online = online_ids(ids)
    rows = []
    for u in users:
        profile = profiles.get(u.id)
        rows.append({
            "id": str(u.id),
            "name": _display_name(u),
            "handle": handle(u),
            "initials": initials(_display_name(u)),
            "online": u.id in online,
            "email": u.email,
            "designation": profile.designation if profile else "",
            "specialization": profile.specialization if profile else "",
            "notion_role": notion_roles.get(u.id, ""),
            "teams": teams.get(u.id, []),
        })
    return rows


def _notion_roles(user_ids):
    try:
        from notion_sync.models import NotionMember
    except ImportError:  # pragma: no cover
        return {}
    return dict(
        NotionMember.objects.filter(user_id__in=user_ids)
        .exclude(role="")
        .values_list("user_id", "role")
    )


class InternListView(APIView):
    """
    GET /api/interns/

    One row per intern team membership:
      id, name, designation, team, team_id, project, hours, specialization,
      open_tasks, notion_hours_total
    - hours: hours logged in FloBrain this week (completed time entries);
    - project: the project of the intern's most recently updated open task,
      otherwise the team's first active project;
    - open_tasks: FloBrain tasks assigned and not done, plus open Notion tasks;
    - notion_hours_total: all hours logged in Notion's Time Entries.
    """

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        memberships = TeamMember.objects.filter(role="intern").select_related("user", "team")
        if not is_admin(user):
            my_teams = TeamMember.objects.filter(user=user).values("team_id")
            memberships = memberships.filter(team_id__in=my_teams)
        memberships = list(memberships.order_by("team__name", "user__username", "user__email"))

        return Response(build_intern_rows(memberships))


def build_intern_rows(memberships):
    """One row per intern team membership (see InternListView)."""
    from django.conf import settings

    weekly_target = getattr(settings, "INTERN_WEEKLY_TARGET_HOURS", 40)
    user_ids = {m.user_id for m in memberships}
    context = _intern_context(user_ids, {m.team_id for m in memberships})

    data = []
    for m in memberships:
        u = m.user
        profile = context["profiles"].get(u.id)
        project = (
            context["member_project"].get((m.team_id, u.id))
            or context["task_project"].get(u.id)
            or context["team_project"].get(m.team_id)
        )
        notion_member = context["notion_members"].get(u.id)
        data.append({
            "id": str(u.id),
            "name": _display_name(u),
            "designation": (profile.designation if profile and profile.designation
                            else context["roles"].get(u.id, "Intern")),
            "team": m.team.name,
            "team_id": m.team_id,
            "project": project.name if project else "",
            "project_id": project.id if project else None,
            "hours": context["hours"].get(u.id, 0.0),
            "specialization": profile.specialization if profile else "",
            "open_tasks": context["open_tasks"].get(u.id, 0)
            + context["notion_open_tasks"].get(u.id, 0),
            "notion_hours_total": _notion_hours(notion_member),
            # Unique per row: an intern in two teams has two rows with the same id.
            "row_key": f"{u.id}:{m.team_id}",
            "weekly_target_hours": weekly_target,
            "progress": min(100, round(context["hours"].get(u.id, 0.0) * 100 / weekly_target))
            if weekly_target else 0,
            "status": "Active" if u.id in context["recently_active"] else "Away",
        })
    return data


def _intern_context(user_ids, team_ids):
    from projects.models import Project
    from tasks.models import Task
    from time_tracking.models import TimeEntry
    from time_tracking.periods import report_week

    week = report_week()
    hours = {
        row["user_id"]: round((row["seconds"] or 0) / 3600, 2)
        for row in TimeEntry.objects.filter(
            user_id__in=user_ids,
            status=TimeEntry.Status.COMPLETED,
            start_time__gte=week.start,
            start_time__lt=week.end,
        ).values("user_id").annotate(seconds=Sum("duration"))
    }

    through = Task.assignees.through
    open_tasks = defaultdict(set)
    task_project = {}
    open_qs = Task.objects.exclude(status=Task.STATUS_DONE).select_related("project")
    for task in open_qs.filter(assigned_to_id__in=user_ids).order_by("-updated_at"):
        open_tasks[task.assigned_to_id].add(task.id)
        if task.project_id and task.assigned_to_id not in task_project:
            task_project[task.assigned_to_id] = task.project
    for row in through.objects.filter(user_id__in=user_ids, task__in=open_qs).values("user_id", "task_id"):
        open_tasks[row["user_id"]].add(row["task_id"])

    team_project = {}
    for project in Project.objects.filter(team_id__in=team_ids).exclude(
        status=Project.STATUS_COMPLETED
    ).order_by("created_at"):
        team_project.setdefault(project.team_id, project)

    member_project = {}
    for membership in Project.members.through.objects.filter(
        project__team_id__in=team_ids, user_id__in=user_ids
    ).select_related("project").order_by("project__created_at", "project_id"):
        member_project.setdefault(
            (membership.project.team_id, membership.user_id), membership.project
        )

    roles = {}
    for ur in UserRole.objects.filter(user_id__in=user_ids).select_related("role"):
        roles.setdefault(ur.user_id, ur.role.name)

    notion_members, notion_open = {}, {}
    try:
        from notion_sync.models import NotionMember
        from notion_sync.services import OPEN_STATUSES, tasks_for_user

        for member in NotionMember.objects.filter(user_id__in=user_ids):
            notion_members.setdefault(member.user_id, member)
        for u in User.objects.filter(id__in=user_ids):
            notion_open[u.id] = tasks_for_user(u).filter(status__in=OPEN_STATUSES).count()
    except ImportError:  # pragma: no cover
        pass

    # "Active": logged time in the last 7 days or has a timer running now.
    recent = timezone.now() - timedelta(days=7)
    recently_active = set(
        TimeEntry.objects.filter(user_id__in=user_ids)
        .filter(Q(status=TimeEntry.Status.RUNNING) | Q(start_time__gte=recent))
        .values_list("user_id", flat=True)
    )

    return {
        "recently_active": recently_active,
        "hours": hours,
        "open_tasks": {uid: len(ids) for uid, ids in open_tasks.items()},
        "notion_open_tasks": notion_open,
        "task_project": task_project,
        "member_project": member_project,
        "team_project": team_project,
        "profiles": {p.user_id: p for p in UserProfile.objects.filter(user_id__in=user_ids)},
        "roles": roles,
        "notion_members": notion_members,
    }


def _notion_hours(member):
    if member is None or not member.total_seconds:
        return 0.0
    return round(member.total_seconds / 3600, 2)


def parse_uuid(raw):
    try:
        return uuid.UUID(str(raw))
    except (TypeError, ValueError):
        return None
