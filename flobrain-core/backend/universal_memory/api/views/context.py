"""``POST /api/v2/memory/context/``: buddies read memory through the gateway (10-RETRIEVAL-PLAN.md section 7).

Auth: the platform call token does not exist yet (NEEDS BUDDY PLATFORM OWNER). Until then the user's Bearer JWT
plus ``X-Buddy-Id`` is accepted only when ``DEBUG`` is true; otherwise every call is 401.
"""
import re
import uuid

from django.conf import settings
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from flobrain.api_support import JWTUserRateThrottle, authenticate
from universal_memory.api.envelope import error, unauthorized
from universal_memory.api.scope import authz_error_response
from universal_memory.api.serializers.context import ContextRequestSerializer
from universal_memory.api.views.imports import _invalid
from universal_memory.retrieval.budget import ModelInfo
from universal_memory.services import authz, gateway

_BUDDY_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")


def buddy_caller(request):
    """``(user, buddy_id)``, or None. Debug-only until the buddy registry issues call tokens."""
    user, buddy_id = authenticate(request), request.headers.get("X-Buddy-Id", "")
    if user is None or not settings.DEBUG or not _BUDDY_ID.fullmatch(buddy_id):
        return None
    return user, buddy_id


class ContextView(APIView):
    authentication_classes = ()
    permission_classes = ()
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_write"

    def post(self, request):
        caller = buddy_caller(request)
        if caller is None:
            return unauthorized()
        user, buddy_id = caller
        body = ContextRequestSerializer(data=request.data)
        if not body.is_valid():
            return _invalid(body.errors)
        data = body.validated_data
        request_id = str(uuid.uuid4())
        ctx = authz.resolve_buddy(user, buddy_id, org_id=data.get("org_id"), purpose=data["purpose"],
                                  request_id=request_id)
        package = gateway.request_context(ctx, data["query"], ModelInfo(data["model"]),
                                          ceiling_tokens=data.get("ceiling_tokens"))
        return Response({"request_id": package.request_id, "items": list(package.items),
                         "omitted": package.omitted, "token_estimate": package.token_estimate,
                         "disclosure_id": package.disclosure_id})

    def handle_exception(self, exc):
        if isinstance(exc, authz.AuthzError):
            return authz_error_response(exc)
        if isinstance(exc, gateway.SearchUnavailable):
            return error(exc.status, exc.code, "Memory search is not available.")
        if isinstance(exc, serializers.ValidationError):
            return _invalid(exc.detail)
        return super().handle_exception(exc)
