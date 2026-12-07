
"""
Report builders.

Only completed entries count towards reports.
Entries are attributed to the week and day in which they started,
using REPORT_TIMEZONE.

Personal totals include Task, To-Do, Calendar Event, and
independent time entries.

Task and board breakdowns include only FloBrain Task entries.
Team reports include only entries linked to the team's Tasks.
"""

from django.db.models import Q, Sum
from django.db.models.functions import TruncDate

from tasks.serializers import user_display_name
from teams.models import TeamMember
from users.models import User

from .models import TimeEntry

UNASSIGNED_NAME = "Unassigned"


def hours(seconds):
    return round(seconds / 3600, 2)


def _completed_entries(start, end):
    return TimeEntry.objects.filter(
        status=TimeEntry.Status.COMPLETED,
        start_time__gte=start,
        start_time__lt=end,
    )


def _seconds_and_hours(seconds):
    return {"seconds": seconds, "hours": hours(seconds)}


def personal_report(user, window):
    entries = _completed_entries(
        window.start,
        window.end,
    ).filter(user=user)

    seconds = Sum("duration")
    total = entries.aggregate(total=seconds)["total"] or 0

    task_entries = entries.filter(task__isnull=False)

    by_task = [
        {
            "task_id": row["task_id"],
            "title": row["task__title"],
            "board_id": row["task__board_id"],
            "board_name": row["task__board__name"],
            **_seconds_and_hours(row["seconds"]),
        }
        for row in task_entries.values(
            "task_id",
            "task__title",
            "task__board_id",
            "task__board__name",
        )
        .annotate(seconds=seconds)
        .order_by("-seconds", "task_id")
    ]

    by_board = [
        {
            "board_id": row["task__board_id"],
            "board_name": row["task__board__name"],
            **_seconds_and_hours(row["seconds"]),
        }
        for row in task_entries.values(
            "task__board_id",
            "task__board__name",
        )
        .annotate(seconds=seconds)
        .order_by("-seconds", "task__board_id")
    ]

    per_day = {
        row["day"]: row["seconds"]
        for row in entries.annotate(
            day=TruncDate("start_time", tzinfo=window.tz)
        )
        .values("day")
        .annotate(seconds=seconds)
        .order_by("day")
    }

    daily = [
        {
            "date": day.isoformat(),
            **_seconds_and_hours(per_day.get(day, 0)),
        }
        for day in window.days()
    ]

    return {
        "week": window.as_dict(),
        "total_seconds": total,
        "total_hours": hours(total),
        "by_task": by_task,
        "by_board": by_board,
        "daily": daily,
    }


def _change(current, previous):
    change = current - previous
    return {
        "change_seconds": change,
        "change_hours": hours(change),
    }


def team_report(team, window):
    previous_window = window.previous()

    entries = _completed_entries(
        previous_window.start,
        window.end,
    ).filter(
        task__board__team_id=team.id
    )

    current_sum = Sum(
        "duration",
        filter=Q(
            start_time__gte=window.start,
            start_time__lt=window.end,
        ),
    )

    previous_sum = Sum(
        "duration",
        filter=Q(
            start_time__gte=previous_window.start,
            start_time__lt=previous_window.end,
        ),
    )

    member_seconds = {
        row["user_id"]: (
            row["current"] or 0,
            row["previous"] or 0,
        )
        for row in entries.values("user_id").annotate(
            current=current_sum,
            previous=previous_sum,
        )
    }

    project_rows = list(
        entries.values(
            "project_id",
            "project__name",
        ).annotate(
            current=current_sum,
            previous=previous_sum,
        )
    )

    member_ids = set(
        TeamMember.objects.filter(
            team=team
        ).values_list("user_id", flat=True)
    )

    users = User.objects.in_bulk(
        member_ids | set(member_seconds)
    )

    by_member = []

    for user_id, user in users.items():
        current, previous = member_seconds.get(
            user_id,
            (0, 0),
        )

        by_member.append(
            {
                "user_id": str(user_id),
                "name": user_display_name(user),
                "seconds": current,
                "hours": hours(current),
                "previous_seconds": previous,
                "previous_hours": hours(previous),
                **_change(current, previous),
            }
        )

    by_member.sort(
        key=lambda member: (
            -member["seconds"],
            member["name"].lower(),
            member["user_id"],
        )
    )

    by_project = []

    for row in project_rows:
        current = row["current"] or 0
        previous = row["previous"] or 0

        by_project.append(
            {
                "project_id": row["project_id"],
                "name": row["project__name"] or UNASSIGNED_NAME,
                "seconds": current,
                "hours": hours(current),
                "previous_seconds": previous,
                "previous_hours": hours(previous),
                **_change(current, previous),
            }
        )

    by_project.sort(
        key=lambda project: (
            project["project_id"] is None,
            -project["seconds"],
            project["name"].lower(),
        )
    )

    current_total = sum(
        member["seconds"] for member in by_member
    )
    previous_total = sum(
        member["previous_seconds"] for member in by_member
    )

    change = current_total - previous_total

    return {
        "team": {
            "id": team.id,
            "name": team.name,
        },
        "week": window.as_dict(),
        "previous_week": previous_window.as_dict(),
        "total_seconds": current_total,
        "total_hours": hours(current_total),
        "by_member": by_member,
        "by_project": by_project,
        "week_over_week": {
            "current_seconds": current_total,
            "current_hours": hours(current_total),
            "previous_seconds": previous_total,
            "previous_hours": hours(previous_total),
            "change_seconds": change,
            "change_hours": hours(change),
            "change_percent": (
                round(change / previous_total * 100, 2)
                if previous_total
                else None
            ),
        },
    }