"""Import job endpoints (S1.3, ``03-CONTRACTS.md`` section 2.1). Same views for ``/me/`` and ``/orgs/<id>/``."""
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from flobrain.api_support import JWTUserRateThrottle, paginate
from universal_memory.api.envelope import error
from universal_memory.api.scope import UMContextMixin
from universal_memory.api.serializers.imports import CreateImportSerializer, ImportJobSerializer
from universal_memory.models import ImportJob
from universal_memory.services import authz, ingestion
from universal_memory.services.domain import InvalidClaim, MissingScope
from universal_memory.services.jobs import InvalidTransition

MAX_KEY_CHARS = 128  # ADR-006


def _invalid(errors=None, detail="Invalid request."):
    return error(status.HTTP_400_BAD_REQUEST, "validation_error", detail, errors)


class _ImportView(UMContextMixin, APIView):
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_write"

    def handle_exception(self, exc):
        if isinstance(exc, InvalidTransition):
            return error(status.HTTP_409_CONFLICT, exc.code, "This import job cannot do that in its current state.")
        if isinstance(exc, ingestion.IdempotencyConflict):
            return error(status.HTTP_409_CONFLICT, exc.code, "This Idempotency-Key was used with another request.")
        if isinstance(exc, MissingScope):
            return error(status.HTTP_403_FORBIDDEN, "forbidden", f"This needs {exc.scope}.")
        if isinstance(exc, InvalidClaim):
            return _invalid({"claim": exc.errors})
        return super().handle_exception(exc)

    @staticmethod
    def job(job, code=status.HTTP_200_OK):
        return Response(ImportJobSerializer(job).data, status=code)


class ImportCollectionView(_ImportView):
    required_scope = {"GET": authz.READ, "POST": authz.PROPOSE}

    def get(self, request, org_id=None):
        jobs = authz.jobs_qs(self.ctx).order_by("-created_at")
        state = request.query_params.get("state")
        if state:
            if state not in ImportJob.State.values:
                return _invalid({"state": ["Unknown state."]})
            jobs = jobs.filter(state=state)
        items, meta, failed = paginate(jobs, request)
        if failed is not None:
            return _invalid(detail="page and page_size must be integers.")
        return Response({"results": ImportJobSerializer(items, many=True).data, "pagination": meta})

    def post(self, request, org_id=None):
        key = request.headers.get("Idempotency-Key")
        if key is not None and not 0 < len(key) <= MAX_KEY_CHARS:
            return _invalid({"Idempotency-Key": [f"Must be 1 to {MAX_KEY_CHARS} characters."]})
        serializer = CreateImportSerializer(data=request.data)
        if not serializer.is_valid():
            return _invalid(serializer.errors)
        job, created = ingestion.create_import_job(self.ctx, serializer.validated_data, idempotency_key=key)
        return self.job(job, status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class ImportDetailView(_ImportView):
    required_scope = {"GET": authz.READ}

    def get(self, request, job_id, org_id=None):
        return self.job(ingestion.get_job(self.ctx, job_id))


class ImportRetryView(_ImportView):
    required_scope = {"POST": authz.PROPOSE}

    def post(self, request, job_id, org_id=None):
        return self.job(ingestion.retry_job(self.ctx, job_id), status.HTTP_202_ACCEPTED)


class ImportCancelView(_ImportView):
    required_scope = {"POST": authz.PROPOSE}

    def post(self, request, job_id, org_id=None):
        return self.job(ingestion.cancel_job(self.ctx, job_id))
