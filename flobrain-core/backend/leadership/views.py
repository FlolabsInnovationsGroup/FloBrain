"""
BE-09  GET /api/leadership/summary/[?team_id=]
       Numbers for /leadership/dashboard, for the teams the caller leads
       (admins: every team). 403 for users who lead no team.

BE-11  GET /api/me/intern-dashboard/
       Everything /intern-dashboard shows, for the caller.

Both merge FloBrain data with the Notion mirror (notion_sync). Each number
that mixes sources comes with a ``sources`` breakdown, and every list item
carries ``source: "flobrain" | "notion"``.
"""
from datetime import datetime, time, timedelta

from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from flobrain.api_support import authenticate, forbidden, unauthorized
from masterclasses.models import MasterclassAssignment
from notion_sync import services as notion
from notion_sync.models import NotionMasterclass, NotionTask
from projects.models import Project
from tasks.models import Task
from teams.models import Team, TeamMember
from time_tracking.models import TimeEntry
from time_tracking.periods import report_week
from users.models import UserProfile


OPEN_LOCAL = [
    Task.STATUS_TODO,
    Task.STATUS_IN_PROGRESS,
    Task.STATUS_IN_REVIEW,
    Task.STATUS_BLOCKED,
]
NEW_TASK_LIMIT = 10
MILESTONE_DAYS = 60
DEADLINE_DAYS = 14
LIST_LIMIT = 10


def _name(user):
    return (user.username or user.email) if user else ""


def _sum(local, notion_count):
    return {
        "total": local + notion_count,
        "sources": {
            "flobrain": local,
            "notion": notion_count,
        },
    }


def _local_task_item(task):
    return {
        "id": task.id,
        "source": "flobrain",
        "title": task.title,
        "status": task.status,
        "priority": task.priority,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "project": task.project.name if task.project_id else None,
        "team": task.board.team.name if task.board.team_id else None,
        "url": None,
        "blocked": task.status == Task.STATUS_BLOCKED,
        "created_at": task.created_at.isoformat(),
    }


def _notion_task_item(task, team_names=None):
    item = notion.serialize_task(task)
    if team_names:
        names = [
            team_names[t.team_notion_id]
            for t in task.team_links.all()
            if t.team_notion_id in team_names
        ]
        item["team"] = names[0] if names else None
    return item


def _by_due_date(item):
    return (
        item["due_date"] is None,
        item["due_date"] or "",
        str(item["id"]),
    )


def _team_overview(team_list):
    """TEAM OVERVIEW rows: id, name, lead, members, progress, status."""
    from teams.health import STATUS_LABELS, team_health

    rows = []
    for team in team_list:
        lead = (
            TeamMember.objects.filter(team=team, role="lead")
            .select_related("user").order_by("joined_at").first()
        )
        tasks = Task.objects.filter(board__team=team)
        total = tasks.count()
        done = tasks.filter(status=Task.STATUS_DONE).count()
        health = team_health(team)
        rows.append({
            "id": team.id,
            "name": team.name,
            "lead": _name(lead.user) if lead else "",
            "members": team.members.count(),
            "progress": round(done * 100 / total) if total else 0,
            "status": health,
            "status_label": STATUS_LABELS[health],
        })
    return rows


def _intern_overview(team_ids):
    """INTERN OVERVIEW rows, one per intern (first team by name)."""
    from users.directory_views import build_intern_rows

    memberships = list(
        TeamMember.objects.filter(team_id__in=team_ids, role="intern")
        .select_related("user", "team").order_by("team__name", "user__username")
    )
    seen, unique = set(), []
    for m in memberships:
        if m.user_id not in seen:
            seen.add(m.user_id)
            unique.append(m)
    return [
        {
            "id": row["id"],
            "name": row["name"],
            "team": row["team"],
            "team_id": row["team_id"],
            "tasks": row["open_tasks"],
            "hours": row["hours"],
            "progress": row["progress"],
            "status": row["status"],
        }
        for row in build_intern_rows(unique)
    ]


class LeadershipSummaryView(APIView):
    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        if user.roles.filter(name="admin").exists():
            teams = Team.objects.all()
        else:
            teams = Team.objects.filter(
                members__user=user,
                members__role="lead",
            ).distinct()

        if not teams.exists():
            return forbidden(
                "The leadership dashboard is only available to team leads."
            )

        team_id = request.query_params.get("team_id")
        if team_id:
            if not team_id.isdigit():
                return Response(
                    {"team_id": ["Must be an integer."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            teams = teams.filter(id=int(team_id))
            if not teams.exists():
                return Response(
                    {"detail": "Team not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

        team_list = list(teams.order_by("name"))
        team_ids = [t.id for t in team_list]
        notion_team_ids = [
            t.notion_team_id for t in team_list if t.notion_team_id
        ]

        week = report_week()
        today = timezone.localdate()

        # Interns: FloBrain memberships, plus Notion interns not linked to them.
        local_intern_ids = set(
            TeamMember.objects.filter(
                team_id__in=team_ids,
                role="intern",
            ).values_list("user_id", flat=True)
        )

        notion_interns = notion.interns_in_teams(notion_team_ids)
        extra_notion_interns = notion_interns.exclude(
            user_id__in=local_intern_ids
        ).count()

        local_tasks = Task.objects.filter(board__team_id__in=team_ids)
        notion_tasks = notion.tasks_for_teams(notion_team_ids)

        completed_local = local_tasks.filter(
            status=Task.STATUS_DONE,
            completed_at__gte=week.start,
            completed_at__lt=week.end,
        ).count()

        completed_notion = notion_tasks.filter(
            status=NotionTask.STATUS_DONE,
            done_at__gte=week.start,
            done_at__lt=week.end,
        ).count()

        pending_local = local_tasks.filter(
            status__in=OPEN_LOCAL
        ).count()

        pending_notion = notion_tasks.filter(
            status__in=notion.OPEN_STATUSES
        ).count()

        blockers_local = local_tasks.filter(
            status=Task.STATUS_BLOCKED
        ).count()

        blockers_notion = notion_tasks.filter(
            Q(status=NotionTask.STATUS_ON_HOLD)
            | (
                Q(blocked_by_count__gt=0)
                & Q(status__in=notion.OPEN_STATUSES)
            )
        ).count()

        projects = Project.objects.filter(
            team_id__in=team_ids
        ).select_related("team")

        active_projects = projects.exclude(
            status=Project.STATUS_COMPLETED
        )

        team_names = notion.team_names(notion_team_ids)

        new_items = [
            _local_task_item(t)
            for t in local_tasks.filter(
                created_at__gte=week.start
            ).select_related(
                "board__team",
                "project",
            ).order_by("-created_at")[:NEW_TASK_LIMIT]
        ] + [
            _notion_task_item(t, team_names)
            for t in notion_tasks.filter(
                created_time__gte=week.start
            ).prefetch_related(
                "team_links"
            ).order_by("-created_time")[:NEW_TASK_LIMIT]
        ]

        new_items.sort(
            key=lambda i: i["created_at"] or "",
            reverse=True,
        )

        milestones = [
            {
                "id": p.id,
                "project_name": p.name,
                "type": "Deadline",
                "team": p.team.name,
                "target_date": p.target_date.isoformat(),
                "status": p.status,
                "overdue": p.target_date < today,
            }
            for p in active_projects.filter(
                target_date__isnull=False,
                target_date__lte=today + timedelta(days=MILESTONE_DAYS),
            ).order_by("target_date")[:LIST_LIMIT]
        ]

        # Real project milestones join the project deadlines.
        from projects.models import ProjectMilestone

        for m in ProjectMilestone.objects.filter(
            project__in=active_projects,
            progress__lt=100,
            target_date__isnull=False,
            target_date__lte=today + timedelta(days=MILESTONE_DAYS),
        ).select_related("project__team").order_by("target_date")[:LIST_LIMIT]:
            milestones.append({
                "id": f"milestone-{m.id}",
                "project_name": m.project.name,
                "milestone": m.label,
                "type": "Milestone",
                "team": m.project.team.name,
                "target_date": m.target_date.isoformat(),
                "status": m.project.status,
                "overdue": m.target_date < today,
            })
        milestones.sort(key=lambda item: item["target_date"])
        milestones = milestones[:LIST_LIMIT]

        return Response({
            "teams": _team_overview(team_list),
            "interns": _intern_overview(team_ids),
            "scope": {
                "teams": [
                    {
                        "id": t.id,
                        "name": t.name,
                        "notion_linked": bool(t.notion_team_id),
                    }
                    for t in team_list
                ],
                "week": week.as_dict(),
            },
            "total_interns": _sum(
                len(local_intern_ids),
                extra_notion_interns,
            ),
            "active_projects": active_projects.count(),
            "tasks_completed_this_week": _sum(
                completed_local,
                completed_notion,
            ),
            "pending_tasks": _sum(
                pending_local,
                pending_notion,
            ),
            "project_blockers": _sum(
                blockers_local,
                blockers_notion,
            ),
            "new_tasks": new_items[:NEW_TASK_LIMIT],
            "milestones": milestones,
            "notion": notion.integration_status(),
        })


class InternDashboardView(APIView):
    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        week = report_week()
        today = timezone.localdate()

        profile = UserProfile.objects.filter(user=user).first()
        target_hours = (
            profile.internship_target_hours
            if profile
            else UserProfile.DEFAULT_INTERNSHIP_TARGET_HOURS
        )

        # ---- time ----
        completed = TimeEntry.objects.filter(
            user=user,
            status=TimeEntry.Status.COMPLETED,
        )

        local_seconds = completed.aggregate(
            s=Sum("duration")
        )["s"] or 0

        member = notion.member_for_user(user)
        notion_hours = notion.hours_logged(member)

        local_hours = round(local_seconds / 3600, 2)
        hours_done = round(local_hours + notion_hours, 2)

        day_start = timezone.make_aware(
            datetime.combine(today, time.min),
            timezone.get_current_timezone(),
        )

        today_seconds = (
            completed.filter(
                start_time__gte=day_start,
                start_time__lt=day_start + timedelta(days=1),
            ).aggregate(s=Sum("duration"))["s"] or 0
        )

        running = (
            TimeEntry.objects.filter(
                user=user,
                status=TimeEntry.Status.RUNNING,
            ).select_related("task").first()
        )

        # ---- tasks ----
        multi = Task.assignees.through.objects.filter(
            user=user
        ).values("task_id")

        my_local = (
            Task.objects.filter(
                Q(assigned_to=user) | Q(id__in=multi)
            ).select_related(
                "board__team",
                "project",
            ).distinct()
        )

        my_notion = notion.tasks_for_user(user).prefetch_related(
            "team_links"
        )

        due_this_week_local = my_local.filter(
            due_date__gte=week.start_date,
            due_date__lte=week.end_date,
        ).count()

        due_this_week_notion = my_notion.filter(
            Q(
                due_end__gte=week.start_date,
                due_end__lte=week.end_date,
            )
            | (
                Q(due_end__isnull=True)
                & Q(
                    due_start__gte=week.start_date,
                    due_start__lte=week.end_date,
                )
            )
        ).count()

        in_progress_local = my_local.filter(
            status=Task.STATUS_IN_PROGRESS
        ).count()

        in_progress_notion = my_notion.filter(
            status=NotionTask.STATUS_IN_PROGRESS
        ).count()

        open_items = [
            _local_task_item(t)
            for t in my_local.filter(status__in=OPEN_LOCAL)
        ] + [
            _notion_task_item(t)
            for t in my_notion.filter(status__in=notion.OPEN_STATUSES)
        ]

        open_items.sort(key=_by_due_date)

        horizon = (
            today + timedelta(days=DEADLINE_DAYS)
        ).isoformat()

        deadlines = [
            {
                "title": i["title"],
                "date": i["due_date"],
                "source": i["source"],
                "kind": "task",
                "overdue": i["due_date"] < today.isoformat(),
            }
            for i in open_items
            if i["due_date"] and i["due_date"] <= horizon
        ]

        my_team_ids = list(
            TeamMember.objects.filter(
                user=user
            ).values_list("team_id", flat=True)
        )

        for p in Project.objects.filter(
            team_id__in=my_team_ids,
            target_date__gte=today,
            target_date__lte=today + timedelta(days=DEADLINE_DAYS),
        ).exclude(status=Project.STATUS_COMPLETED):
            deadlines.append({
                "title": p.name,
                "date": p.target_date.isoformat(),
                "source": "flobrain",
                "kind": "project",
                "overdue": False,
            })

        deadlines.sort(key=lambda d: d["date"])

        blockers = [
            i for i in open_items if i["blocked"]
        ]

        # ---- teams and learning ----
        teams = []

        for m in TeamMember.objects.filter(
            user=user
        ).select_related(
            "team"
        ).order_by("team__name"):
            lead = (
                TeamMember.objects.filter(
                    team=m.team,
                    role="lead",
                ).select_related(
                    "user"
                ).order_by("joined_at").first()
            )

            teams.append({
                "id": m.team_id,
                "name": m.team.name,
                "my_role": m.role,
                "lead": _name(lead.user) if lead else "",
                "member_count": m.team.members.count(),
            })

        notion_team_ids = set(
            notion.team_ids_for_member(member)
        ) | set(
            Team.objects.filter(
                id__in=my_team_ids
            ).exclude(
                notion_team_id=None
            ).values_list(
                "notion_team_id",
                flat=True,
            )
        )

        # ---- masterclass assignments and progress ----
        my_masterclass_assignments = (
            MasterclassAssignment.objects.filter(
                user=user
            ).select_related("masterclass")
        )

        # Explicit assignments made through FloBrain.
        explicitly_assigned_ids = set(
            my_masterclass_assignments.values_list(
                "masterclass_id",
                flat=True,
            )
        )

        # Masterclasses linked to the intern's Notion teams.
        team_masterclass_ids = set(
            NotionMasterclass.objects.filter(
                team_links__team_notion_id__in=notion_team_ids
            ).values_list(
                "notion_id",
                flat=True,
            ).distinct()
        )

        # Count each masterclass only once, even if it was both
        # explicitly assigned and linked to multiple teams.
        all_masterclass_ids = (
            explicitly_assigned_ids | team_masterclass_ids
        )

        legacy_masterclass_count = notion.masterclass_count(list(notion_team_ids))
        mirrored_team_masterclass_count = len(team_masterclass_ids)

        masterclasses_assigned = max(
            legacy_masterclass_count,
            mirrored_team_masterclass_count,
        ) + len(explicitly_assigned_ids - team_masterclass_ids)

        masterclasses_completed = my_masterclass_assignments.filter(
            status=MasterclassAssignment.STATUS_COMPLETED
        ).count()

        masterclasses_in_progress = my_masterclass_assignments.filter(
            status=MasterclassAssignment.STATUS_IN_PROGRESS
        ).count()

        # Masterclasses assigned through Notion team links but without
        # a FloBrain assignment record are counted as 0% progress.
        total_masterclass_progress = sum(
            my_masterclass_assignments.values_list(
                "progress",
                flat=True,
            )
        )

        masterclasses_progress = (
            round(
                total_masterclass_progress / masterclasses_assigned
            )
            if masterclasses_assigned
            else 0
        )

        from calendar_app.models import Todo

        todos = [
            {
                "id": t.id,
                "title": t.title,
                "completed": t.completed,
            }
            for t in Todo.objects.filter(
                owner=user,
                completed=False,
            ).order_by("-id")[:5]
        ]

        return Response({
            "hours": {
                "completed": hours_done,
                "target": target_hours,
                "percent": (
                    round(
                        min(100.0, hours_done / target_hours * 100),
                        1,
                    )
                    if target_hours
                    else 0.0
                ),
                "sources": {
                    "flobrain": local_hours,
                    "notion": notion_hours,
                },
            },
            "masterclasses_assigned": masterclasses_assigned,
            "tasks_this_week": _sum(
                due_this_week_local,
                due_this_week_notion,
            ),
            "tasks_in_progress": _sum(
                in_progress_local,
                in_progress_notion,
            ),
            "my_tasks": open_items[:LIST_LIMIT],
            "deadlines": deadlines[:LIST_LIMIT],
            "blockers": blockers[:LIST_LIMIT],
            "teams": teams,
            "learning": {
                "masterclasses_assigned": masterclasses_assigned,
                "masterclasses_completed": masterclasses_completed,
                "masterclasses_in_progress": masterclasses_in_progress,
                "masterclasses_progress": masterclasses_progress,
                "onboarding_status": member.status if member else None,
            },
            "todos": todos,
            "my_time": {
                "today_seconds": today_seconds,
                "running": {
                    "id": running.id,
                    "started_at": running.start_time,
                    "task": running.task.title if running.task_id else None,
                } if running else None,
            },
            "notion": notion.integration_status(),
        })