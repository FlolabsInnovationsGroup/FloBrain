"""Buddy proposals under ``/api/v2/me/memory/`` and ``/api/v2/orgs/<org_id>/memory/``."""
from django.urls import path

from universal_memory.api.views.proposals import ProposalView

urlpatterns = [
    path("me/memory/proposals/", ProposalView.as_view(), name="um-me-proposals"),
    path("orgs/<int:org_id>/memory/proposals/", ProposalView.as_view(), name="um-org-proposals"),
]
