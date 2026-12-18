from rest_framework.response import Response
from rest_framework.views import APIView

from users.views import get_user_from_request
from .models import TokenUsageRecord, UserPlanQuota, UserUsageSummary
from .serializers import (
    TokenUsageRecordSerializer,
    UserPlanQuotaSerializer,
    UserUsageSummarySerializer,
)
from flobrain.api_errors import not_found, unauthorized
from flobrain.api_support import paginate


class UsageQuotaView(APIView):
    """GET the requesting user's current plan quota and period usage."""

    def get(self, request):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        try:
            quota = UserPlanQuota.objects.get(user=user)
        except UserPlanQuota.DoesNotExist:
            return not_found("No quota record found for this user")
        return Response(UserPlanQuotaSerializer(quota).data)


class UsageRecordsView(APIView):
    """GET a page of the requesting user's token usage records, newest first.

    Query params: ``page`` (default 1), ``page_size`` (default 20, max 100).
    Response: ``{"results": [...], "pagination": {...}}``.
    """

    DEFAULT_PAGE_SIZE = 20
    MAX_PAGE_SIZE = 100

    def get(self, request):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        records = TokenUsageRecord.objects.filter(user=user).order_by("-created_at", "-id")
        items, meta, error = paginate(
            records, request, default_size=self.DEFAULT_PAGE_SIZE, max_size=self.MAX_PAGE_SIZE
        )
        if error:
            return error
        return Response(
            {"results": TokenUsageRecordSerializer(items, many=True).data, "pagination": meta}
        )


class UsageSummaryView(APIView):
    """GET aggregated usage summaries for the requesting user.

    Optional query params:
      period_type=daily|monthly   (defaults to both)
      limit=N                     (max rows; default 12)
    """

    def get(self, request):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        qs = UserUsageSummary.objects.filter(user=user).order_by("-period_start")
        period_type = request.query_params.get("period_type")
        if period_type in ("daily", "monthly"):
            qs = qs.filter(period_type=period_type)
        try:
            limit = int(request.query_params.get("limit", 12))
            limit = max(1, min(limit, 100))
        except (TypeError, ValueError):
            limit = 12
        return Response(UserUsageSummarySerializer(qs[:limit], many=True).data)
