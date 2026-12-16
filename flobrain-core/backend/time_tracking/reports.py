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

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate

from tasks.serializers import user_display_name
from teams.models import TeamMember
from users.models import User

from .models import TimeEntry
from .periods import get_week_start_day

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


# MONTHLY REPORT HELPERS


def _monthly_daily_totals(entries, window):
    rows = entries.annotate(
        day=TruncDate("start_time", tzinfo=window.tz)
    ).values(
        "day"
    ).annotate(
        seconds=Sum("duration"),
    ).order_by("day")

    totals = {
        row["day"]: row["seconds"] or 0
        for row in rows
    }

    return [
        {
            "date": day.isoformat(),
            **_seconds_and_hours(totals.get(day, 0)),
        }
        for day in window.days()
    ]


def _monthly_weekly_totals(entries, window):
    """
    Aggregate monthly entries into calendar weeks using database
    conditional aggregation.

    MonthWindow.weeks() clips the first and last weeks to the month,
    preventing entries from adjacent months from being included.
    """
    weeks = window.weeks()

    if not weeks:
        return []

    aggregations = {}

    for index, week in enumerate(weeks):
        week_filter = Q(
            start_time__gte=week.start,
            start_time__lt=week.end,
        )

        aggregations[f"seconds_{index}"] = Sum(
            "duration",
            filter=week_filter,
        )
        aggregations[f"entry_count_{index}"] = Count(
            "id",
            filter=week_filter,
        )

    totals = entries.aggregate(**aggregations)

    result = []

    for index, week in enumerate(weeks):
        seconds = totals.get(f"seconds_{index}") or 0

        result.append({
            "start_date": week.start_date.isoformat(),
            "end_date": week.end_date.isoformat(),
            **_seconds_and_hours(seconds),
            "entry_count": totals.get(f"entry_count_{index}") or 0,
        })

    return result


def _top_ten_with_other(
    rows,
    id_key,
    name_key,
    label_key="name",
    extra_fields=None,
):
    """
    Return the top ten grouped rows and combine the remainder into Other.

    The input rows must already be grouped and ordered by seconds descending.
    """
    extra_fields = extra_fields or {}
    result = []

    for row in rows[:10]:
        item = {
            id_key: row[id_key],
            label_key: row[name_key] or UNASSIGNED_NAME,
            **_seconds_and_hours(row["seconds"] or 0),
            "entry_count": row["entry_count"],
        }

        for output_key, source_key in extra_fields.items():
            item[output_key] = row[source_key]

        result.append(item)

    if len(rows) > 10:
        other_seconds = sum(
            row["seconds"] or 0 for row in rows[10:]
        )
        other_count = sum(
            row["entry_count"] for row in rows[10:]
        )

        other = {
            id_key: None,
            label_key: "Other",
            **_seconds_and_hours(other_seconds),
            "entry_count": other_count,
        }

        for output_key in extra_fields:
            other[output_key] = None

        result.append(other)

    return result


# PERSONAL MONTHLY REPORT


def personal_month_report(user, window):
    entries = _completed_entries(
        window.start,
        window.end,
    ).filter(user=user)

    total = entries.aggregate(
        total=Sum("duration"),
        entry_count=Count("id"),
    )

    total_seconds = total["total"] or 0

    daily = _monthly_daily_totals(entries, window)
    weekly = _monthly_weekly_totals(entries, window)

    project_rows = list(
        entries.values(
            "project_id",
            "project__name",
        ).annotate(
            seconds=Sum("duration"),
            entry_count=Count("id"),
        ).order_by("-seconds", "project_id")
    )

    task_rows = list(
        entries.filter(
            task__isnull=False
        ).values(
            "task_id",
            "task__title",
            "task__board_id",
            "task__board__name",
        ).annotate(
            seconds=Sum("duration"),
            entry_count=Count("id"),
        ).order_by("-seconds", "task_id")
    )

    return {
        "month": window.as_dict(),
        "total_seconds": total_seconds,
        "total_hours": hours(total_seconds),
        "entry_count": total["entry_count"],
        "daily": daily,
        "weekly": weekly,
        "by_project": _top_ten_with_other(
            project_rows,
            "project_id",
            "project__name",
        ),
        "by_task": _top_ten_with_other(
            task_rows,
            "task_id",
            "task__title",
            label_key="title",
            extra_fields={
                "board_id": "task__board_id",
                "board_name": "task__board__name",
            },
        ),
    }


# TEAM MONTHLY REPORT


def team_month_report(team, window):
    entries = _completed_entries(
        window.start,
        window.end,
    ).filter(
        task__board__team_id=team.id
    )

    member_rows = list(
        entries.values("user_id").annotate(
            seconds=Sum("duration"),
            entry_count=Count("id"),
        ).order_by("-seconds", "user_id")
    )

    member_ids = set(
        TeamMember.objects.filter(
            team=team
        ).values_list("user_id", flat=True)
    )

    member_totals = {
        row["user_id"]: row
        for row in member_rows
    }

    users = User.objects.in_bulk(
        member_ids | set(member_totals)
    )

    by_member = []

    for user_id, user in users.items():
        row = member_totals.get(user_id, {})
        seconds = row.get("seconds") or 0

        by_member.append({
            "user_id": str(user_id),
            "name": user_display_name(user),
            "seconds": seconds,
            "hours": hours(seconds),
            "entry_count": row.get("entry_count", 0),
        })

    by_member.sort(
        key=lambda member: (
            -member["seconds"],
            member["name"].lower(),
            member["user_id"],
        )
    )

    totals = entries.aggregate(
        total_seconds=Sum("duration"),
        entry_count=Count("id"),
    )

    total_seconds = totals["total_seconds"] or 0
    entry_count = totals["entry_count"]

    project_rows = list(
        entries.values(
            "project_id",
            "project__name",
        ).annotate(
            seconds=Sum("duration"),
            entry_count=Count("id"),
        ).order_by("-seconds", "project_id")
    )

    daily = _monthly_daily_totals(entries, window)
    weekly = _monthly_weekly_totals(entries, window)

    return {
        "team": {
            "id": team.id,
            "name": team.name,
        },
        "month": window.as_dict(),
        "total_seconds": total_seconds,
        "total_hours": hours(total_seconds),
        "entry_count": entry_count,
        "by_member": by_member,
        "by_project": _top_ten_with_other(
            project_rows,
            "project_id",
            "project__name",
        ),
        "daily": daily,
        "weekly": weekly,
    }