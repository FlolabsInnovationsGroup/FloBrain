
from django.db.models import F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db import transaction

from rest_framework import status
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response

from flobrain.api_support import V2WriteThrottle
from teams.models import Team, TeamMember
from users.models import User
from users.views import get_user_from_request
from notifications.services import notify

from .assignment_serializers import (
    AssignmentTaskSerializer,
    AssignTaskInputSerializer,
)
from .models import Board, Task
from .serializers import (
    TaskDetailSerializer,
    TaskSerializer,
    TaskUpdateSerializer,
    TaskWriteSerializer,
)


def get_personal_board(user):
    board, created = Board.objects.get_or_create(
        owner=user,
        board_type=Board.BOARD_TYPE_PERSONAL,
        defaults={"name": "Personal Board"},
    )
    return board


def track_completion(task, old_status, user):
    """Record who completed a task and when (personal AND team boards)."""
    if old_status != Task.STATUS_DONE and task.status == Task.STATUS_DONE:
        task.completed_by = user
        task.completed_at = timezone.now()
        task.save(update_fields=["completed_by", "completed_at"])

    elif old_status == Task.STATUS_DONE and task.status != Task.STATUS_DONE:
        task.completed_by = None
        task.completed_at = None
        task.save(update_fields=["completed_by", "completed_at"])


def _can_manage_people(user, board, task=None):
    """Who may set assignees / project manager (same rule as the B4 API)."""
    if board.board_type == Board.BOARD_TYPE_PERSONAL:
        return task is None or task.created_by_id == user.id

    return TeamMember.objects.filter(
        team_id=board.team_id,
        user=user,
        role=TEAM_ROLE_LEAD,
    ).exists()


def notify_new_task_assignees(task, old_assignee_ids, actor):
    """Notify users newly assigned to a task, without interrupting task saves."""
    new_assignees = task.assignees.exclude(id__in=old_assignee_ids)

    for assignee in new_assignees:
        if assignee.id == actor.id:
            continue

        notify(
            user=assignee,
            type="task_assigned",
            title="Task assigned to you",
            message=f'You have been assigned to the task "{task.title}".',
            link=f"/tasks/{task.id}",
        )


def save_task(*, board, user, data, instance=None):
    """Create or update a task from a V2 request body.

    Returns ``(task, None)`` or ``(None, error_response)``.
    """
    serializer = TaskWriteSerializer(
        instance=instance,
        data=data,
        partial=instance is not None,
        context={"board": board, "user": user},
    )

    if not serializer.is_valid():
        return None, Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    attrs = dict(serializer.validated_data)

    manager = _can_manage_people(user, board, instance)

    if not manager:
        if "project_manager" in attrs and (
            instance is None or attrs["project_manager"] != instance.project_manager
        ):
            return None, Response(
                {"detail": "Only a team lead can set the project manager."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if "assignees" in attrs:
            old_ids = (
                set(instance.assignees.values_list("id", flat=True))
                if instance
                else set()
            )

            new_assignees = attrs["assignees"]
            new_ids = {u.id for u in new_assignees}

            if (old_ids ^ new_ids) - {user.id}:
                return None, Response(
                    {
                        "detail": (
                            "Only a team lead can assign other people. "
                            "You can only add or remove yourself."
                        )
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            # A non-lead may add/remove themselves, but must not reassign the
            # primary assignee by reordering the list or removing its current
            # owner. Self-assignment is allowed when no other primary exists.
            current_primary_id = instance.assigned_to_id if instance is not None else None
            new_primary_id = new_assignees[0].id if new_assignees else None
            allowed_primary_ids = {current_primary_id}
            if current_primary_id == user.id:
                allowed_primary_ids.add(None)
            elif user.id not in old_ids and user.id in new_ids:
                allowed_primary_ids.add(user.id)
            # Older tasks may have multiple assignees but no legacy primary
            # (`assigned_to`) set. In that case there is no existing primary
            # to reassign; keep self-only membership checks above in force.
            if current_primary_id is not None and new_primary_id not in allowed_primary_ids:
                return None, Response(
                    {"detail": "Only a team lead can reassign the primary assignee."},
                    status=status.HTTP_403_FORBIDDEN,
                )

    assignees = attrs.pop("assignees", None)

    old_assignee_ids = (
        set(instance.assignees.values_list("id", flat=True))
        if instance is not None
        else set()
    )

    with transaction.atomic():
        if instance is None:
            task = Task(board=board, created_by=user)
            old_status = None
        else:
            task = instance
            old_status = instance.status

        for field, value in attrs.items():
            setattr(task, field, value)

        if assignees is not None:
            task.assigned_to = assignees[0] if assignees else None

        task.save()

        if assignees is not None:
            task.assignees.set(assignees)

        if old_status is not None or task.status == Task.STATUS_DONE:
            track_completion(task, old_status, user)

    if assignees is not None:
        notify_new_task_assignees(task, old_assignee_ids, user)

    return task, None


@api_view(["GET"])
def personal_board(request):
    user = get_user_from_request(request)

    if not user:
        return Response(
            {"detail": "Authentication required. Valid Bearer token required."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    board = get_personal_board(user)
    tasks = Task.objects.filter(board=board)

    grouped_tasks = {
        status_value: TaskSerializer(
            tasks.filter(status=status_value),
            many=True,
        ).data
        for status_value, _ in Task.STATUS_CHOICES
    }

    return Response({
        "id": board.id,
        "name": board.name,
        "board_type": board.board_type,
        "created_at": board.created_at,
        "tasks": grouped_tasks,
    })


@api_view(["POST"])
@throttle_classes([V2WriteThrottle])
def create_personal_task(request):
    user = get_user_from_request(request)

    if not user:
        return Response(
            {"detail": "Authentication required. Valid Bearer token required."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    board = get_personal_board(user)

    task, error = save_task(
        board=board,
        user=user,
        data=request.data,
    )

    if error:
        return error

    return Response(
        TaskSerializer(task).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(["PATCH", "DELETE"])
@throttle_classes([V2WriteThrottle])
def personal_task_detail(request, task_id):
    user = get_user_from_request(request)

    if not user:
        return Response(
            {"detail": "Authentication required. Valid Bearer token required."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    task = get_object_or_404(
        Task,
        id=task_id,
        board__board_type=Board.BOARD_TYPE_PERSONAL,
    )

    if task.created_by_id != user.id and task.assigned_to_id != user.id:
        return Response(
            {"detail": "You do not have permission to modify this task."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if request.method == "PATCH":
        old_status = task.status

        if "assigned_to" in request.data and not _can_manage_assignment(user, task):
            return _assignment_forbidden(task)

        serializer = TaskUpdateSerializer(
            task,
            data=request.data,
            partial=True,
        )

        if serializer.is_valid():
            task = serializer.save()
            track_completion(task, old_status, user)
            return Response(TaskSerializer(task).data)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    task.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


# B3: Team Kanban Board API

@api_view(["GET"])
def team_board(request, team_id):
    user = get_user_from_request(request)

    if not user:
        return Response(
            {"detail": "Authentication required. Valid Bearer token required."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    team = get_object_or_404(Team, id=team_id)

    membership = TeamMember.objects.filter(
        team=team,
        user=user,
    ).first()

    if not membership:
        return Response(
            {"detail": "You are not a member of this team."},
            status=status.HTTP_403_FORBIDDEN,
        )

    board, created = Board.objects.get_or_create(
        team=team,
        board_type=Board.BOARD_TYPE_TEAM,
        defaults={"name": f"{team.name} Board"},
    )

    tasks = Task.objects.filter(board=board)

    grouped_tasks = {
        status_value: TaskSerializer(
            tasks.filter(status=status_value),
            many=True,
        ).data
        for status_value, _ in Task.STATUS_CHOICES
    }

    return Response({
        "id": board.id,
        "name": board.name,
        "board_type": board.board_type,
        "created_at": board.created_at,
        "tasks": grouped_tasks,
    })


@api_view(["POST"])
@throttle_classes([V2WriteThrottle])
def create_team_task(request, team_id):
    user = get_user_from_request(request)

    if not user:
        return Response(
            {"detail": "Authentication required. Valid Bearer token required."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    team = get_object_or_404(Team, id=team_id)

    membership = TeamMember.objects.filter(
        team=team,
        user=user,
    ).first()

    if not membership:
        return Response(
            {"detail": "You are not a member of this team."},
            status=status.HTTP_403_FORBIDDEN,
        )

    board, created = Board.objects.get_or_create(
        team=team,
        board_type=Board.BOARD_TYPE_TEAM,
        defaults={"name": f"{team.name} Board"},
    )

    task, error = save_task(
        board=board,
        user=user,
        data=request.data,
    )

    if error:
        return error

    return Response(
        TaskSerializer(task).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(["PATCH", "DELETE"])
@throttle_classes([V2WriteThrottle])
def team_task_detail(request, team_id, task_id):
    user = get_user_from_request(request)

    if not user:
        return Response(
            {"detail": "Authentication required. Valid Bearer token required."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    team = get_object_or_404(Team, id=team_id)

    membership = TeamMember.objects.filter(
        team=team,
        user=user,
    ).first()

    if not membership:
        return Response(
            {"detail": "You are not a member of this team."},
            status=status.HTTP_403_FORBIDDEN,
        )

    board = get_object_or_404(
        Board,
        team=team,
        board_type=Board.BOARD_TYPE_TEAM,
    )

    task = get_object_or_404(
        Task,
        id=task_id,
        board=board,
    )

    if request.method == "PATCH":
        old_status = task.status

        if "assigned_to" in request.data and not _can_manage_assignment(user, task):
            return _assignment_forbidden(task)

        serializer = TaskUpdateSerializer(
            task,
            data=request.data,
            partial=True,
        )

        if serializer.is_valid():
            serializer.save()
            track_completion(task, old_status, user)
            return Response(TaskSerializer(task).data)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    if membership.role != "lead":
        return Response(
            {"detail": "Only team leads can delete tasks."},
            status=status.HTTP_403_FORBIDDEN,
        )

    task.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


TEAM_ROLE_LEAD = "lead"


def _unauthorized():
    return Response(
        {"detail": "Authentication required. Valid Bearer token required."},
        status=status.HTTP_401_UNAUTHORIZED,
    )


def accessible_tasks_for(user):
    """
    Tasks the user is allowed to see:
    - personal boards: the user owns the board, created the task,
      or is assigned to it;
    - team boards: the user is currently a member of the board's team.
    """
    member_team_ids = TeamMember.objects.filter(user=user).values("team_id")

    multi_assigned = Task.assignees.through.objects.filter(
        user=user,
    ).values("task_id")

    personal = Q(board__board_type=Board.BOARD_TYPE_PERSONAL) & (
        Q(board__owner=user)
        | Q(created_by=user)
        | Q(assigned_to=user)
        | Q(id__in=multi_assigned)
    )

    team = Q(
        board__board_type=Board.BOARD_TYPE_TEAM,
        board__team_id__in=member_team_ids,
    )

    return Task.objects.filter(personal | team).select_related(
        "board",
        "board__team",
        "assigned_to",
        "created_by",
        "project",
        "project_manager",
    )


def _assignment_forbidden(task):
    if task.board.board_type == Board.BOARD_TYPE_PERSONAL:
        detail = "Only the task creator can change its assignment."
    else:
        detail = "Only a team lead can change task assignments."

    return Response(
        {"detail": detail},
        status=status.HTTP_403_FORBIDDEN,
    )


def _can_manage_assignment(user, task):
    board = task.board

    if board.board_type == Board.BOARD_TYPE_PERSONAL:
        return task.created_by_id == user.id

    return TeamMember.objects.filter(
        team_id=board.team_id,
        user=user,
        role=TEAM_ROLE_LEAD,
    ).exists()


@api_view(["POST", "DELETE"])
@throttle_classes([V2WriteThrottle])
def task_assign(request, task_id):
    user = get_user_from_request(request)

    if not user:
        return _unauthorized()

    # 404 both when the task does not exist and when it is on a board
    # the user cannot access, so task IDs are not leaked.
    task = get_object_or_404(
        accessible_tasks_for(user),
        id=task_id,
    )

    if not _can_manage_assignment(user, task):
        return _assignment_forbidden(task)

    if request.method == "DELETE":
        if task.assigned_to_id:
            task.assignees.remove(task.assigned_to_id)

        task.assigned_to = None
        task.save(update_fields=["assigned_to", "updated_at"])

        return Response(AssignmentTaskSerializer(task).data)

    input_serializer = AssignTaskInputSerializer(data=request.data)

    if not input_serializer.is_valid():
        return Response(
            input_serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    assignee = User.objects.filter(
        id=input_serializer.validated_data["user_id"]
    ).first()

    if assignee is None:
        return Response(
            {"user_id": ["User not found."]},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if (
        task.board.board_type == Board.BOARD_TYPE_TEAM
        and not TeamMember.objects.filter(
            team_id=task.board.team_id,
            user=assignee,
        ).exists()
    ):
        return Response(
            {"user_id": ["Assigned user must be a member of this team."]},
            status=status.HTTP_400_BAD_REQUEST,
        )

    old_assignee_ids = set(
        task.assignees.values_list("id", flat=True)
    )

    task.assigned_to = assignee
    task.save(update_fields=["assigned_to", "updated_at"])
    task.assignees.add(assignee)

    notify_new_task_assignees(
        task,
        old_assignee_ids,
        user,
    )

    return Response(AssignmentTaskSerializer(task).data)


@api_view(["GET"])
def tasks_assigned_to_me(request):
    user = get_user_from_request(request)

    if not user:
        return _unauthorized()

    multi_assigned = Task.assignees.through.objects.filter(
        user=user,
    ).values("task_id")

    tasks = accessible_tasks_for(user).filter(
        Q(assigned_to=user) | Q(id__in=multi_assigned)
    ).order_by(
        F("due_date").asc(nulls_last=True),
        "id",
    )

    tasks = tasks.select_related(
        "project",
        "project_manager",
    ).prefetch_related("assignees")

    return Response(
        AssignmentTaskSerializer(tasks, many=True).data
    )


@api_view(["GET"])
def tasks_created_by_me(request):
    user = get_user_from_request(request)

    if not user:
        return _unauthorized()

    tasks = accessible_tasks_for(user).filter(
        created_by=user,
    ).order_by(
        "-created_at",
        "-id",
    )

    tasks = tasks.select_related(
        "project",
        "project_manager",
    ).prefetch_related("assignees")

    return Response(
        AssignmentTaskSerializer(tasks, many=True).data
    )


def can_edit_task(user, task):
    """Same rules as the kanban PATCH endpoints: personal board -> creator,
    assignee or board owner; team board -> any current team member."""
    if task.board.board_type == Board.BOARD_TYPE_PERSONAL:
        return (
            task.created_by_id == user.id
            or task.assigned_to_id == user.id
            or task.board.owner_id == user.id
            or task.assignees.filter(id=user.id).exists()
        )

    return TeamMember.objects.filter(
        team_id=task.board.team_id,
        user=user,
    ).exists()


@api_view(["GET", "PATCH"])
@throttle_classes([V2WriteThrottle])
def task_by_id(request, task_id):
    """
    GET   /api/tasks/{task_id}/  - a single task (any board type).
    PATCH /api/tasks/{task_id}/  - update it, including the V2 fields
          project_id, project_manager_id, assignee_ids and sections (BE-03).
    Returns 404 for tasks the requesting user cannot access.
    """
    user = get_user_from_request(request)

    if not user:
        return _unauthorized()

    task = get_object_or_404(
        accessible_tasks_for(user),
        id=task_id,
    )

    if request.method == "GET":
        return Response(TaskDetailSerializer(task).data)

    if not can_edit_task(user, task):
        return Response(
            {"detail": "You do not have permission to modify this task."},
            status=status.HTTP_403_FORBIDDEN,
        )

    task, error = save_task(
        board=task.board,
        user=user,
        data=request.data,
        instance=task,
    )

    if error:
        return error

    return Response(TaskDetailSerializer(task).data)
