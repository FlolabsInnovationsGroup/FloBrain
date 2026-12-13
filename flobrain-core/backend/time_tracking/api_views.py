
"""
CRUD and timer APIs for /api/time-entries/.

Uses FloBrain's custom Bearer-token authentication.
"""

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from calendar_app.models import CalendarEvent, Todo
from projects.models import Project
from tasks.models import Task
from tasks.views import accessible_tasks_for
from teams.models import TeamMember
from users.views import get_user_from_request

from . import timer
from .models import TimeEntry
from .serializers import TimeEntryAPISerializer


def _unauthorized():
    return Response(
        {"detail": "Authentication required. Valid Bearer token required."},
        status=status.HTTP_401_UNAUTHORIZED,
    )


def _entries():
    return TimeEntry.objects.select_related(
        "task__board",
        "todo",
        "calendar_event",
        "project",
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
            "active_entry": (
                TimeEntryAPISerializer(running).data
                if running else None
            ),
        },
        status=status.HTTP_409_CONFLICT,
    )


def _validate_related_access(user, task, todo, event, project):
    """
    Validate access to every linked record.

    Returns an error Response or None.
    """

    if task is not None:
        if not accessible_tasks_for(user).filter(pk=task.pk).exists():
            return Response(
                {"task_id": "You do not have access to this Task."},
                status=status.HTTP_403_FORBIDDEN,
            )

    if todo is not None and todo.owner_id != user.id:
        return Response(
            {"todo_id": "You do not have access to this To-Do."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if event is not None and event.owner_id != user.id:
        return Response(
            {
                "calendar_event_id": (
                    "You do not have access to this Calendar Event."
                )
            },
            status=status.HTTP_403_FORBIDDEN,
        )

    if project is not None:
        if task is not None:
            # A Task-linked project must belong to the Task's board team.
            if (
                task.board.team_id is None
                or project.team_id != task.board.team_id
            ):
                return Response(
                    {
                        "project_id": (
                            "The Project must belong to the same team "
                            "as the Task's board."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # For independent, To-Do, or Event entries, the user must
        # be a member of the Project's team.
        if not TeamMember.objects.filter(
            team_id=project.team_id,
            user=user,
        ).exists():
            return Response(
                {"project_id": "You do not have access to this Project."},
                status=status.HTTP_403_FORBIDDEN,
            )

    return None


def _effective_relations(serializer, instance=None):
    attrs = serializer.validated_data

    task = attrs.get(
        "task",
        getattr(instance, "task", None),
    )
    todo = attrs.get(
        "todo",
        getattr(instance, "todo", None),
    )
    event = attrs.get(
        "calendar_event",
        getattr(instance, "calendar_event", None),
    )
    project = attrs.get(
        "project",
        getattr(instance, "project", None),
    )

    return task, todo, event, project


def _serialize_entry(entry):
    return TimeEntryAPISerializer(entry).data


@api_view(["GET", "POST"])
def time_entry_list_create(request):
    """
    GET  /api/time-entries/
    POST /api/time-entries/
    """

    user = get_user_from_request(request)

    if not user:
        return _unauthorized()

    if request.method == "GET":
        entries = _entries().filter(user=user)

        task_id = request.query_params.get("task_id")
        todo_id = request.query_params.get("todo_id")
        event_id = request.query_params.get("calendar_event_id")
        entry_status = request.query_params.get("status")

        if task_id:
            entries = entries.filter(task_id=task_id)

        if todo_id:
            entries = entries.filter(todo_id=todo_id)

        if event_id:
            entries = entries.filter(calendar_event_id=event_id)

        if entry_status:
            if entry_status not in (
                TimeEntry.Status.RUNNING,
                TimeEntry.Status.COMPLETED,
            ):
                return Response(
                    {"status": "Invalid status filter."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            entries = entries.filter(status=entry_status)

        return Response(
            TimeEntryAPISerializer(entries, many=True).data
        )

    # POST: create a running timer or a completed manual entry.
    payload = request.data.copy()

    # A new timer without an explicit start time starts now.
    if not payload.get("start_time") and not payload.get("end_time"):
        payload["start_time"] = timezone.now().isoformat()

    serializer = TimeEntryAPISerializer(
        data=payload,
        context={"user": user},
    )

    if not serializer.is_valid():
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    task, todo, event, project = _effective_relations(serializer)

    access_error = _validate_related_access(
        user, task, todo, event, project
    )
    if access_error:
        return access_error

    if (
        serializer.validated_data.get("status")
        == TimeEntry.Status.RUNNING
        and _running_entry(user)
    ):
        return _already_running(user)

    try:
        with transaction.atomic():
            entry = serializer.save(user=user)
            timer.register_new(entry)
    except IntegrityError:
        # The database constraint protects against simultaneous starts.
        return _already_running(user)

    entry = _entries().get(pk=entry.pk)

    return Response(
        _serialize_entry(entry),
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
def active_time_entry(request):
    """
    GET /api/time-entries/active/
    """

    user = get_user_from_request(request)

    if not user:
        return _unauthorized()

    entry = _running_entry(user)

    return Response({
        "active_entry": (
            _serialize_entry(entry) if entry else None
        )
    })


@api_view(["POST"])
def stop_time_entry(request):
    """
    POST /api/time-entries/stop/
    """

    user = get_user_from_request(request)

    if not user:
        return _unauthorized()

    with transaction.atomic():
        entry = (
            TimeEntry.objects.select_for_update()
            .filter(
                user=user,
                status=TimeEntry.Status.RUNNING,
            )
            .first()
        )

        if entry is None:
            return Response(
                {"detail": "No running timer to stop."},
                status=status.HTTP_404_NOT_FOUND,
            )

        timer.stop_locked(entry)

    entry = _entries().get(pk=entry.pk)

    return Response(_serialize_entry(entry))


@api_view(["GET", "PATCH", "DELETE"])
def time_entry_detail(request, pk):
    """
    GET    /api/time-entries/{id}/
    PATCH  /api/time-entries/{id}/
    DELETE /api/time-entries/{id}/
    """

    user = get_user_from_request(request)

    if not user:
        return _unauthorized()

    entry = get_object_or_404(
        _entries(),
        pk=pk,
        user=user,
    )

    if request.method == "GET":
        return Response(_serialize_entry(entry))

    if request.method == "DELETE":
        with transaction.atomic():
            timer.delete_entry(entry)
        return Response(status=status.HTTP_204_NO_CONTENT)

    # Timer state transitions must happen through the stop endpoint.
    if "status" in request.data:
        return Response(
            {
                "status": (
                    "Use the stop endpoint to complete a running timer. "
                    "A completed entry cannot be restarted."
                )
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    # Validate the updated fields against the existing entry.
    serializer = TimeEntryAPISerializer(
        entry,
        data=request.data,
        partial=True,
        context={"user": user},
    )

    if not serializer.is_valid():
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    task, todo, event, project = _effective_relations(
        serializer,
        instance=entry,
    )

    access_error = _validate_related_access(
        user, task, todo, event, project
    )
    if access_error:
        return access_error

    # Recalculate duration when a completed entry's time range changes.
    update_data = dict(serializer.validated_data)

    if (
        entry.status == TimeEntry.Status.COMPLETED
        and (
            "start_time" in update_data
            or "end_time" in update_data
        )
    ):
        start_time = update_data.get("start_time", entry.start_time)
        end_time = update_data.get("end_time", entry.end_time)

        update_data["duration"] = int(
            (end_time - start_time).total_seconds()
        )
        # Edited times replace the recorded pauses.
        update_data["paused_seconds"] = 0
        times_changed = True
    else:
        times_changed = False

    with transaction.atomic():
        for field, value in update_data.items():
            setattr(entry, field, value)

        entry.save()

        if times_changed:
            timer.reset_segments(entry)
        timer.entry_changed(entry)

    entry = _entries().get(pk=entry.pk)

    return Response(_serialize_entry(entry))