"""
Time tracking API.

- POST /api/time/start/                begin a timer on a task
- POST /api/time/stop/                 stop the running timer, save the duration
- GET  /api/time/entries/              list the authenticated user's entries
- GET  /api/time/report/me/            personal weekly report
- GET  /api/time/report/team/{id}/     team weekly report (team leads only)

Authentication follows the rest of this project: the custom Bearer-token
helper users.views.get_user_from_request, not DRF's request.user.

Rules decided with the task owner:
- Starting a timer while one is already running is rejected with 409.
- Only a lead of the team may view its report; other users get 403.
- A task can be timed by anyone who can see it (same rule as task comments).
- The project on an entry is optional and must belong to the same team as the
  task's board.
"""
from datetime import date, timedelta

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from projects.models import Project
from tasks.models import Task
from tasks.views import TEAM_ROLE_LEAD, accessible_tasks_for
from teams.models import Team, TeamMember
from users.views import get_user_from_request

from . import reports
from .models import TimeEntry
from .periods import get_report_timezone, report_week, start_of_day
from .serializers import StartTimerSerializer, TimeEntrySerializer

DEFAULT_LIMIT = 100
MAX_LIMIT = 500


def _unauthorized():
    return Response(
        {"detail": "Authentication required. Valid Bearer token required."},
        status=status.HTTP_401_UNAUTHORIZED,
    )


def _bad_request(detail):
    return Response({"detail": detail}, status=status.HTTP_400_BAD_REQUEST)


def _entries():
    return TimeEntry.objects.select_related("task__board", "project")


def _running_entry(user):
    return _entries().filter(user=user, stopped_at__isnull=True).first()


def _already_running(user):
    running = _running_entry(user)
    return Response(
        {
            "detail": "A timer is already running. Stop it before starting another.",
            "running_entry": (
                TimeEntrySerializer(running).data if running else None
            ),
        },
        status=status.HTTP_409_CONFLICT,
    )


@api_view(["POST"])
def start_timer(request):
    user = get_user_from_request(request)
    if not user:
        return _unauthorized()

    serializer = StartTimerSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    task = get_object_or_404(
        Task.objects.select_related("board"),
        id=serializer.validated_data["task_id"],
    )
    if not accessible_tasks_for(user).filter(pk=task.pk).exists():
        return Response(
            {"detail": "You do not have access to this task's board."},
            status=status.HTTP_403_FORBIDDEN,
        )

    project = None
    project_id = serializer.validated_data.get("project_id")
    if project_id is not None:
        project = Project.objects.filter(id=project_id).first()
        if project is None:
            return Response(
                {"project_id": ["Project not found."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        board_team_id = task.board.team_id
        if board_team_id is None or project.team_id != board_team_id:
            return Response(
                {
                    "project_id": [
                        "The project must belong to the same team as the "
                        "task's board."
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    if _running_entry(user):
        return _already_running(user)

    try:
        with transaction.atomic():
            entry = TimeEntry.objects.create(
                user=user,
                task=task,
                project=project,
                started_at=timezone.now(),
            )
    except IntegrityError:
        # Two start requests raced; the database allowed only one.
        return _already_running(user)

    return Response(
        TimeEntrySerializer(_entries().get(pk=entry.pk)).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
def stop_timer(request):
    user = get_user_from_request(request)
    if not user:
        return _unauthorized()

    with transaction.atomic():
        entry = (
            TimeEntry.objects.select_for_update()
            .filter(user=user, stopped_at__isnull=True)
            .first()
        )
        if entry is None:
            return Response(
                {"detail": "No running timer to stop."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Never store a stop before the start, even if the clock moved back.
        stopped_at = max(timezone.now(), entry.started_at)
        entry.stopped_at = stopped_at
        entry.duration_seconds = int(
            (stopped_at - entry.started_at).total_seconds()
        )
        entry.save(
            update_fields=["stopped_at", "duration_seconds", "updated_at"]
        )

    return Response(TimeEntrySerializer(_entries().get(pk=entry.pk)).data)


def _int_param(request, name, minimum):
    """Returns (value, error_response). value is None when absent."""
    raw = request.query_params.get(name)
    if raw is None or raw == "":
        return None, None
    try:
        value = int(raw)
    except ValueError:
        return None, _bad_request(f"{name} must be an integer.")
    if value < minimum:
        return None, _bad_request(f"{name} must be at least {minimum}.")
    return value, None


def _date_param(request, name):
    """Returns (date, error_response). date is None when absent."""
    raw = request.query_params.get(name)
    if raw is None or raw == "":
        return None, None
    try:
        return date.fromisoformat(raw), None
    except ValueError:
        return None, _bad_request(f"{name} must be a date like 2026-11-30.")


@api_view(["GET"])
def list_entries(request):
    """
    Query parameters (all optional):
    - task_id: only entries on this task;
    - from, to: inclusive dates (YYYY-MM-DD) in REPORT_TIMEZONE;
    - limit: page size, default 100, at most 500;
    - offset: how many entries to skip.
    """
    user = get_user_from_request(request)
    if not user:
        return _unauthorized()

    task_id, error = _int_param(request, "task_id", 1)
    if error:
        return error
    limit, error = _int_param(request, "limit", 1)
    if error:
        return error
    offset, error = _int_param(request, "offset", 0)
    if error:
        return error
    date_from, error = _date_param(request, "from")
    if error:
        return error
    date_to, error = _date_param(request, "to")
    if error:
        return error

    limit = min(limit or DEFAULT_LIMIT, MAX_LIMIT)
    offset = offset or 0

    entries = _entries().filter(user=user)
    if task_id is not None:
        entries = entries.filter(task_id=task_id)
    if date_from is not None or date_to is not None:
        tz = get_report_timezone()
        if date_from is not None:
            entries = entries.filter(started_at__gte=start_of_day(date_from, tz))
        if date_to is not None:
            entries = entries.filter(
                started_at__lt=start_of_day(date_to + timedelta(days=1), tz)
            )

    page = entries[offset : offset + limit]
    return Response(TimeEntrySerializer(page, many=True).data)


def _requested_week(request):
    """Returns (WeekWindow, error_response) from the optional ?week_of=."""
    raw = request.query_params.get("week_of")
    if raw is None or raw == "":
        return report_week(), None
    try:
        return report_week(date.fromisoformat(raw)), None
    except ValueError:
        return None, _bad_request("week_of must be a date like 2026-11-25.")


@api_view(["GET"])
def my_report(request):
    """
    Hours logged by the authenticated user in one report week.

    Optional ?week_of=YYYY-MM-DD picks the week containing that date;
    the default is the current week.
    """
    user = get_user_from_request(request)
    if not user:
        return _unauthorized()

    window, error = _requested_week(request)
    if error:
        return error

    return Response(reports.personal_report(user, window))


@api_view(["GET"])
def team_report(request, team_id):
    """
    Hours logged on a team's boards: per member, per project, and this week
    against last week. Only a lead of the team may view it.
    """
    user = get_user_from_request(request)
    if not user:
        return _unauthorized()

    team = get_object_or_404(Team, id=team_id)

    is_lead = TeamMember.objects.filter(
        team=team, user=user, role=TEAM_ROLE_LEAD
    ).exists()
    if not is_lead:
        return Response(
            {"detail": "Only a lead of this team can view its time report."},
            status=status.HTTP_403_FORBIDDEN,
        )

    window, error = _requested_week(request)
    if error:
        return error

    return Response(reports.team_report(team, window))
