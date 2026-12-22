"""
Progress of time goals.

Like reports, goals count only completed entries, and an entry belongs to the
day it started on in REPORT_TIMEZONE.

`goals_with_progress()` loads the user's goals with one query and then sums
every goal's tracked time in a single aggregate query, so the query count does
not grow with the number of goals.
"""

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Q, Sum
from django.utils import timezone

from .models import TimeEntry, TimeGoal
from .periods import get_report_timezone, report_week, start_of_day

COMPLETED = "completed"
AT_RISK = "at_risk"
ON_TRACK = "on_track"


def today():
    """Today in the report time zone, which the time screens use."""
    return timezone.now().astimezone(get_report_timezone()).date()


def goal_scope(goal):
    """The goal's scope, inferring it for rows created before `scope` existed."""
    if goal.scope:
        return goal.scope
    if goal.task_id:
        return TimeGoal.SCOPE_TASK
    if goal.project_id:
        return TimeGoal.SCOPE_PROJECT
    return TimeGoal.SCOPE_GENERAL


def month_bounds(day):
    first = day.replace(day=1)
    following = (first + timedelta(days=32)).replace(day=1)
    return first, following - timedelta(days=1)


def goal_window(goal, on=None):
    """
    The inclusive (start_date, end_date) a goal measures.

    Scope-based goals use their stored dates. Legacy goals derive their window:
    weekly/monthly goals roll with the current week or month, and deadline
    goals run from creation to the deadline.
    """
    if goal.start_date is not None and goal.end_date is not None:
        return goal.start_date, goal.end_date

    if on is None:
        on = today()

    tz = get_report_timezone()

    if goal.period == TimeGoal.PERIOD_WEEKLY:
        week = report_week(on)
        return week.start_date, week.end_date

    if goal.period == TimeGoal.PERIOD_MONTHLY:
        return month_bounds(on)

    created = timezone.localtime(goal.created_at, tz).date()
    end = goal.deadline or on
    return created, max(created, end)


def _goal_filter(goal, start_date, end_date):
    tz = get_report_timezone()
    start = start_of_day(start_date, tz)
    end = start_of_day(end_date + timedelta(days=1), tz)

    condition = Q(
        status=TimeEntry.Status.COMPLETED,
        start_time__gte=start,
        start_time__lt=end,
    )

    scope = goal_scope(goal)
    if scope == TimeGoal.SCOPE_PROJECT:
        if goal.project_id is None:
            # A goal whose project was deleted cannot count anything.
            return Q(pk__isnull=True)
        condition &= Q(project_id=goal.project_id)
    elif scope == TimeGoal.SCOPE_TASK:
        if goal.task_id is None:
            return Q(pk__isnull=True)
        condition &= Q(task_id=goal.task_id)

    return condition


def _totals_for(goals, on=None):
    """
    Tracked seconds for every goal, in one aggregate query.

    Each goal contributes one conditional SUM to the same aggregate, so this
    stays a single query regardless of how many goals there are.
    """
    goals = list(goals)
    if not goals:
        return {}

    on = on or today()
    totals = {}
    aggregate = {}

    for index, goal in enumerate(goals):
        start_date, end_date = goal_window(goal, on)
        goal.window_start_date = start_date
        goal.window_end_date = end_date
        aggregate[f"goal_{index}"] = Sum(
            "duration",
            filter=_goal_filter(goal, start_date, end_date),
        )

    rows = TimeEntry.objects.filter(user_id=goals[0].user_id).aggregate(**aggregate)

    for index, goal in enumerate(goals):
        totals[index] = rows.get(f"goal_{index}") or 0

    return totals


def goals_with_progress(user, on=None):
    """The user's goals, each with `tracked_seconds`, in two constant queries."""
    goals = list(
        TimeGoal.objects.filter(user=user).select_related("project", "task")
    )
    totals = _totals_for(goals, on)
    for index, goal in enumerate(goals):
        goal.tracked_seconds = totals[index]
    return goals


def goal_with_progress(goal, on=None):
    """Attach progress to a single goal (after create or update)."""
    goal.tracked_seconds = _totals_for([goal], on)[0]
    return goal


def goal_hours(seconds):
    return round((seconds or 0) / 3600, 2)


def goal_percent(tracked_seconds, target_hours):
    """Tracked time as a percentage of the target. Not capped, so 150 is valid."""
    target = Decimal(target_hours or 0) * 3600
    if target <= 0:
        return 0.0
    value = Decimal(tracked_seconds or 0) * 100 / target
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def goal_status(tracked_seconds, target_hours, start_date, end_date, on=None):
    """
    completed: tracked time reached the target;
    at_risk:   progress is behind the share of the range that has passed;
    on_track:  anything else, including before the goal starts.
    """
    if on is None:
        on = today()

    target = Decimal(target_hours or 0) * 3600
    tracked = Decimal(tracked_seconds or 0)

    if target > 0 and tracked >= target:
        return COMPLETED

    total_days = (end_date - start_date).days + 1
    if total_days <= 0:
        return AT_RISK if tracked < target else COMPLETED

    days_passed = min(max((on - start_date).days, 0), total_days)

    # tracked / target < days_passed / total_days, without dividing.
    if target > 0 and tracked * total_days < target * days_passed:
        return AT_RISK
    return ON_TRACK


def goal_label(goal):
    """Human label used by the legacy Timer screens."""
    if goal.start_date is not None and goal.end_date is not None:
        return f"Deadline · {goal.end_date.strftime('%b')} {goal.end_date.day}"

    if goal.period == TimeGoal.PERIOD_WEEKLY:
        return "This week"
    if goal.period == TimeGoal.PERIOD_MONTHLY:
        return today().strftime("%B")
    if goal.deadline is not None:
        return f"Deadline · {goal.deadline.strftime('%b')} {goal.deadline.day}"
    return "No deadline"


def goal_note(goal):
    """The user's note, falling back to the legacy generated description."""
    if goal.note or (goal.start_date is not None and goal.end_date is not None):
        return goal.note
    if goal.period == TimeGoal.PERIOD_WEEKLY:
        return "Weekly target"
    if goal.period == TimeGoal.PERIOD_MONTHLY:
        return "Monthly target"
    return "Deadline goal"
