"""Ledger awards, progress sync, and leaderboard payload builders.

Totals always come from PointLedger. Automatic awards are idempotent: the
unique constraint on (user, source, source_key) means the same event cannot
pay twice, even if a signal and a later sync both try.
"""
from datetime import datetime, timedelta

from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone

from calendar_app.models import MeetingAttendee
from chat.serializers import initials
from masterclasses.models import MasterclassAssignment
from rewards.services import term_start
from tasks.models import Task
from teams.models import Team, TeamMember
from time_tracking.models import TimeEntry
from time_tracking.periods import get_report_timezone, report_week
from users.directory_views import is_admin
from users.display import public_name
from users.models import User, UserProfile

from .models import Badge, Challenge, PointLedger, UserBadge, UserChallenge
from .rules import (
    AVATAR_TONES,
    INTERNSHIP_MILESTONE_HOURS,
    POINTS_MASTERCLASS,
    POINTS_PER_HOUR,
    POINTS_TASK_COMPLETED,
    QUICK_WAYS,
    SCORE_GUIDE,
    WEEKLY_HOURS_TARGET,
)


def term_end():
    """Exclusive end of the current term (the calendar year, matching Flo-Cash)."""
    start = term_start()
    return timezone.make_aware(datetime(start.year + 1, 1, 1))


def week_window():
    return report_week()


def can_award_manual_points(user):
    """Admins, global team leads, and leads of at least one team."""
    if is_admin(user) or user.roles.filter(name="team_lead").exists():
        return True
    return TeamMember.objects.filter(user=user, role="lead").exists()


def can_adjust_points_for(actor, target):
    if is_admin(actor) or actor.roles.filter(name="team_lead").exists():
        return True
    led_teams = TeamMember.objects.filter(user=actor, role="lead").values("team_id")
    return TeamMember.objects.filter(team_id__in=led_teams, user=target).exists()


def tone_for(value):
    raw = str(value).replace("-", "")
    try:
        index = int(raw[:8], 16)
    except ValueError:
        index = sum(ord(ch) for ch in raw)
    return AVATAR_TONES[index % len(AVATAR_TONES)]


def hours_from_seconds(seconds):
    return round((seconds or 0) / 3600, 2)


def points_for_duration(seconds):
    if not seconds:
        return 0
    return (int(seconds) * POINTS_PER_HOUR) // 3600


def ledger_total(user, *, start=None, end=None):
    qs = PointLedger.objects.filter(user=user)
    if start is not None:
        qs = qs.filter(created_at__gte=start)
    if end is not None:
        qs = qs.filter(created_at__lt=end)
    return qs.aggregate(total=Sum("points"))["total"] or 0


def award_points(user, points, reason, source, source_key="", awarded_by=None, created_at=None):
    """Write one ledger row. Returns the row, or the existing row if this event already paid."""
    if not points:
        return None
    defaults = {
        "points": points,
        "reason": reason[:255],
        "awarded_by": awarded_by,
    }
    if created_at is not None:
        defaults["created_at"] = created_at
    try:
        with transaction.atomic():
            if source_key:
                entry, created = PointLedger.objects.get_or_create(
                    user=user,
                    source=source,
                    source_key=str(source_key),
                    defaults=defaults,
                )
            else:
                entry = PointLedger.objects.create(
                    user=user,
                    source=source,
                    source_key="",
                    **defaults,
                )
                created = True
    except IntegrityError:
        entry = PointLedger.objects.filter(
            user=user, source=source, source_key=str(source_key)
        ).first()
        created = False
    if created and source not in (PointLedger.SOURCE_BADGE, PointLedger.SOURCE_CHALLENGE):
        evaluate_unlocks(user)
    return entry


def award_task(task):
    if task.status != Task.STATUS_DONE:
        return None
    user = task.completed_by or task.assigned_to or task.created_by
    if user is None:
        return None
    return award_points(
        user,
        POINTS_TASK_COMPLETED,
        f"Completed task: {task.title}"[:255],
        PointLedger.SOURCE_TASK,
        source_key=str(task.id),
        created_at=task.completed_at or timezone.now(),
    )


def award_time_entry(entry):
    if entry.status != TimeEntry.Status.COMPLETED:
        return None
    points = points_for_duration(entry.duration)
    if points <= 0:
        return None
    hours = hours_from_seconds(entry.duration)
    return award_points(
        entry.user,
        points,
        f"Logged {hours}h",
        PointLedger.SOURCE_TIME,
        source_key=str(entry.id),
        created_at=entry.end_time or timezone.now(),
    )


def award_masterclass(assignment):
    if assignment.status != MasterclassAssignment.STATUS_COMPLETED:
        return None
    name = getattr(assignment.masterclass, "name", "") or "masterclass"
    return award_points(
        assignment.user,
        POINTS_MASTERCLASS,
        f"Finished masterclass: {name}"[:255],
        PointLedger.SOURCE_MASTERCLASS,
        source_key=str(assignment.id),
        created_at=assignment.completed_at or timezone.now(),
    )


def completed_tasks_qs(user):
    assigned = Task.assignees.through.objects.filter(user=user).values("task_id")
    return Task.objects.filter(status=Task.STATUS_DONE).filter(
        Q(completed_by=user) | Q(assigned_to=user) | Q(id__in=assigned)
    ).distinct()


def hours_logged(user):
    seconds = (
        TimeEntry.objects.filter(
            user=user, status=TimeEntry.Status.COMPLETED
        ).aggregate(total=Sum("duration"))["total"]
        or 0
    )
    return hours_from_seconds(seconds)


def masterclasses_finished(user):
    return MasterclassAssignment.objects.filter(
        user=user, status=MasterclassAssignment.STATUS_COMPLETED
    ).count()


def meetings_attended(user):
    return MeetingAttendee.objects.filter(user=user, attended=True).count()


def tasks_before_deadline(user):
    count = 0
    for task in completed_tasks_qs(user).exclude(due_date=None).exclude(completed_at=None):
        completed_on = timezone.localtime(task.completed_at).date()
        if completed_on <= task.due_date:
            count += 1
    return count


def goal_progress(user, goal_type, *, start=None, end=None):
    if goal_type == Badge.GOAL_HOURS:
        qs = TimeEntry.objects.filter(user=user, status=TimeEntry.Status.COMPLETED)
        if start is not None:
            qs = qs.filter(end_time__gte=start)
        if end is not None:
            qs = qs.filter(end_time__lt=end)
        seconds = qs.aggregate(total=Sum("duration"))["total"] or 0
        return int(hours_from_seconds(seconds))
    if goal_type == Badge.GOAL_TASKS:
        qs = completed_tasks_qs(user)
        if start is not None:
            qs = qs.filter(completed_at__gte=start)
        if end is not None:
            qs = qs.filter(completed_at__lt=end)
        return qs.count()
    if goal_type == Badge.GOAL_MASTERCLASSES:
        qs = MasterclassAssignment.objects.filter(
            user=user, status=MasterclassAssignment.STATUS_COMPLETED
        )
        if start is not None:
            qs = qs.filter(completed_at__gte=start)
        if end is not None:
            qs = qs.filter(completed_at__lt=end)
        return qs.count()
    if goal_type == Badge.GOAL_MEETINGS:
        return meetings_attended(user)
    if goal_type == Badge.GOAL_TASKS_BEFORE_DEADLINE:
        return tasks_before_deadline(user)
    return 0


def _aware_start(day):
    if day is None:
        return None
    tz = get_report_timezone()
    return timezone.make_aware(datetime.combine(day, datetime.min.time()), tz)


def _aware_end(day):
    if day is None:
        return None
    return _aware_start(day) + timedelta(days=1)


def evaluate_unlocks(user):
    """Award badges and challenges whose goals the user has reached."""
    today = timezone.now().astimezone(get_report_timezone()).date()
    for badge in Badge.objects.filter(active=True):
        if badge.starts_on and today < badge.starts_on:
            continue
        if badge.ends_on and today > badge.ends_on:
            continue
        current = goal_progress(
            user,
            badge.goal_type,
            start=_aware_start(badge.starts_on),
            end=_aware_end(badge.ends_on),
        )
        if current >= badge.goal_target:
            unlock_badge(user, badge)
    for challenge in Challenge.objects.filter(active=True):
        if today < challenge.starts_on or today > challenge.ends_on:
            continue
        current = goal_progress(
            user,
            challenge.goal_type,
            start=_aware_start(challenge.starts_on),
            end=_aware_end(challenge.ends_on),
        )
        if current >= challenge.goal_target:
            complete_challenge(user, challenge)


def unlock_badge(user, badge):
    with transaction.atomic():
        _, created = UserBadge.objects.get_or_create(user=user, badge=badge)
        if created and badge.bonus_points:
            award_points(
                user,
                badge.bonus_points,
                f"Badge unlocked: {badge.name}"[:255],
                PointLedger.SOURCE_BADGE,
                source_key=str(badge.id),
            )
        return created


def complete_challenge(user, challenge):
    with transaction.atomic():
        _, created = UserChallenge.objects.get_or_create(user=user, challenge=challenge)
        if created and challenge.bonus_points:
            award_points(
                user,
                challenge.bonus_points,
                f"Challenge completed: {challenge.name}"[:255],
                PointLedger.SOURCE_CHALLENGE,
                source_key=str(challenge.id),
            )
        return created


def sync_user(user):
    """Backfill ledger rows for work that finished before this app existed."""
    for task in completed_tasks_qs(user):
        award_task(task)
    for entry in TimeEntry.objects.filter(user=user, status=TimeEntry.Status.COMPLETED):
        award_time_entry(entry)
    for assignment in MasterclassAssignment.objects.filter(
        user=user, status=MasterclassAssignment.STATUS_COMPLETED
    ).select_related("masterclass"):
        award_masterclass(assignment)
    evaluate_unlocks(user)


def ranked_users(team_id=None):
    memberships = TeamMember.objects.filter(role__in=("intern", "member"))
    if team_id is not None:
        memberships = memberships.filter(team_id=team_id)
    user_ids = set(memberships.values_list("user_id", flat=True))
    return list(User.objects.filter(id__in=user_ids).order_by("username", "email"))


def sync_ranked_users(team_id=None):
    for user in ranked_users(team_id):
        sync_user(user)


def primary_team(user):
    membership = (
        TeamMember.objects.filter(user=user)
        .select_related("team")
        .order_by("joined_at")
        .first()
    )
    return membership.team if membership else None


def team_lead_name(team):
    if team is None:
        return ""
    lead = (
        TeamMember.objects.filter(team=team, role="lead")
        .select_related("user")
        .first()
    )
    return public_name(lead.user) if lead else ""


def person_payload(user):
    name = public_name(user)
    return {
        "id": str(user.id),
        "name": name,
        "initials": initials(name),
        "tone": tone_for(user.id),
    }


def _period_bounds(period):
    if period == "week":
        week = week_window()
        return week.start, week.end
    return term_start(), term_end()


def ranking_rows(period="term", team_id=None, current_user=None):
    start, end = _period_bounds(period)
    week = week_window()
    term_from, term_to = term_start(), term_end()
    users = ranked_users(team_id)
    if current_user and current_user.id not in {u.id for u in users}:
        users.append(current_user)

    scored = []
    for user in users:
        period_points = ledger_total(user, start=start, end=end)
        scored.append(
            {
                "user": user,
                "period_points": period_points,
                "week_points": ledger_total(user, start=week.start, end=week.end),
                "term_points": ledger_total(user, start=term_from, end=term_to),
            }
        )
    scored.sort(key=lambda row: (-row["period_points"], public_name(row["user"]).lower()))

    previous_ranks = _previous_ranks(period, team_id, current_user)
    badges_total = Badge.objects.filter(active=True).count()
    rows = []
    for index, item in enumerate(scored, start=1):
        user = item["user"]
        team = primary_team(user)
        previous = previous_ranks.get(user.id, index)
        payload = person_payload(user)
        payload.update(
            {
                "rank": index,
                "team": team.name if team else "",
                "badgesEarned": UserBadge.objects.filter(user=user).count(),
                "badgesTotal": badges_total,
                "weekPoints": item["week_points"],
                "points": item["term_points"] if period == "term" else item["period_points"],
                "rankDelta": previous - index,
                "isCurrentUser": bool(current_user and user.id == current_user.id),
            }
        )
        if period == "term":
            payload["points"] = item["term_points"]
        rows.append(payload)
    return rows


def _previous_ranks(period, team_id, current_user):
    if period == "week":
        previous = week_window().previous()
        start, end = previous.start, previous.end
    else:
        start = term_start()
        end = week_window().start
    users = ranked_users(team_id)
    if current_user and current_user.id not in {u.id for u in users}:
        users.append(current_user)
    scored = [
        (user.id, ledger_total(user, start=start, end=end), public_name(user).lower())
        for user in users
    ]
    scored.sort(key=lambda item: (-item[1], item[2]))
    return {user_id: index for index, (user_id, _, _) in enumerate(scored, start=1)}


def team_ranking_rows(current_user=None):
    current_team = primary_team(current_user) if current_user else None
    rows = []
    for team in Team.objects.all().order_by("name"):
        members = list(
            TeamMember.objects.filter(team=team, role__in=("intern", "member")).select_related(
                "user"
            )
        )
        intern_count = len(members)
        team_points = 0
        reached = 0
        for membership in members:
            team_points += ledger_total(
                membership.user, start=term_start(), end=term_end()
            )
            if hours_logged(membership.user) >= INTERNSHIP_MILESTONE_HOURS[0]:
                reached += 1
        average = round(team_points / intern_count) if intern_count else 0
        rows.append(
            {
                "id": str(team.id),
                "name": team.name,
                "tone": tone_for(team.id),
                "internCount": intern_count,
                "milestoneCurrent": reached,
                "milestoneTotal": intern_count,
                "averagePoints": average,
                "teamPoints": team_points,
                "isCurrentTeam": bool(current_team and team.id == current_team.id),
            }
        )
    rows.sort(key=lambda row: (-row["teamPoints"], row["name"].lower()))
    for index, row in enumerate(rows, start=1):
        row["rank"] = index
    return rows


def badge_item(user, badge):
    earned = UserBadge.objects.filter(user=user, badge=badge).first()
    current = goal_progress(
        user,
        badge.goal_type,
        start=_aware_start(badge.starts_on),
        end=_aware_end(badge.ends_on),
    )
    remaining = max(0, badge.goal_target - current)
    ring = "muted"
    if earned:
        ring = "silver" if badge.tier in (Badge.TIER_SILVER, Badge.TIER_GOLD, Badge.TIER_PLATINUM) else "bronze"
        if badge.tier == Badge.TIER_BRONZE:
            ring = "bronze"
    item = {
        "id": badge.slug,
        "name": badge.name,
        "bonus": badge.bonus_points,
        "earned": bool(earned),
        "ringTone": ring if earned else "muted",
        "tier": badge.tier,
        "description": badge.description,
    }
    if earned:
        item["earnedDate"] = f"Earned {earned.earned_at.strftime('%b.')} {earned.earned_at.day}"
    else:
        item["progress"] = {"current": min(current, badge.goal_target), "total": badge.goal_target}
        item["remainingLabel"] = _remaining_label(badge.goal_type, remaining)
    return item


def _remaining_label(goal_type, remaining):
    labels = {
        Badge.GOAL_HOURS: "hours to go",
        Badge.GOAL_TASKS: "tasks to go",
        Badge.GOAL_MASTERCLASSES: "more masterclasses",
        Badge.GOAL_MEETINGS: "meetings to go",
        Badge.GOAL_TASKS_BEFORE_DEADLINE: "on-time tasks to go",
    }
    unit = labels.get(goal_type, "to go")
    if goal_type == Badge.GOAL_MASTERCLASSES:
        return f"{remaining} {unit}"
    return f"{remaining} {unit}"


def badges_payload(user):
    items = [badge_item(user, badge) for badge in Badge.objects.filter(active=True)]
    earned = [item for item in items if item["earned"]]
    points = (
        PointLedger.objects.filter(user=user, source=PointLedger.SOURCE_BADGE).aggregate(
            total=Sum("points")
        )["total"]
        or 0
    )
    total = len(items)
    earned_count = len(earned)
    return {
        "meta": f"{earned_count} of {total} earned · milestone badges, earned once",
        "viewMeta": "milestone badges · earned once · points added when unlocked",
        "earnedCount": earned_count,
        "totalCount": total,
        "pointsFromBadges": points,
        "items": items,
    }


def challenge_status(user, challenge, today):
    completion = UserChallenge.objects.filter(user=user, challenge=challenge).first()
    if completion:
        return "completed", completion
    if today < challenge.starts_on:
        return "upcoming", None
    if today > challenge.ends_on:
        return "missed", None
    return "active", None


def challenge_item(user, challenge, today):
    status, completion = challenge_status(user, challenge, today)
    current = goal_progress(
        user,
        challenge.goal_type,
        start=_aware_start(challenge.starts_on),
        end=_aware_end(challenge.ends_on),
    )
    target = challenge.goal_target
    item = {
        "id": challenge.slug,
        "title": challenge.name,
        "description": challenge.description,
        "bonusPoints": challenge.bonus_points,
        "status": status,
        "current": min(current, target) if status != "upcoming" else 0,
        "target": target,
    }
    if challenge.note:
        item["note"] = challenge.note
    if status == "active":
        item["endsOn"] = challenge.ends_on.isoformat()
    elif status == "completed" and completion:
        item["completedOn"] = completion.completed_at.date().isoformat()
        item["current"] = target
    elif status == "upcoming":
        item["startsOn"] = challenge.starts_on.isoformat()
    elif status == "missed":
        item["endsOn"] = challenge.ends_on.isoformat()
    return item


def challenges_payload(user):
    today = timezone.now().astimezone(get_report_timezone()).date()
    items = [
        challenge_item(user, challenge, today)
        for challenge in Challenge.objects.filter(active=True)
    ]
    return {"asOf": today.isoformat(), "challenges": items}


def overview_challenge_items(user):
    today = timezone.now().astimezone(get_report_timezone()).date()
    items = []
    for challenge in Challenge.objects.filter(active=True):
        status, _ = challenge_status(user, challenge, today)
        if status != "active":
            continue
        current = goal_progress(
            user,
            challenge.goal_type,
            start=_aware_start(challenge.starts_on),
            end=_aware_end(challenge.ends_on),
        )
        target = challenge.goal_target or 1
        items.append(
            {
                "id": challenge.slug,
                "title": challenge.name,
                "description": challenge.description,
                "current": min(current, challenge.goal_target),
                "total": challenge.goal_target,
                "percent": min(100, round(current / target * 100)),
                "bonus": challenge.bonus_points,
                "ends": f"ends {challenge.ends_on.isoformat()}",
            }
        )
    return items


def learning_payload(user):
    hours = hours_logged(user)
    finished = masterclasses_finished(user)
    assigned = MasterclassAssignment.objects.filter(user=user).count()
    points = (
        PointLedger.objects.filter(
            user=user, source=PointLedger.SOURCE_MASTERCLASS
        ).aggregate(total=Sum("points"))["total"]
        or 0
    )
    modules = []
    for assignment in MasterclassAssignment.objects.filter(user=user).select_related(
        "masterclass"
    ):
        if assignment.status == MasterclassAssignment.STATUS_COMPLETED:
            state = "complete"
        elif assignment.status == MasterclassAssignment.STATUS_IN_PROGRESS:
            state = "active"
        else:
            state = "open"
        module = {
            "id": str(assignment.id),
            "title": assignment.masterclass.name or "Masterclass",
            "state": state,
        }
        if state == "complete":
            module["points"] = POINTS_MASTERCLASS
        modules.append(module)
    target = UserProfile.for_user(user).internship_target_hours
    return {
        "meta": "time = hours · output = points",
        "stats": [
            {"id": "hours", "value": f"{int(hours)}h", "label": f"toward {target}"},
            {"id": "points", "value": str(points), "label": "points"},
            {
                "id": "masterclasses",
                "value": f"{finished}/{assigned or finished}",
                "label": "masterclasses",
            },
        ],
        "modules": modules,
    }


def tracked_payload(user):
    week = week_window()
    hours = hours_from_seconds(
        TimeEntry.objects.filter(
            user=user,
            status=TimeEntry.Status.COMPLETED,
            end_time__gte=week.start,
            end_time__lt=week.end,
        ).aggregate(total=Sum("duration"))["total"]
        or 0
    )
    week_points = ledger_total(user, start=week.start, end=week.end)
    assigned = Task.objects.filter(
        Q(assigned_to=user) | Q(assignees=user)
    ).distinct()
    due = assigned.filter(due_date__gte=week.start_date, due_date__lte=week.end_date)
    done = due.filter(status=Task.STATUS_DONE).count()
    due_count = due.count()
    meetings_done = MeetingAttendee.objects.filter(
        user=user, attended=True, event__date__gte=week.start_date, event__date__lte=week.end_date
    ).count()
    meetings_total = MeetingAttendee.objects.filter(
        user=user, event__date__gte=week.start_date, event__date__lte=week.end_date
    ).count()

    def row(row_id, label, source, current, total, value, status):
        percent = 0 if not total else min(100, round(current / total * 100))
        return {
            "id": row_id,
            "label": label,
            "source": source,
            "percent": percent,
            "value": value,
            "status": status,
        }

    return {
        "meta": "counted by the portal · confirmed by your lead",
        "rows": [
            row(
                "hours",
                "Hours logged",
                "Flo-Timer",
                hours,
                WEEKLY_HOURS_TARGET,
                f"{hours} / {WEEKLY_HOURS_TARGET}h",
                "confirmed" if hours else "open",
            ),
            row(
                "engagement",
                "Engagement points",
                "Leaderboard",
                1 if week_points else 0,
                1,
                f"+{week_points}",
                "confirmed" if week_points else "open",
            ),
            row(
                "tasks",
                "Tasks completed",
                "Tasks",
                done,
                due_count or 1,
                f"{done} / {due_count}",
                "confirmed" if due_count and done == due_count else "open",
            ),
            row(
                "meetings",
                "Meetings attended",
                "Flo-Meetings",
                meetings_done,
                meetings_total or 1,
                f"{meetings_done} / {meetings_total}",
                "confirmed" if meetings_total and meetings_done == meetings_total else "open",
            ),
        ],
        "legend": "Green = lead confirmed. Amber = lead flagged a mistake (note sent). Open = waiting on lead.",
    }


def internship_progress_payload(user):
    hours = hours_logged(user)
    target = UserProfile.for_user(user).internship_target_hours
    milestones = []
    reached = 0
    current_set = False
    for hours_mark in INTERNSHIP_MILESTONE_HOURS:
        if hours >= hours_mark:
            state = "complete"
            reached += 1
        elif not current_set:
            state = "current"
            current_set = True
        else:
            state = "upcoming"
        milestones.append(
            {
                "id": str(hours_mark),
                "hours": f"{hours_mark}h",
                "date": "",
                "state": state,
            }
        )
    return {
        "meta": "hours track completion",
        "hoursLogged": hours,
        "hoursTotal": target,
        "milestonesSummary": f"{reached} of {len(INTERNSHIP_MILESTONE_HOURS)} milestones",
        "milestones": milestones,
        "note": "Hours count toward internship completion and award points when logged.",
    }


def points_by_week(user):
    week = week_window()
    weeks = []
    cursor = week
    history = []
    for _ in range(8):
        history.append(cursor)
        cursor = cursor.previous()
    history.reverse()
    for index, window in enumerate(history, start=1):
        weeks.append(
            {
                "id": f"w{index}",
                "label": f"W{index}",
                "points": ledger_total(user, start=window.start, end=window.end),
                "isCurrent": window.start_date == week.start_date,
            }
        )
    return {
        "title": "Points by Week",
        "meta": "last 8 weeks",
        "weeks": weeks,
    }


def position_payload(user, rows):
    mine = next((row for row in rows if row["id"] == str(user.id)), None)
    rank = mine["rank"] if mine else len(rows) + 1
    points = mine["points"] if mine else 0
    ahead = next((row for row in rows if row["rank"] == rank - 1), None)
    next_target = {
        "name": ahead["name"] if ahead else "",
        "rank": ahead["rank"] if ahead else rank,
        "pointsToPass": max(0, (ahead["points"] - points + 1) if ahead else 0),
        "progressPercent": (
            min(100, round(points / ahead["points"] * 100)) if ahead and ahead["points"] else 100
        ),
    }
    delta = mine["rankDelta"] if mine else 0
    if delta > 0:
        delta_label = f"{delta} place{'s' if delta != 1 else ''} since last week"
    elif delta < 0:
        delta_label = f"{abs(delta)} place{'s' if abs(delta) != 1 else ''} since last week"
    else:
        delta_label = "No change since last week"
    return {
        "title": "Your Position",
        "rank": rank,
        "totalInterns": len(rows),
        "rankDelta": delta,
        "rankDeltaLabel": delta_label,
        "nextTarget": next_target,
        "quickWaysLabel": "Quickest ways to earn them",
        "quickWays": list(QUICK_WAYS),
    }


def overview_payload(user):
    sync_ranked_users()
    sync_user(user)
    team = primary_team(user)
    rows = ranking_rows("term", current_user=user)
    mine = next((row for row in rows if row["id"] == str(user.id)), None)
    rank = mine["rank"] if mine else len(rows)
    term_points = ledger_total(user, start=term_start(), end=term_end())
    week_points = ledger_total(user, start=week_window().start, end=week_window().end)
    badges = badges_payload(user)
    hours = hours_logged(user)
    target = UserProfile.for_user(user).internship_target_hours
    hours_percent = 0 if not target else min(100, round(hours / target * 100))
    podium = []
    for row in rows[:3]:
        podium.append(
            {
                "rank": row["rank"],
                "name": row["name"].split()[0],
                "initials": row["initials"],
                "points": row["points"],
                "tone": row["tone"],
            }
        )
    engagement_rows = []
    for row in rows[3:8]:
        engagement_rows.append(
            {
                "rank": row["rank"],
                "id": row["id"],
                "name": row["name"],
                "initials": row["initials"],
                "tone": row["tone"],
                "team": row["team"],
                "weekPoints": row["weekPoints"],
                "points": row["points"],
                "isCurrentUser": row["isCurrentUser"],
            }
        )
    today = timezone.now().astimezone(get_report_timezone()).date()
    return {
        "intern": {
            "name": public_name(user),
            "statusLabel": "On track" if hours or term_points else "Getting started",
            "team": team.name if team else "",
            "lead": team_lead_name(team),
            "asOfDate": today.strftime("%m/%d/%Y"),
        },
        "statCards": [
            {
                "id": "points-rank",
                "label": "Points Rank",
                "value": f"#{rank}" if rows else "—",
                "note": f"of {len(rows)} intern{'s' if len(rows) != 1 else ''}",
            },
            {
                "id": "engagement-points",
                "label": "Engagement Points",
                "value": f"{term_points:,}",
                "note": f"+{week_points} this week",
                "noteTone": "success" if week_points else "muted",
            },
            {
                "id": "badges",
                "label": "Badges",
                "value": f"{badges['earnedCount']}/{badges['totalCount']}",
                "note": f"{max(0, badges['totalCount'] - badges['earnedCount'])} to unlock",
            },
            {
                "id": "internship-hours",
                "label": "Internship Hours",
                "value": f"{hours_percent}%",
                "note": f"{int(hours)} of {target} hours",
                "ringPercent": hours_percent,
            },
        ],
        "tracked": tracked_payload(user),
        "internshipProgress": internship_progress_payload(user),
        "engagement": {
            "meta": "points only · this term",
            "podium": podium,
            "rankings": engagement_rows,
            "showAllLabel": f"Show all {len(rows)} intern{'s' if len(rows) != 1 else ''}",
        },
        "teamRankings": {
            "meta": "sum of each team's engagement points",
            "rows": team_ranking_rows(user),
            "currentTeamLabel": "Your team",
            "footnote": "Team points add up every member's engagement points.",
        },
        "challenges": {
            "meta": "bonus on top of task points",
            "items": overview_challenge_items(user),
        },
        "learning": learning_payload(user),
        "badges": badges,
        "scoreGuide": {
            "meta": "same scale for every intern",
            "rules": list(SCORE_GUIDE),
        },
    }


def rankings_payload(user, period, team_id=None):
    sync_ranked_users(team_id)
    sync_user(user)
    rows = ranking_rows(period, team_id=team_id, current_user=user)
    return {
        "title": "All Interns",
        "meta": "engagement points only",
        "periods": [
            {"id": "week", "label": "This week"},
            {"id": "term", "label": "Whole term"},
        ],
        "activePeriodId": period,
        "searchPlaceholder": "Search interns",
        "rows": rows,
        "pageSize": 10,
        "previousLabel": "Previous",
        "nextLabel": "Next",
        "position": position_payload(user, rows),
        "pointsByWeek": points_by_week(user),
        "teams": team_ranking_rows(user),
        "period": {
            "id": period,
            "start": _period_bounds(period)[0].date().isoformat(),
            "end": (_period_bounds(period)[1] - timedelta(days=1)).date().isoformat()
            if period == "term"
            else week_window().end_date.isoformat(),
        },
    }
