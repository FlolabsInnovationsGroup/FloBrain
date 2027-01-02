"""Leaderboard endpoints for the Overview, Rankings, Badges and Challenges pages.

GET bodies follow the shapes in the website's
src/components/v2/leaderboard/mockData.ts and types.ts.
"""
import uuid

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from flobrain.api_support import (
    JWTUserRateThrottle,
    authenticate,
    bad_request,
    forbidden,
    unauthorized,
)
from users.models import User

from .models import PointLedger
from .services import (
    badges_payload,
    can_adjust_points_for,
    can_award_manual_points,
    challenges_payload,
    overview_payload,
    rankings_payload,
    award_points,
    sync_user,
)


def _page_list(items, request, default_size=10, max_size=100):
    page = request.query_params.get("page")
    size = request.query_params.get("page_size")
    try:
        page = 1 if page in (None, "") else int(page)
        size = default_size if size in (None, "") else int(size)
    except (TypeError, ValueError):
        return None, None, bad_request("page and page_size must be integers.")
    if page < 1 or size < 1:
        return None, None, bad_request("page and page_size must be integers.")
    size = min(size, max_size)
    total = len(items)
    start = (page - 1) * size
    sliced = items[start:start + size]
    meta = {
        "count": total,
        "page": page,
        "page_size": size,
        "total_pages": (total + size - 1) // size if total else 0,
        "has_next": start + size < total,
        "has_previous": page > 1,
    }
    return sliced, meta, None


class LeaderboardOverviewView(APIView):
    throttle_classes = [JWTUserRateThrottle]

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()
        return Response(overview_payload(user), status=status.HTTP_200_OK)


class LeaderboardRankingsView(APIView):
    throttle_classes = [JWTUserRateThrottle]

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        period = (request.query_params.get("period") or "term").strip().lower()
        if period not in ("week", "term"):
            return bad_request("period must be week or term.")

        team_id = request.query_params.get("team_id")
        parsed_team_id = None
        if team_id not in (None, ""):
            try:
                parsed_team_id = int(team_id)
            except (TypeError, ValueError):
                return bad_request("team_id must be an integer.")

        payload = rankings_payload(user, period, team_id=parsed_team_id)
        rows, meta, error = _page_list(payload["rows"], request, default_size=10)
        if error:
            return error
        payload["rows"] = rows
        payload["pagination"] = meta
        return Response(payload, status=status.HTTP_200_OK)


class LeaderboardBadgesView(APIView):
    throttle_classes = [JWTUserRateThrottle]

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()
        sync_user(user)
        payload = badges_payload(user)
        items, meta, error = _page_list(payload["items"], request, default_size=25)
        if error:
            return error
        payload["items"] = items
        payload["pagination"] = meta
        return Response(payload, status=status.HTTP_200_OK)


class LeaderboardChallengesView(APIView):
    throttle_classes = [JWTUserRateThrottle]

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()
        sync_user(user)
        payload = challenges_payload(user)
        items, meta, error = _page_list(payload["challenges"], request, default_size=25)
        if error:
            return error
        payload["challenges"] = items
        payload["pagination"] = meta
        return Response(payload, status=status.HTTP_200_OK)


class LeaderboardPointsView(APIView):
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_write"

    def post(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()
        if not can_award_manual_points(user):
            return forbidden("Only team leads and admins can give or remove points.")

        data = request.data if isinstance(request.data, dict) else {}
        target_id = data.get("user_id")
        reason = (data.get("reason") or "").strip() if isinstance(data.get("reason"), str) else ""
        points = data.get("points")

        if not target_id:
            return bad_request("user_id is required.")
        if not reason:
            return bad_request("reason is required.")
        try:
            target_id = uuid.UUID(str(target_id))
        except (TypeError, ValueError):
            return bad_request("user_id must be a valid id.")
        try:
            points = int(points)
        except (TypeError, ValueError):
            return bad_request("points must be an integer.")
        if points == 0:
            return bad_request("points must not be zero.")

        target = User.objects.filter(pk=target_id).first()
        if target is None:
            return bad_request("user_id must be a valid id.")
        if not can_adjust_points_for(user, target):
            return forbidden("You can only adjust points for members of a team you lead.")

        entry = award_points(
            target,
            points,
            reason,
            PointLedger.SOURCE_MANUAL,
            awarded_by=user,
        )
        return Response(
            {
                "id": str(entry.id),
                "user_id": str(target.id),
                "points": entry.points,
                "reason": entry.reason,
                "source": entry.source,
                "created_at": entry.created_at.isoformat(),
            },
            status=status.HTTP_201_CREATED,
        )
