"""
Report builders.

Join-inflation rule: every aggregation here reads from time_entries only and
follows forward foreign keys (entry -> task -> board, entry -> project), which
are many-to-one and cannot multiply rows. Nothing joins to TeamMember or any
other one-to-many table inside an aggregate. Each breakdown is its own query,
and the totals are derived from, then cross-checked by tests against, the
breakdowns.

Which entries count: only stopped ones (a running timer has no duration yet),
attributed to the week and day in which they started, in REPORT_TIMEZONE.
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


def _stopped_entries(start, end):
    return TimeEntry.objects.filter(
        stopped_at__isnull=False,
        started_at__gte=start,
        started_at__lt=end,
    )


def _seconds_and_hours(seconds):
    return {"seconds": seconds, "hours": hours(seconds)}


def personal_report(user, window):
    entries = _stopped_entries(window.start, window.end).filter(user=user)
    seconds = Sum("duration_seconds")

    total = entries.aggregate(total=seconds)["total"] or 0

    by_task = [
        {
            "task_id": row["task_id"],
            "title": row["task__title"],
            "board_id": row["task__board_id"],
            "board_name": row["task__board__name"],
            **_seconds_and_hours(row["seconds"]),
        }
        for row in entries.values(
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
        for row in entries.values("task__board_id", "task__board__name")
        .annotate(seconds=seconds)
        .order_by("-seconds", "task__board_id")
    ]

    per_day = {
        row["day"]: row["seconds"]
        for row in entries.annotate(day=TruncDate("started_at", tzinfo=window.tz))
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

    # One scan covers both weeks; conditional sums split them. A single table
    # with forward joins only, so the sums cannot be inflated.
    entries = _stopped_entries(previous_window.start, window.end).filter(
        task__board__team_id=team.id
    )
    current_sum = Sum(
        "duration_seconds",
        filter=Q(started_at__gte=window.start, started_at__lt=window.end),
    )
    previous_sum = Sum(
        "duration_seconds",
        filter=Q(
            started_at__gte=previous_window.start,
            started_at__lt=previous_window.end,
        ),
    )

    member_seconds = {
        row["user_id"]: (row["current"] or 0, row["previous"] or 0)
        for row in entries.values("user_id").annotate(
            current=current_sum, previous=previous_sum
        )
    }
    project_rows = list(
        entries.values("project_id", "project__name").annotate(
            current=current_sum, previous=previous_sum
        )
    )

    # Current members always appear, even with no time. Former members who
    # logged time on the team's boards appear too, so the rows add up to the
    # total.
    member_ids = set(
        TeamMember.objects.filter(team=team).values_list("user_id", flat=True)
    )
    users = User.objects.in_bulk(member_ids | set(member_seconds))

    by_member = []
    for user_id, user in users.items():
        current, previous = member_seconds.get(user_id, (0, 0))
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
    by_member.sort(key=lambda m: (-m["seconds"], m["name"].lower(), m["user_id"]))

    by_project = []
    for row in project_rows:
        current, previous = row["current"] or 0, row["previous"] or 0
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
        key=lambda p: (p["project_id"] is None, -p["seconds"], p["name"].lower())
    )

    current_total = sum(m["seconds"] for m in by_member)
    previous_total = sum(m["previous_seconds"] for m in by_member)
    change = current_total - previous_total

    return {
        "team": {"id": team.id, "name": team.name},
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
