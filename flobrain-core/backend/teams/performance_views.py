
from django.db.models import Count, Q
from django.utils import timezone

from rest_framework.response import Response
from rest_framework.views import APIView

from activity.models import ActivityLog
from tasks.models import Board, Task
from teams.models import Team
from time_tracking.models import TimeEntry
from users.views import get_user_from_request

from flobrain.api_errors import not_found, unauthorized


class TeamPerformanceReportView(APIView):
    """
    Return task, activity, and member performance statistics for a team.
    Only team members can access the report.
    """

    def get(self, request, team_id):
        user = get_user_from_request(request)

        if not user:
            return unauthorized()

        team = Team.objects.filter(
            id=team_id,
            members__user=user,
        ).distinct().first()

        if not team:
            return not_found("Team not found")

        team_tasks = Task.objects.filter(
            board__board_type=Board.BOARD_TYPE_TEAM,
            board__team=team,
        )

        task_stats = team_tasks.aggregate(
            total_tasks=Count("id"),
            completed_tasks=Count(
                "id",
                filter=Q(status=Task.STATUS_DONE),
            ),
            in_progress_tasks=Count(
                "id",
                filter=Q(status=Task.STATUS_IN_PROGRESS),
            ),
            blocked_tasks=Count(
                "id",
                filter=Q(status=Task.STATUS_BLOCKED),
            ),
        )

        total_tasks = task_stats["total_tasks"]
        completed_tasks = task_stats["completed_tasks"]

        completion_percentage = (
            round((completed_tasks / total_tasks) * 100, 2)
            if total_tasks
            else 0
        )

        activity_stats = ActivityLog.objects.filter(
            team=team
        ).aggregate(
            total=Count("id"),
            task_completed=Count(
                "id",
                filter=Q(activity_type="task_completed"),
            ),
            task_assigned=Count(
                "id",
                filter=Q(activity_type="task_assigned"),
            ),
            comment_added=Count(
                "id",
                filter=Q(activity_type="comment_added"),
            ),
            progress_update=Count(
                "id",
                filter=Q(activity_type="progress_update"),
            ),
        )

        now = timezone.now()
        member_reports = []

        team_members = team.members.select_related("user").all()

        for membership in team_members:
            member = membership.user

            member_tasks = team_tasks.filter(
                Q(assigned_to=member) | Q(assignees=member)
            ).distinct()

            assigned_tasks = member_tasks.count()

            completed_member_tasks = member_tasks.filter(
                status=Task.STATUS_DONE
            ).count()

            member_completion_percentage = (
                round(
                    (completed_member_tasks / assigned_tasks) * 100,
                    2,
                )
                if assigned_tasks
                else 0
            )

            completed_by_member = team_tasks.filter(
                completed_by=member,
                status=Task.STATUS_DONE,
            ).count()

            time_entries = TimeEntry.objects.filter(
                user=member,
                task__in=team_tasks,
            )

            logged_seconds = 0

            for entry in time_entries:
                if entry.status == TimeEntry.Status.COMPLETED:
                    logged_seconds += entry.duration or 0
                else:
                    logged_seconds += entry.worked_seconds(now)

            logged_hours = round(logged_seconds / 3600, 2)

            member_activity = ActivityLog.objects.filter(
                team=team,
                actor=member,
            ).aggregate(
                total=Count("id"),
                task_completed=Count(
                    "id",
                    filter=Q(activity_type="task_completed"),
                ),
                task_assigned=Count(
                    "id",
                    filter=Q(activity_type="task_assigned"),
                ),
                comment_added=Count(
                    "id",
                    filter=Q(activity_type="comment_added"),
                ),
                progress_update=Count(
                    "id",
                    filter=Q(activity_type="progress_update"),
                ),
            )

            member_reports.append({
                "user_id": str(member.id),
                "name": str(member),
                "role": membership.role,
                "assigned_tasks": assigned_tasks,
                "completed_tasks": completed_member_tasks,
                "completed_by_member": completed_by_member,
                "completion_percentage": member_completion_percentage,
                "logged_hours": logged_hours,
                "activity": member_activity,
            })

        return Response({
            "room": {
                "id": team.id,
                "name": team.name,
            },
            "overview": {
                "total_tasks": total_tasks,
                "completed_tasks": completed_tasks,
                "in_progress_tasks": task_stats["in_progress_tasks"],
                "blocked_tasks": task_stats["blocked_tasks"],
                "completion_percentage": completion_percentage,
            },
            "activity": activity_stats,
            "members": member_reports,
        })
