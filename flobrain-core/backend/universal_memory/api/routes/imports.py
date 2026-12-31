"""Import job routes under ``/api/v2/me/memory/`` and ``/api/v2/orgs/<org_id>/memory/``."""
from django.urls import path

from universal_memory.api.views.imports import (
    ImportCancelView,
    ImportCollectionView,
    ImportDetailView,
    ImportRetryView,
)

_ROUTES = (
    ("imports/", ImportCollectionView, "imports"),
    ("imports/<uuid:job_id>/", ImportDetailView, "import-detail"),
    ("imports/<uuid:job_id>/retry/", ImportRetryView, "import-retry"),
    ("imports/<uuid:job_id>/cancel/", ImportCancelView, "import-cancel"),
)

urlpatterns = [
    route
    for suffix, view, name in _ROUTES
    for route in (
        path(f"me/memory/{suffix}", view.as_view(), name=f"um-me-{name}"),
        path(f"orgs/<int:org_id>/memory/{suffix}", view.as_view(), name=f"um-org-{name}"),
    )
]
