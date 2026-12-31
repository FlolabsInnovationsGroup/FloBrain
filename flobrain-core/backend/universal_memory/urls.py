"""Universal Memory routes, mounted under ``api/v2/`` by ``flobrain.urls``.

Each seat adds one ``path("", include("universal_memory.api.routes.<module>"))``
line to ``routes``. The app stays dark until ``UM_ENABLED`` is on (ADR-010).

The flag is read once, when this module is imported, so
``override_settings(UM_ENABLED=True)`` alone does not mount anything. API tests
use ``@override_settings(ROOT_URLCONF="universal_memory.urls_testing")``.
"""
from django.conf import settings
from django.urls import include, path

routes = [
    path("", include("universal_memory.api.routes.imports")),
    path("", include("universal_memory.api.routes.candidates")),
    path("", include("universal_memory.api.routes.spaces")),
    path("", include("universal_memory.api.routes.context")),
    path("", include("universal_memory.api.routes.proposals")),
]

urlpatterns = routes if settings.UM_ENABLED else []
