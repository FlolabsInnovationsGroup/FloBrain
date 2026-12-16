"""
Time tracking API.

- POST /api/time/start/
- POST /api/time/stop/
- GET  /api/time/entries/
- GET  /api/time/report/me/
- GET  /api/time/report/team/{id}/

Authentication uses the custom Bearer-token helper.
"""

from datetime import date, timedelta
import re

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response

from tasks.views import TEAM_ROLE_LEAD
from teams.models import Team, TeamMember
from users.views import get_user_from_request

from flobrain.api_support import V2WriteThrottle

from . import reports, timer
from .links import resolve_links
from .timer import TimerError
from .models import TimeEntry
from .periods import (
    get_report_timezone,
    month_window_for,
    report_week,
    start_of_day,
)
from .serializers import StartTimerSerializer, TimeEntrySerializer

DEFAULT_LIMIT = 100
MAX_LIMIT = 500


def _unauthorized():
    return Response(
        {"detail": "Authentication required. Valid Bearer token required."},
        status=status.HTTP_401_UNAUTHORIZED,
    )


def _bad_request(detail):
    return Response(
        {"detail": detail},
        status=status.HTTP_400_BAD_REQUEST,
    )


def _entries():
    return TimeEntry.objects.select_related(
        "task__board",
        "project",
        "room",
        "todo",
        "calendar_event",
    )


def _running_entry(user):
    return _entries().filter(
        user=user,
        status=TimeEntry.Status.RUNNING,
    ).first()


def _already_running(user):
    running = _running_entry(user)
    return Response(
        {
            "detail": (
                "A timer is already running. "
                "Stop it before starting another."
            ),
            "running_entry": (
                TimeEntrySerializer(running).data if running else None
            ),
        },
        status=status.HTTP_409_CONFLICT,
    )


@api_view(["POST"])
@throttle_classes([V2WriteThrottle])
def start_timer(request):
    """
    Start a session. Body: ``task_id`` and/or ``task_label``, optional
    ``description``, ``room_id``, ``project_id``. 409 while another
    session is running or paused.
    """
    user = get_user_from_request(request)
    if not user:
        return _unauthorized()

    serializer = StartTimerSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        fields = resolve_links(user, serializer.validated_data)
    except TimerError as exc:
        return Response(exc.detail, status=exc.status)

    if _running_entry(user):
        return _already_running(user)

    try:
        with transaction.atomic():
            entry = TimeEntry.objects.create(
                user=user,
                start_time=timezone.now(),
                status=TimeEntry.Status.RUNNING,
                **fields,
            )
            timer.open_session(entry)
    except IntegrityError:
        return _already_running(user)

    entry = _entries().get(pk=entry.pk)

    return Response(
        TimeEntrySerializer(entry).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@throttle_classes([V2WriteThrottle])
def stop_timer(request):
    user = get_user_from_request(request)
    if not user:
        return _unauthorized()

    with transaction.atomic():
        entry = timer.active_entry_for_update(user)

        if entry is None:
            return Response(
                {"detail": "No running timer to stop."},
                status=status.HTTP_404_NOT_FOUND,
            )

        timer.stop_locked(entry)

    entry = _entries().get(pk=entry.pk)

    return Response(TimeEntrySerializer(entry).data)


def _int_param(request, name, minimum):
    """Returns (value, error_response). Value is None when absent."""
    raw = request.query_params.get(name)

    if raw is None or raw == "":
        return None, None

    try:
        value = int(raw)
    except ValueError:
        return None, _bad_request(f"{name} must be an integer.")

    if value < minimum:
        return None, _bad_request(
            f"{name} must be at least {minimum}."
        )

    return value, None


def _date_param(request, name):
    """Returns (date, error_response). Date is None when absent."""
    raw = request.query_params.get(name)

    if raw is None or raw == "":
        return None, None

    try:
        return date.fromisoformat(raw), None
    except ValueError:
        return None, _bad_request(
            f"{name} must be a date like 2026-11-30."
        )


@api_view(["GET", "POST"])
@throttle_classes([V2WriteThrottle])
def list_entries(request):
    """
    GET lists the member's entries; POST logs time by hand (see
    timer_views.create_manual_entry).

    Optional query parameters:
    - task_id: filter by task
    - from, to: inclusive dates (YYYY-MM-DD)
    - limit: default 100, maximum 500
    - offset: number of entries to skip
    """
    user = get_user_from_request(request)

    if not user:
        return _unauthorized()

    if request.method == "POST":
        from .timer_views import create_manual_entry

        return create_manual_entry(request, user)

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
            entries = entries.filter(
                start_time__gte=start_of_day(date_from, tz)
            )

        if date_to is not None:
            entries = entries.filter(
                start_time__lt=start_of_day(
                    date_to + timedelta(days=1),
                    tz,
                )
            )

    page = entries[offset:offset + limit]

    return Response(
        TimeEntrySerializer(page, many=True).data
    )


def _has_conflicting_report_periods(request):
    """Both non-empty month and week_of parameters are not allowed."""
    month = request.query_params.get("month")
    week_of = request.query_params.get("week_of")

    return bool(month) and bool(week_of)


def _requested_month(request):
    """Returns (MonthWindow, error_response); None when month is absent."""
    raw = request.query_params.get("month")

    if raw is None or raw == "":
        return None, None

    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", raw):
        return None, _bad_request(
            "month must use the YYYY-MM format, for example 2026-11."
        )

    year, month = map(int, raw.split("-"))

    # Python dates do not support year zero.
    if year < 1:
        return None, _bad_request(
            "month must contain a valid year."
        )

    tz = get_report_timezone()
    current_date = timezone.now().astimezone(tz).date()

    requested_index = year * 12 + month
    current_index = current_date.year * 12 + current_date.month

    if requested_index > current_index:
        return None, _bad_request("Future months are not allowed.")

    if current_index - requested_index > 24:
        return None, _bad_request(
            "Reports are limited to the current month and previous 24 months."
        )

    return month_window_for(date(year, month, 1), tz), None


def _requested_week(request):
    """Returns (WeekWindow, error_response) from optional ?week_of=."""
    raw = request.query_params.get("week_of")

    if raw is None or raw == "":
        return report_week(), None

    try:
        return report_week(date.fromisoformat(raw)), None
    except ValueError:
        return None, _bad_request(
            "week_of must be a date like 2026-11-25."
        )


@api_view(["GET"])
def my_report(request):
    user = get_user_from_request(request)

    if not user:
        return _unauthorized()

    if _has_conflicting_report_periods(request):
        return _bad_request(
            "Use either month or week_of, not both."
        )

    month_window, error = _requested_month(request)

    if error:
        return error

    if month_window is not None:
        return Response(
            reports.personal_month_report(user, month_window)
        )

    window, error = _requested_week(request)

    if error:
        return error

    return Response(
        reports.personal_report(user, window)
    )


@api_view(["GET"])
def team_report(request, team_id):
    user = get_user_from_request(request)

    if not user:
        return _unauthorized()

    team = get_object_or_404(Team, id=team_id)

    is_admin = user.roles.filter(name="admin").exists()

    is_lead = TeamMember.objects.filter(
        team=team,
        user=user,
        role=TEAM_ROLE_LEAD,
    ).exists()

    if not (is_lead or is_admin):
        return Response(
            {
                "detail": (
                    "Only a team lead or admin can view this team's time report."
                )
            },
            status=status.HTTP_403_FORBIDDEN,
        )

    if _has_conflicting_report_periods(request):
        return _bad_request(
            "Use either month or week_of, not both."
        )

    month_window, error = _requested_month(request)

    if error:
        return error

    if month_window is not None:
        return Response(
            reports.team_month_report(team, month_window)
        )

    window, error = _requested_week(request)

    if error:
        return error

    return Response(
        reports.team_report(team, window)
    )