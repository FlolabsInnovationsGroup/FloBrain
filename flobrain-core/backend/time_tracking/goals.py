"""
Progress of time goals.

Like reports, goals count only completed entries, and an entry belongs to the
day it started on in REPORT_TIMEZONE.
"""

from datetime import timedelta
from decimal import ROUND_DOWN, Decimal

from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce, TruncDate
from django.db.models.lookups import GreaterThanOrEqual, LessThanOrEqual
from django.utils import timezone

from .models import TimeEntry, TimeGoal
from .periods import get_report_timezone

COMPLETED = "completed"
AT_RISK = "at_risk"
ON_TRACK = "on_track"


def goals_with_progress(user):
    """The user's goals with `tracked_seconds`, all in a single query."""
    entry = "user__time_entries"
    day = TruncDate(f"{entry}__start_time", tzinfo=get_report_timezone())

    counts_towards_goal = (
        Q(**{f"{entry}__status": TimeEntry.Status.COMPLETED})
        & Q(GreaterThanOrEqual(day, F("start_date")))
        & Q(LessThanOrEqual(day, F("end_date")))
        & (
            Q(scope=TimeGoal.Scope.GENERAL)
            | Q(
                scope=TimeGoal.Scope.PROJECT,
                **{f"{entry}__project": F("project")},
            )
            | Q(scope=TimeGoal.Scope.TASK, **{f"{entry}__task": F("task")})
        )
    )

    return (
        TimeGoal.objects.filter(user=user)
        .select_related("project", "task")
        .annotate(
            tracked_seconds=Coalesce(
                Sum(f"{entry}__duration", filter=counts_towards_goal), 0
            )
        )
        .order_by("end_date", "id")
    )


def today():
    return timezone.now().astimezone(get_report_timezone()).date()


def goal_percent(tracked_seconds, target_hours):
    """Rounded down, so only a completed goal reads 100%. May exceed 100."""
    percent = Decimal(tracked_seconds) / (Decimal(target_hours) * 36)
    return float(percent.quantize(Decimal("0.1"), rounding=ROUND_DOWN))


def goal_status(tracked_seconds, target_hours, start_date, end_date, today):
    target_seconds = Decimal(target_hours) * 3600
    if tracked_seconds >= target_seconds:
        return COMPLETED

    # Days that are over, so today's work is not expected until tomorrow.
    total_days = (end_date - start_date + timedelta(days=1)).days
    days_passed = min(max((today - start_date).days, 0), total_days)

    # tracked / target < days_passed / total_days, without dividing.
    if tracked_seconds * total_days < target_seconds * days_passed:
        return AT_RISK
    return ON_TRACK
