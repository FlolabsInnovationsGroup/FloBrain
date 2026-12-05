
import uuid

from django.db.models import Q
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from tasks.models import Task, TaskComment
from projects.models import Project
from .models import Team, TeamMember
from .serializers import (
    TeamListSerializer,
    TeamDetailSerializer,
    TeamCreateSerializer,
    TeamAddMemberSerializer,
)
from users.views import get_user_from_request


def _get_user_display_name(user):
    """
    Return the most useful available display name for a user.
    Falls back to email if no name is available.
    """
    full_name = getattr(user, "full_name", None)

    if isinstance(full_name, str) and full_name.strip():
        return full_name.strip()

    first_name = getattr(user, "first_name", "")
    last_name = getattr(user, "last_name", "")

    combined_name = f"{first_name} {last_name}".strip()

    if combined_name:
        return combined_name

    username = getattr(user, "username", None)

    if isinstance(username, str) and username.strip():
        return username.strip()

    return getattr(user, "email", str(user))


class TeamListCreateView(APIView):

    def get(self, request):
        user = get_user_from_request(request)

        if not user:
            return Response(
                {"error": "Authentication required"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        teams = Team.objects.filter(
            Q(members__user=user) | Q(created_by=user)
        ).select_related("created_by").distinct()

        serializer = TeamListSerializer(teams, many=True)

        return Response(serializer.data)

    def post(self, request):
        user = get_user_from_request(request)

        if not user:
            return Response(
                {"error": "Authentication required"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        serializer = TeamCreateSerializer(
            data=request.data,
            context={"request": request, "user": user},
        )

        if serializer.is_valid():
            team = serializer.save()

            return Response(
                TeamDetailSerializer(team).data,
                status=status.HTTP_201_CREATED,
            )

        return Response(
            {
                "error": "Validation failed",
                "details": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


class TeamDetailView(APIView):

    def get(self, request, team_id):
        user = get_user_from_request(request)

        if not user:
            return Response(
                {"error": "Authentication required"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        team = Team.objects.filter(
            id=team_id,
            members__user=user,
        ).select_related("created_by").distinct().first()

        if not team:
            return Response(
                {"error": "Team not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = TeamDetailSerializer(team)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


class TeamMemberView(APIView):

    def post(self, request, team_id):
        user = get_user_from_request(request)

        if not user:
            return Response(
                {"error": "Authentication required"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        team = Team.objects.filter(id=team_id).first()

        if not team:
            return Response(
                {"error": "Team not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not TeamMember.objects.filter(
            team=team,
            user=user,
            role="lead",
        ).exists():
            return Response(
                {"error": "Only team leads can add members"},
                status=status.HTTP_403_FORBIDDEN,
            )

        requested_user_id = (
            request.data.get("user_id")
            if hasattr(request.data, "get")
            else None
        )

        if requested_user_id:
            try:
                parsed_user_id = uuid.UUID(str(requested_user_id))
            except (ValueError, TypeError, AttributeError):
                parsed_user_id = None

            if (
                parsed_user_id is not None
                and TeamMember.objects.filter(
                    team=team,
                    user_id=parsed_user_id,
                ).exists()
            ):
                return Response(
                    {"error": "User is already a member of this team"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        serializer = TeamAddMemberSerializer(
            data=request.data,
            context={"team": team},
        )

        if serializer.is_valid():
            serializer.save()

            team = Team.objects.get(id=team.id)

            return Response(
                TeamDetailSerializer(team).data,
                status=status.HTTP_200_OK,
            )

        non_field_errors = serializer.errors.get(
            "non_field_errors",
            [],
        )

        if any(
            "already a member of this team" in str(error)
            for error in non_field_errors
        ):
            return Response(
                {"error": "User is already a member of this team"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "error": "Validation failed",
                "details": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    def delete(self, request, team_id, user_id):
        user = get_user_from_request(request)

        if not user:
            return Response(
                {"error": "Authentication required"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        team = Team.objects.filter(id=team_id).first()

        if not team:
            return Response(
                {"error": "Team not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not TeamMember.objects.filter(
            team=team,
            user=user,
            role="lead",
        ).exists():
            return Response(
                {"error": "Only team leads can remove members"},
                status=status.HTTP_403_FORBIDDEN,
            )

        if str(user_id) == str(user.id):
            return Response(
                {"error": "Team lead cannot remove themselves"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        member = TeamMember.objects.filter(
            team=team,
            user_id=user_id,
        ).first()

        if not member:
            return Response(
                {"error": "Member not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        member.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


class TeamLeadDashboardView(APIView):

    def get(self, request, team_id):
        user = get_user_from_request(request)

        if not user:
            return Response(
                {"error": "Authentication required"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        # Check whether the team exists first.
        # This ensures an unknown team returns 404.
        team = Team.objects.filter(
            id=team_id
        ).select_related("created_by").first()

        if not team:
            return Response(
                {"error": "Team not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Only this team's lead or a workspace admin can access
        # the dashboard.
        is_team_lead = TeamMember.objects.filter(
            team=team,
            user=user,
            role="lead",
        ).exists()

        is_workspace_admin = user.roles.filter(
            name="admin"
        ).exists()

        if not is_team_lead and not is_workspace_admin:
            return Response(
                {
                    "error": (
                        "You do not have permission "
                        "to access this dashboard"
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # Find the team's lead for the dashboard response.
        lead_membership = TeamMember.objects.filter(
            team=team,
            role="lead",
        ).select_related("user").first()

        lead_name = (
            _get_user_display_name(lead_membership.user)
            if lead_membership
            else (
                _get_user_display_name(team.created_by)
                if team.created_by
                else None
            )
        )

        # --------------------------------------------------
        # TEAM MEMBERS
        # --------------------------------------------------

        team_members = TeamMember.objects.filter(
            team=team
        ).select_related("user")

        # --------------------------------------------------
        # TEAM TASKS
        # --------------------------------------------------

        team_tasks = Task.objects.filter(
            board__team=team
        ).select_related(
            "assigned_to",
            "created_by",
            "project",
        )

        total_tasks = team_tasks.count()

        completed_tasks = team_tasks.filter(
            status=Task.STATUS_DONE
        ).count()

        # The dashboard groups blocked tasks with in-progress
        # tasks because its response schema has no separate
        # blocked category.
        in_progress_tasks = team_tasks.filter(
            status__in=[
                "in_progress",
                "in_review",
                "blocked",
            ]
        ).count()

        not_started_tasks = team_tasks.filter(
            status__in=[
                "backlog",
                "todo",
            ]
        ).count()

        progress_pct = (
            round((completed_tasks / total_tasks) * 100)
            if total_tasks
            else 0
        )

        # --------------------------------------------------
        # MEMBER TASK SUMMARIES
        # --------------------------------------------------

        members = []

        for membership in team_members:
            member = membership.user

            member_tasks = team_tasks.filter(
                assigned_to=member
            )

            members.append({
                "user_id": str(member.id),
                "user_name": _get_user_display_name(member),
                "role": membership.role,
                "task_count": member_tasks.count(),
                "completed_tasks": member_tasks.filter(
                    status=Task.STATUS_DONE
                ).count(),
            })

        # --------------------------------------------------
        # PROJECT SUMMARIES
        # --------------------------------------------------

        team_projects = Project.objects.filter(
            team=team
        ).prefetch_related("tasks")

        project_summary = []

        for project in team_projects:
            project_tasks = list(project.tasks.all())

            project_summary.append({
                "id": project.id,
                "name": project.name,
                "status": project.status,
                "task_count": len(project_tasks),
            })

        # --------------------------------------------------
        # RECENT ACTIVITY
        # --------------------------------------------------

        recent_activity = []

        # Recently created tasks.
        created_tasks = team_tasks.order_by(
            "-created_at"
        )[:10]

        for task in created_tasks:
            recent_activity.append({
                "type": "task_created",
                "description": f"Task created: {task.title}",
                "timestamp": task.created_at.isoformat(),
            })

        # Recently added task comments.
        comments = TaskComment.objects.filter(
            task__board__team=team
        ).select_related(
            "task",
            "author",
        ).order_by("-created_at")[:10]

        for comment in comments:
            recent_activity.append({
                "type": "task_comment",
                "description": (
                    f"Comment added to task: {comment.task.title}"
                ),
                "timestamp": comment.created_at.isoformat(),
            })

        # Recently created projects.
        created_projects = team_projects.order_by(
            "-created_at"
        )[:10]

        for project in created_projects:
            recent_activity.append({
                "type": "project_created",
                "description": f"Project created: {project.name}",
                "timestamp": project.created_at.isoformat(),
            })

        # Sort all activity by timestamp, newest first.
        recent_activity.sort(
            key=lambda activity: activity["timestamp"],
            reverse=True,
        )

        recent_activity = recent_activity[:10]

        # --------------------------------------------------
        # FINAL DASHBOARD RESPONSE
        # --------------------------------------------------

        return Response(
            {
                "team": {
                    "id": team.id,
                    "name": team.name,
                    "lead": lead_name,
                },
                "members": members,
                "task_summary": {
                    "total": total_tasks,
                    "completed": completed_tasks,
                    "in_progress": in_progress_tasks,
                    "not_started": not_started_tasks,
                    "progress_pct": progress_pct,
                },
                "project_summary": project_summary,
                "recent_activity": recent_activity,
            },
            status=status.HTTP_200_OK,
        )