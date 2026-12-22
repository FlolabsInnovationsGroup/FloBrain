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

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response

from flobrain.api_support import V2WriteThrottle, authenticate, forbidden, unauthorized
from projects.views import accessible_projects
from tasks.views import accessible_tasks_for

from . import timer
from .goals import goal_with_progress, goals_with_progress
from .kimai.client import KimaiClient, KimaiError, kimai_enabled
from .kimai.sync import sync_status
from .links import resolve_links
from .models import TimeEntry, TimeGoal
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

def _require_goal_access(user, data):
    """A project or task the user cannot see is reported as 404."""
    if data.get("project_id") is not None:
        get_object_or_404(accessible_projects(user), pk=data["project_id"])
    if data.get("task_id") is not None:
        get_object_or_404(accessible_tasks_for(user), pk=data["task_id"])


@api_view(["GET", "POST"])
@throttle_classes([V2WriteThrottle])
def goals(request):
    """
    GET  /api/time/goals/   every goal of the signed-in user, with progress
    POST /api/time/goals/   create one
    """
    user = authenticate(request)
    if not user:
        return unauthorized()

    if request.method == "GET":
        rows = goals_with_progress(user)
        return Response(TimeGoalSerializer(rows, many=True).data)

    if TimeGoal.objects.filter(user=user).count() >= MAX_GOALS:
        return Response(
            {"detail": f"You can have at most {MAX_GOALS} goals."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    serializer = TimeGoalSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    _require_goal_access(user, serializer.validated_data)
    goal = serializer.save(user=user)
    goal_with_progress(goal)
    return Response(TimeGoalSerializer(goal).data, status=status.HTTP_201_CREATED)


@api_view(["PATCH", "DELETE"])
@throttle_classes([V2WriteThrottle])
def goal_detail(request, goal_id):
    """
    PATCH  /api/time/goals/{id}/
    DELETE /api/time/goals/{id}/
    """
    user = authenticate(request)
    if not user:
        return unauthorized()

    goal = get_object_or_404(
        TimeGoal.objects.select_related("project", "task"),
        pk=goal_id,
        user=user,
    )

    if request.method == "DELETE":
        goal.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    serializer = TimeGoalSerializer(goal, data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    _require_goal_access(user, serializer.validated_data)
    goal = serializer.save()
    goal_with_progress(goal)
    return Response(TimeGoalSerializer(goal).data)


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

