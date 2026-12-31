"""Candidate review endpoints (S1.5, ``03-CONTRACTS.md`` section 2.2). Same views for ``/me/`` and ``/orgs/<id>/``."""
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from flobrain.api_support import paginate
from universal_memory.api.envelope import error
from universal_memory.api.serializers.candidates import (
    ApproveSerializer,
    BatchSerializer,
    CandidateEditSerializer,
    CandidateSerializer,
    EmptySerializer,
    RejectSerializer,
)
from universal_memory.api.views.imports import _ImportView, _invalid
from universal_memory.models import MemoryCandidate
from universal_memory.services import authz, review
from universal_memory.services.domain import InvalidCandidateState, InvalidClaim


class _CandidateView(_ImportView):
    def handle_exception(self, exc):
        if isinstance(exc, (review.InvalidCandidateAction, InvalidCandidateState)):
            return error(status.HTTP_409_CONFLICT, "invalid_state_transition",
                         "This suggestion cannot do that in its current state.")
        if isinstance(exc, ValidationError):
            return _invalid(exc.detail)
        if isinstance(exc, InvalidClaim):
            return _invalid(exc.errors)
        return super().handle_exception(exc)

    def body(self, serializer_class):
        serializer = serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @staticmethod
    def candidate(candidate):
        return Response(CandidateSerializer(candidate).data)


class JobCandidatesView(_CandidateView):
    required_scope = {"GET": authz.READ}

    def get(self, request, job_id, org_id=None):
        rows = review.list_candidates(self.ctx, job_id)
        wanted = request.query_params.get("status")
        if wanted:
            if wanted not in MemoryCandidate.Status.values:
                return _invalid({"status": ["Unknown status."]})
            rows = rows.filter(status=wanted)
        items, meta, failed = paginate(rows, request)
        if failed is not None:
            return _invalid(detail="page and page_size must be integers.")
        return Response({"results": CandidateSerializer(items, many=True).data, "pagination": meta})


class CandidateDetailView(_CandidateView):
    required_scope = {"GET": authz.READ, "PATCH": authz.APPROVE}

    def get(self, request, candidate_id, org_id=None):
        return self.candidate(review.get_candidate(self.ctx, candidate_id))

    def patch(self, request, candidate_id, org_id=None):
        changes = self.body(CandidateEditSerializer)
        return self.candidate(review.edit(self.ctx, candidate_id, changes, actor_id=self.ctx.user_id))


class CandidateApproveView(_CandidateView):
    required_scope = {"POST": authz.APPROVE}

    def post(self, request, candidate_id, org_id=None):
        edits = self.body(ApproveSerializer).get("edits")
        candidate, result = review.approve(self.ctx, candidate_id, actor_id=self.ctx.user_id, edits=edits)
        return Response({"candidate": CandidateSerializer(candidate).data,
                         "memory_id": str(result.memory_id), "outcome": result.outcome})


class _DecisionView(_CandidateView):
    required_scope = {"POST": authz.APPROVE}
    action = ""
    serializer_class = EmptySerializer

    def post(self, request, candidate_id, org_id=None):
        reason = self.body(self.serializer_class).get("reason", "")
        return self.candidate(review.decide(self.ctx, candidate_id, self.action,
                                            actor_id=self.ctx.user_id, reason=reason))


class CandidateRejectView(_DecisionView):
    action, serializer_class = "reject", RejectSerializer


class CandidateSkipView(_DecisionView):
    action = "skip"


class CandidateDeferView(_DecisionView):
    action = "defer"


class JobBatchView(_CandidateView):
    required_scope = {"POST": authz.APPROVE}

    def post(self, request, job_id, org_id=None):
        decisions = self.body(BatchSerializer)["decisions"]
        return Response(review.batch(self.ctx, job_id, decisions, actor_id=self.ctx.user_id))
