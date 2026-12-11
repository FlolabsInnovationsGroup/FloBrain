from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate

from teams.models import TeamMember
from tasks.serializers import user_display_name
from users.models import User

from .reports import UNASSIGNED_NAME, _completed_entries, _seconds_and_hours, hours

TOP_N = 10
SECONDS = Sum("duration")


def _top_with_other(rows_qs, total, build_row, other_row):
    """Top N groups from the DB, plus one 'Other' row from total - top N."""
    top = list(rows_qs[:TOP_N])
    rest = total - sum(r["seconds"] for r in top)
    rows = [build_row(r) for r in top]
    if rest > 0:
        rows.append(other_row(rest))
    return rows


def _core(entries, window):
    weeks = window.weeks()
    week_aggs = {
        f"w{i}": Sum("duration", filter=Q(
            start_time__gte=w["start"], start_time__lt=w["end"]))
        for i, w in enumerate(weeks)
    }
    agg = entries.aggregate(
        total=SECONDS, entry_count=Count("id"), **week_aggs)
    per_day = {
        r["day"]: r["seconds"]
        for r in entries.annotate(day=TruncDate("start_time", tzinfo=window.tz))
        .values("day").annotate(seconds=SECONDS).order_by("day")
    }
    total = agg["total"] or 0
    return {
        "month": window.as_dict(),
        "total_seconds": total,
        "total_hours": hours(total),
        "entry_count": agg["entry_count"],
        "daily": [
            {"date": d.isoformat(), **_seconds_and_hours(per_day.get(d, 0))}
            for d in window.days()
        ],
        "weekly": [
            {"start_date": w["start_date"].isoformat(),
             "end_date": w["end_date"].isoformat(),
             **_seconds_and_hours(agg[f"w{i}"] or 0)}
            for i, w in enumerate(weeks)
        ],
    }, total


def _by_project(entries, total):
    qs = (entries.order_by().values("project_id", "project__name")
          .annotate(seconds=SECONDS).order_by("-seconds", "project_id"))
    return _top_with_other(
        qs, total,
        lambda r: {"project_id": r["project_id"],
                   "name": r["project__name"] or UNASSIGNED_NAME,
                   **_seconds_and_hours(r["seconds"])},
        lambda s: {"project_id": None, "name": "Other", **_seconds_and_hours(s)},
    )


def personal_month_report(user, window):
    entries = _completed_entries(window.start, window.end).filter(user=user)
    data, total = _core(entries, window)
    data["by_project"] = _by_project(entries, total)

    task_entries = entries.filter(task__isnull=False)
    task_total = task_entries.aggregate(t=SECONDS)["t"] or 0
    qs = (task_entries.order_by()
          .values("task_id", "task__title", "task__board_id", "task__board__name")
          .annotate(seconds=SECONDS).order_by("-seconds", "task_id"))
    data["by_task"] = _top_with_other(
        qs, task_total,
        lambda r: {"task_id": r["task_id"], "title": r["task__title"],
                   "board_id": r["task__board_id"],
                   "board_name": r["task__board__name"],
                   **_seconds_and_hours(r["seconds"])},
        lambda s: {"task_id": None, "title": "Other", "board_id": None,
                   "board_name": None, **_seconds_and_hours(s)},
    )
    return data


def team_month_report(team, window):
    entries = _completed_entries(window.start, window.end).filter(
        task__board__team_id=team.id)
    data, total = _core(entries, window)
    data["by_project"] = _by_project(entries, total)

    per_member = {
        r["user_id"]: r
        for r in entries.order_by().values("user_id")
        .annotate(seconds=SECONDS, entry_count=Count("id"))
    }
    ids = set(TeamMember.objects.filter(team=team)
              .values_list("user_id", flat=True)) | set(per_member)
    users = User.objects.in_bulk(ids)
    by_member = []
    for uid, user in users.items():
        row = per_member.get(uid, {})
        s = row.get("seconds") or 0
        by_member.append({
            "user_id": str(uid), "name": user_display_name(user),
            "entry_count": row.get("entry_count", 0), **_seconds_and_hours(s)})
    by_member.sort(key=lambda m: (-m["seconds"], m["name"].lower(), m["user_id"]))
    data["team"] = {"id": team.id, "name": team.name}
    data["by_member"] = by_member
    return data