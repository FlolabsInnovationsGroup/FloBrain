"""Space routes under ``/api/v2/me/memory/`` and ``/api/v2/orgs/<org_id>/memory/``."""
from django.urls import path

from universal_memory.api.views.spaces import SpaceDetailView, SpaceListView

_ROUTES = (
    ("spaces/", SpaceListView, "spaces"),
    ("spaces/<uuid:category_id>/", SpaceDetailView, "space"),
)

urlpatterns = [
    route
    for suffix, view, name in _ROUTES
    for route in (
        path(f"me/memory/{suffix}", view.as_view(), name=f"um-me-{name}"),
        path(f"orgs/<int:org_id>/memory/{suffix}", view.as_view(), name=f"um-org-{name}"),
    )
]
