"""Candidate review routes under ``/api/v2/me/memory/`` and ``/api/v2/orgs/<org_id>/memory/``."""
from django.urls import path

from universal_memory.api.views import candidates as views

_ROUTES = (
    ("imports/<uuid:job_id>/candidates/", views.JobCandidatesView, "job-candidates"),
    ("imports/<uuid:job_id>/candidates/batch/", views.JobBatchView, "job-candidates-batch"),
    ("candidates/<uuid:candidate_id>/", views.CandidateDetailView, "candidate"),
    ("candidates/<uuid:candidate_id>/approve/", views.CandidateApproveView, "candidate-approve"),
    ("candidates/<uuid:candidate_id>/reject/", views.CandidateRejectView, "candidate-reject"),
    ("candidates/<uuid:candidate_id>/skip/", views.CandidateSkipView, "candidate-skip"),
    ("candidates/<uuid:candidate_id>/defer/", views.CandidateDeferView, "candidate-defer"),
)

urlpatterns = [
    route
    for suffix, view, name in _ROUTES
    for route in (
        path(f"me/memory/{suffix}", view.as_view(), name=f"um-me-{name}"),
        path(f"orgs/<int:org_id>/memory/{suffix}", view.as_view(), name=f"um-org-{name}"),
    )
]
