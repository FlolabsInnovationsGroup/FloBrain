"""
Time goals API: the signed-in user's own goals.

- GET, POST     /api/time/goals/
- PATCH, DELETE /api/time/goals/{id}/
"""

from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from projects.views import _accessible_projects
from tasks.views import accessible_tasks_for
from users.views import get_user_from_request

from .goal_serializers import TimeGoalSerializer
from .goals import goals_with_progress
from .models import TimeGoal
from .views import _unauthorized


def _require_access(user, data):
    """Raises 404 for a project or task the user cannot see."""
    if data.get("project_id") is not None:
        get_object_or_404(_accessible_projects(user), pk=data["project_id"])
    if data.get("task_id") is not None:
        get_object_or_404(accessible_tasks_for(user), pk=data["task_id"])


def _goal_response(user, goal, status_code=status.HTTP_200_OK):
    goal = goals_with_progress(user).get(pk=goal.pk)
    return Response(TimeGoalSerializer(goal).data, status=status_code)


@api_view(["GET", "POST"])
def goal_list_create(request):
    user = get_user_from_request(request)
    if not user:
        return _unauthorized()

    if request.method == "GET":
        goals = goals_with_progress(user)
        return Response(TimeGoalSerializer(goals, many=True).data)

    serializer = TimeGoalSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    _require_access(user, serializer.validated_data)
    goal = serializer.save(user=user)
    return _goal_response(user, goal, status.HTTP_201_CREATED)


@api_view(["PATCH", "DELETE"])
def goal_detail(request, pk):
    user = get_user_from_request(request)
    if not user:
        return _unauthorized()

    goal = get_object_or_404(TimeGoal, pk=pk, user=user)

    if request.method == "DELETE":
        goal.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    serializer = TimeGoalSerializer(goal, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    _require_access(user, serializer.validated_data)
    serializer.save()
    return _goal_response(user, goal)
