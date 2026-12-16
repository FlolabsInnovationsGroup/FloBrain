"""
Flo-Timer endpoints added for the V2 timer screens (Kimai-backed).

- GET   /api/time/current/            active session (running or paused) or null
- PATCH /api/time/current/            edit description / task / room / project while tracking
- POST  /api/time/pause/              pause the running session
- POST  /api/time/resume/             resume the paused session
- POST  /api/time/entries/            log time by hand ("Log time")
- GET/PATCH/DELETE /api/time/entries/{id}/
- GET/POST /api/time/goals/ , PATCH/DELETE /api/time/goals/{id}/
- GET   /api/time/kimai/status/       Kimai sync health (admins)
"""

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response

from flobrain.api_support import V2WriteThrottle, authenticate, forbidden, unauthorized

from . import timer
from .kimai.client import KimaiClient, KimaiError, kimai_enabled
from .kimai.sync import sync_status
from .links import resolve_links
from .models import TimeEntry, TimeGoal
from .periods import get_report_timezone, report_week, start_of_day
from .serializers import ManualEntrySerializer, SessionUpdateSerializer, TimeEntrySerializer, TimeGoalSerializer
from .timer import TimerError

MAX_GOALS = 50


def _entries():
    return TimeEntry.objects.select_related("task__board", "project", "room", "todo", "calendar_event")


def _payload(entry):
    return TimeEntrySerializer(_entries().get(pk=entry.pk)).data


def _error(exc: TimerError):
    detail = exc.detail if isinstance(exc.detail, dict) else {"detail": exc.detail}
    return Response(detail, status=exc.status)


# ----------------------------------------------------------------------
# Active session
# ----------------------------------------------------------------------

@api_view(["GET", "PATCH"])
@throttle_classes([V2WriteThrottle])
def current_session(request):
    user = authenticate(request)
    if not user:
        return unauthorized()

    if request.method == "GET":
        entry = _entries().filter(user=user, status=TimeEntry.Status.RUNNING).first()
        return Response({
            "entry": TimeEntrySerializer(entry).data if entry else None,
            "server_time": timezone.now(),
        })

    serializer = SessionUpdateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = dict(serializer.validated_data)
    if "start_time" in data or "end_time" in data:
        return Response(
            {"detail": "Times of a running session cannot be edited; stop it first."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    with transaction.atomic():
        entry = timer.active_entry_for_update(user)
        if entry is None:
            return Response({"detail": "No active session."}, status=status.HTTP_404_NOT_FOUND)
        try:
            fields = resolve_links(user, data, entry=entry)
        except TimerError as exc:
            return _error(exc)
        for name, value in fields.items():
            setattr(entry, name, value)
        if not entry.task_id and not entry.task_label and not entry.description:
            return Response(
                {"task_id": ["Pick a task, or type what you are working on."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        entry.save()
        timer.entry_changed(entry)
    return Response(_payload(entry))


@api_view(["POST"])
@throttle_classes([V2WriteThrottle])
def pause_session(request):
    user = authenticate(request)
    if not user:
        return unauthorized()
    try:
        entry = timer.pause(user)
    except TimerError as exc:
        return _error(exc)
    return Response(_payload(entry))


@api_view(["POST"])
@throttle_classes([V2WriteThrottle])
def resume_session(request):
    user = authenticate(request)
    if not user:
        return unauthorized()
    try:
        entry = timer.resume(user)
    except TimerError as exc:
        return _error(exc)
    return Response(_payload(entry))


# ----------------------------------------------------------------------
# Entries (manual logging and editing)
# ----------------------------------------------------------------------

def create_manual_entry(request, user):
    serializer = ManualEntrySerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = dict(serializer.validated_data)
    start, end = data.pop("start_time"), data.pop("end_time")
    try:
        with transaction.atomic():
            # Lock the member's rows so two requests cannot both pass the
            # overlap check.
            list(TimeEntry.objects.select_for_update().filter(user=user).values_list("pk", flat=True))
            fields = resolve_links(user, data)
            entry = timer.create_manual(user, start=start, end=end, **fields)
    except TimerError as exc:
        return _error(exc)
    return Response(_payload(entry), status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH", "DELETE"])
@throttle_classes([V2WriteThrottle])
def entry_detail(request, entry_id):
    user = authenticate(request)
    if not user:
        return unauthorized()

    entry = get_object_or_404(_entries(), pk=entry_id, user=user)

    if request.method == "GET":
        return Response(TimeEntrySerializer(entry).data)

    if request.method == "DELETE":
        if entry.is_running:
            return Response(
                {"detail": "Stop the session before deleting it."},
                status=status.HTTP_409_CONFLICT,
            )
        with transaction.atomic():
            timer.delete_entry(entry)
        return Response(status=status.HTTP_204_NO_CONTENT)

    serializer = SessionUpdateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = dict(serializer.validated_data)

    try:
        with transaction.atomic():
            entry = TimeEntry.objects.select_for_update(of=("self",)).select_related(
                "task__board", "project"
            ).get(pk=entry.pk)
            times = {key: data.pop(key) for key in ("start_time", "end_time") if key in data}
            if times and entry.is_running:
                raise TimerError({"detail": "Times of a running session cannot be edited; stop it first."})
            fields = resolve_links(user, data, entry=entry)
            for name, value in fields.items():
                setattr(entry, name, value)
            if not entry.task_id and not entry.task_label and not entry.description:
                raise TimerError({"task_id": ["Pick a task, or type what you worked on."]})
            if times:
                timer.set_completed_range(
                    entry,
                    times.get("start_time", entry.start_time),
                    times.get("end_time", entry.end_time),
                )
            entry.save()
            timer.entry_changed(entry)
    except TimerError as exc:
        return _error(exc)
    return Response(_payload(entry))


# ----------------------------------------------------------------------
# Goals
# ----------------------------------------------------------------------

def _goal_window(goal, today):
    tz = get_report_timezone()
    if goal.period == TimeGoal.PERIOD_WEEKLY:
        week = report_week(today)
        return week.start, week.end
    if goal.period == TimeGoal.PERIOD_MONTHLY:
        first = today.replace(day=1)
        following = (first + timedelta(days=32)).replace(day=1)
        return start_of_day(first, tz), start_of_day(following, tz)
    created = timezone.localtime(goal.created_at, tz).date()
    return start_of_day(created, tz), start_of_day(goal.deadline + timedelta(days=1), tz)


def _goal_data(goal, today):
    start, end = _goal_window(goal, today)
    entries = TimeEntry.objects.filter(
        user_id=goal.user_id,
        status=TimeEntry.Status.COMPLETED,
        start_time__gte=start,
        start_time__lt=end,
    )
    if goal.project_id:
        entries = entries.filter(project_id=goal.project_id)
    tracked = entries.aggregate(total=Sum("duration"))["total"] or 0
    target = goal.target_seconds

    now = timezone.now()
    if tracked >= target:
        state = "completed"
    else:
        # On track when tracked time keeps pace with the time elapsed.
        span = (end - start).total_seconds() or 1
        elapsed = min(max((now - start).total_seconds(), 0), span)
        expected = target * elapsed / span
        state = "at-risk" if now >= end or tracked + 3600 < expected * 0.8 else "on-track"

    if goal.period == TimeGoal.PERIOD_DEADLINE:
        label = f"{'Completed' if state == 'completed' else 'Deadline'} · {goal.deadline.strftime('%b')} {goal.deadline.day}"
        note = "Deadline goal"
    else:
        label = "This week" if goal.period == TimeGoal.PERIOD_WEEKLY else today.strftime("%B")
        note = "Weekly target" if goal.period == TimeGoal.PERIOD_WEEKLY else "Monthly target"

    return {
        "id": str(goal.id),
        "title": goal.title,
        "project_id": goal.project_id,
        "scope": goal.project.name if goal.project_id else "All projects",
        "period": goal.period,
        "deadline": goal.deadline.isoformat() if goal.deadline else None,
        "status": state,
        "tracked_seconds": tracked,
        "target_seconds": target,
        "tracked_hours": round(tracked / 3600, 2),
        "target_hours": round(target / 3600, 2),
        "progress": min(100, round(tracked * 100 / target)) if target else 0,
        "date_label": label,
        "note": note,
        "created_at": goal.created_at,
    }


def _apply_goal(goal, data, user):
    from projects.views import accessible_projects

    if "project_id" in data:
        project = None
        if data["project_id"] is not None:
            project = accessible_projects(user).filter(pk=data["project_id"]).first()
            if project is None:
                raise TimerError({"project_id": ["Project not found."]})
        goal.project = project
    if "title" in data:
        goal.title = data["title"]
    if "target_hours" in data:
        goal.target_seconds = int(Decimal(data["target_hours"]) * 3600)
    if "period" in data:
        goal.period = data["period"]
    if "deadline" in data:
        goal.deadline = data["deadline"]


@api_view(["GET", "POST"])
@throttle_classes([V2WriteThrottle])
def goals(request):
    user = authenticate(request)
    if not user:
        return unauthorized()
    today = timezone.localdate(timezone=get_report_timezone())

    if request.method == "GET":
        rows = [_goal_data(goal, today) for goal in TimeGoal.objects.filter(user=user).select_related("project")]
        summary = {key: sum(1 for row in rows if row["status"] == key) for key in ("on-track", "at-risk", "completed")}
        return Response({"count": len(rows), "summary": summary, "results": rows})

    if TimeGoal.objects.filter(user=user).count() >= MAX_GOALS:
        return Response({"detail": f"You can have at most {MAX_GOALS} goals."}, status=status.HTTP_400_BAD_REQUEST)
    serializer = TimeGoalSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    goal = TimeGoal(user=user)
    try:
        _apply_goal(goal, serializer.validated_data, user)
    except TimerError as exc:
        return _error(exc)
    goal.save()
    return Response(_goal_data(goal, today), status=status.HTTP_201_CREATED)


@api_view(["PATCH", "DELETE"])
@throttle_classes([V2WriteThrottle])
def goal_detail(request, goal_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    goal = get_object_or_404(TimeGoal.objects.select_related("project"), pk=goal_id, user=user)

    if request.method == "DELETE":
        goal.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    serializer = TimeGoalSerializer(goal, data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        _apply_goal(goal, serializer.validated_data, user)
    except TimerError as exc:
        return _error(exc)
    goal.save()
    today = timezone.localdate(timezone=get_report_timezone())
    return Response(_goal_data(goal, today))


# ----------------------------------------------------------------------
# Kimai status (operations)
# ----------------------------------------------------------------------

@api_view(["GET"])
def kimai_status(request):
    user = authenticate(request)
    if not user:
        return unauthorized()
    if not user.roles.filter(name="admin").exists():
        return forbidden("Only admins can view the Kimai sync status.")

    data = sync_status()
    data["reachable"] = None
    data["version"] = None
    if kimai_enabled():
        try:
            info = KimaiClient().ping()
            data["reachable"] = True
            data["version"] = info.get("version")
        except KimaiError:
            data["reachable"] = False
    return Response(data)


__all__ = [
    "create_manual_entry",
    "current_session",
    "entry_detail",
    "goal_detail",
    "goals",
    "kimai_status",
    "pause_session",
    "resume_session",
]

