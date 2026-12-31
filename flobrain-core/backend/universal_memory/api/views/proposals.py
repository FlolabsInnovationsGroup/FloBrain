"""``POST {p}/proposals/``: a buddy suggests memories; each one waits for the user's review (R11)."""
import uuid

from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from flobrain.api_support import JWTUserRateThrottle
from universal_memory.api.envelope import error, unauthorized
from universal_memory.api.scope import authz_error_response
from universal_memory.api.serializers.proposals import ProposalSerializer, checked_claim
from universal_memory.api.views.context import buddy_caller
from universal_memory.api.views.imports import MAX_KEY_CHARS, _invalid
from universal_memory.services import authz, ingestion, proposals


class ProposalView(APIView):
    authentication_classes = ()
    permission_classes = ()
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_write"

    def post(self, request, org_id=None):
        caller = buddy_caller(request)
        if caller is None:
            return unauthorized()
        user, buddy_id = caller
        key = request.headers.get("Idempotency-Key") or None
        if key is not None and len(key) > MAX_KEY_CHARS:
            return _invalid({"Idempotency-Key": ["Too long."]})
        body = ProposalSerializer(data=request.data)
        if not body.is_valid():
            return _invalid(body.errors)
        ctx = authz.resolve_buddy(user, buddy_id, org_id=org_id, purpose=body.validated_data["purpose"],
                                  request_id=str(uuid.uuid4()))
        claims = [checked_claim(item, buddy_id) for item in body.validated_data["candidates"]]
        job, counts, _ = proposals.propose(ctx, claims, purpose=body.validated_data["purpose"],
                                           idempotency_key=key)
        return Response({"job_id": str(job.id), "counts": counts}, status=status.HTTP_202_ACCEPTED)

    def handle_exception(self, exc):
        if isinstance(exc, authz.AuthzError):
            return authz_error_response(exc)
        if isinstance(exc, ingestion.IdempotencyConflict):
            return error(status.HTTP_409_CONFLICT, exc.code, "This Idempotency-Key was used with another request.")
        if isinstance(exc, serializers.ValidationError):
            return _invalid(exc.detail)
        return super().handle_exception(exc)
