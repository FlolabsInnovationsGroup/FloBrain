"""
BE-08: GET /api/activity/

Who sees what:
- admins: every row;
- everyone else: rows on teams they lead, plus their own rows.

Query parameters (all optional, validated - bad values return 400):
  from, to        YYYY-MM-DD (inclusive, server timezone)
  user_id         UUID of the actor
  team_id         integer team id
  project_id      integer project id
  type            one of ActivityLog.TYPE_CHOICES
  page, page_size page_size 1..100 (default 25)
"""
import uuid
from datetime import datetime, time, timedelta

from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from flobrain.api_support import authenticate, paginate, unauthorized
from teams.models import TeamMember

from .models import ActivityLog

VALID_TYPES = {value for value, _ in ActivityLog.TYPE_CHOICES}


def visible_logs(user):
    qs = ActivityLog.objects.select_related("team", "project")
    if user.roles.filter(name="admin").exists():
        return qs
    led_team_ids = TeamMember.objects.filter(user=user, role="lead").values("team_id")
    return qs.filter(Q(team_id__in=led_team_ids) | Q(actor=user))


def _day_bounds(day):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(day, time.min), tz)
    return start, start + timedelta(days=1)


def _clock(moment):
    return timezone.localtime(moment).strftime("%H:%M:%S") if moment else None


def _serialize(log):
    return {
        "id": log.id,
        "date": timezone.localtime(log.created_at).date().isoformat(),
        "user": {"id": str(log.actor_id) if log.actor_id else None, "name": log.actor_name},
        "role": log.actor_role,
        "team": {"id": log.team_id, "name": log.team.name} if log.team_id else None,
        "project": {"id": log.project_id, "name": log.project.name} if log.project_id else None,
        "activity_type": log.activity_type,
        "activity_label": log.get_activity_type_display(),
        "details": log.details,
        "target": {"type": log.target_type, "id": log.target_id} if log.target_type else None,
        "start_time": log.started_at,
        "end_time": log.ended_at,
        # 24h local clock (hh:mm:ss) for the "Time Logged" column; events
        # without a time span use the moment they happened as the start.
        "start_clock": _clock(log.started_at or log.created_at),
        "end_clock": _clock(log.ended_at),
        "minutes": log.minutes,
        "created_at": log.created_at,
    }


class ActivityLogListView(APIView):
    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        params = request.query_params
        errors = {}
        qs = visible_logs(user)

        date_from = date_to = None
        if params.get("from"):
            date_from = _safe_date(params["from"])
            if date_from is None:
                errors["from"] = ["Use YYYY-MM-DD."]
        if params.get("to"):
            date_to = _safe_date(params["to"])
            if date_to is None:
                errors["to"] = ["Use YYYY-MM-DD."]
        if date_from and date_to and date_from > date_to:
            errors["to"] = ["Must be on or after 'from'."]

        if params.get("user_id"):
            try:
                qs = qs.filter(actor_id=uuid.UUID(params["user_id"]))
            except ValueError:
                errors["user_id"] = ["Must be a UUID."]
        for key, field in (("team_id", "team_id"), ("project_id", "project_id")):
            if params.get(key):
                if not params[key].isdigit():
                    errors[key] = ["Must be an integer."]
                else:
                    qs = qs.filter(**{field: int(params[key])})
        if params.get("type"):
            if params["type"] not in VALID_TYPES:
                errors["type"] = [f"Must be one of: {', '.join(sorted(VALID_TYPES))}."]
            else:
                qs = qs.filter(activity_type=params["type"])

        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        if date_from:
            qs = qs.filter(created_at__gte=_day_bounds(date_from)[0])
        if date_to:
            qs = qs.filter(created_at__lt=_day_bounds(date_to)[1])

        today_start, today_end = _day_bounds(timezone.localdate())
        today_qs = qs.filter(created_at__gte=today_start, created_at__lt=today_end)
        summary = {
            "total": qs.count(),
            "today": today_qs.count(),
            "active_users": today_qs.exclude(actor=None).values("actor").distinct().count(),
        }

        items, meta, error = paginate(qs.order_by("-created_at", "-id"), request)
        if error:
            return error
        return Response({
            "results": [_serialize(log) for log in items],
            "summary": summary,
            "pagination": meta,
        })


def _safe_date(raw):
    try:
        return parse_date(raw)
    except ValueError:
        return None
