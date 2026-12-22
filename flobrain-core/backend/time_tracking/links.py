"""Validates the task / room / project a time entry is linked to."""

from chat.models import ChatRoom, ChatRoomMember
from projects.models import Project
from projects.views import accessible_projects
from tasks.models import Task
from tasks.views import accessible_tasks_for

from .timer import TimerError


def resolve_links(user, data, entry=None):
    """
    Turn ``task_id`` / ``room_id`` / ``project_id`` / ``task_label`` into
    model field values. Raises TimerError (400/403/404) when a link is not
    allowed. Only keys present in ``data`` are returned.
    """

    fields = {}

    task = getattr(entry, "task", None) if entry else None
    if "task_id" in data:
        task = None
        if data["task_id"] is not None:
            task = Task.objects.select_related("board").filter(pk=data["task_id"]).first()
            if task is None:
                raise TimerError({"detail": "Task not found."}, status=404)
            if not accessible_tasks_for(user).filter(pk=task.pk).exists():
                raise TimerError({"detail": "You do not have access to this task's board."}, status=403)
        fields["task"] = task
        if task is not None:
            # An entry links to one work item; the task replaces the others.
            fields["todo"] = None
            fields["calendar_event"] = None
            fields["task_label"] = ""

    if "task_label" in data and not (task is not None and "task_id" in data):
        fields["task_label"] = data["task_label"] or ""
        if data["task_label"] and "task_id" not in data:
            fields["task"] = None
            task = None

    if "description" in data:
        fields["description"] = data["description"] or ""

    if "room_id" in data:
        room = None
        if data["room_id"] is not None:
            room = ChatRoom.objects.filter(pk=data["room_id"]).first()
            is_member = room is not None and ChatRoomMember.objects.filter(room=room, user=user).exists()
            if not is_member:
                raise TimerError({"room_id": ["Room not found."]}, status=400)
        fields["room"] = room

    project_given = "project_id" in data
    project = getattr(entry, "project", None) if entry else None
    if project_given:
        project = None
        if data["project_id"] is not None:
            project = Project.objects.filter(pk=data["project_id"]).first()
            if project is None:
                raise TimerError({"project_id": ["Project not found."]})
        fields["project"] = project

    # The project must match the task's team (checked whenever either changes).
    if project is not None and (project_given or "task_id" in data):
        if task is not None:
            board_team_id = task.board.team_id
            if board_team_id is None or project.team_id != board_team_id:
                raise TimerError({
                    "project_id": ["The project must belong to the same team as the task's board."],
                })
        elif not accessible_projects(user).filter(pk=project.pk).exists():
            raise TimerError({"project_id": ["Project not found."]})

    return fields
