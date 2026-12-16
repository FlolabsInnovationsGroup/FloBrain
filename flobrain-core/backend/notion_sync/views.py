"""
Admin-only endpoints to check and trigger the Notion sync.

GET  /api/integrations/notion/status/
POST /api/integrations/notion/sync/   body: {"full": bool}
"""
import logging

from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from flobrain.api_support import JWTUserRateThrottle
from users.permissions import IsAdmin

from .client import is_configured
from .models import (
    NotionMasterclass,
    NotionMasterclassTeam,
    NotionMember,
    NotionSyncState,
    NotionTask,
    NotionTeam,
)

logger = logging.getLogger(__name__)


class NotionStatusView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        sources = [
            {
                "source": s.source,
                "last_started_at": s.last_started_at,
                "last_success_at": s.last_success_at,
                "last_full_sync_at": s.last_full_sync_at,
                "last_count": s.last_count,
                "last_error": s.last_error,
            }
            for s in NotionSyncState.objects.order_by("source")
        ]
        return Response({
            "enabled": is_configured(),
            "sources": sources,
            "counts": {
                "teams": NotionTeam.objects.count(),
                "members": NotionMember.objects.count(),
                "members_linked_to_users": NotionMember.objects.exclude(user=None).count(),
                "tasks": NotionTask.objects.count(),
                "masterclasses": NotionMasterclass.objects.filter(archived=False).count(),
                "masterclasses_archived": NotionMasterclass.objects.filter(archived=True).count(),
                "masterclass_team_links": NotionMasterclassTeam.objects.count(),
            },
            # Only whether the data source is set, never the ID itself: an
            # unset ID is why /masterclass would stay empty.
            "masterclasses_configured": bool(
                getattr(settings, "NOTION_MASTERCLASSES_DATA_SOURCE_ID", "")
            ),
        })


class NotionSyncTriggerView(APIView):
    permission_classes = [IsAdmin]
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_admin"

    def post(self, request):
        if not is_configured():
            return Response(
                {"detail": "Notion integration is not configured (NOTION_API_TOKEN)."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        full = request.data.get("full", False) if hasattr(request.data, "get") else False
        if not isinstance(full, bool):
            return Response({"full": ["Must be a boolean."]}, status=status.HTTP_400_BAD_REQUEST)

        from .tasks import sync_notion

        try:
            sync_notion.delay(full)
        except Exception:
            logger.exception("Could not queue the Notion sync")
            return Response(
                {"detail": "The sync could not be queued. Try again later."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({"detail": "Notion sync queued.", "full": full}, status=status.HTTP_202_ACCEPTED)
