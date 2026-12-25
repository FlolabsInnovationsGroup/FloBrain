"""URLconf for tests: the Universal Memory routes, whatever ``UM_ENABLED`` says.

Use with ``@override_settings(ROOT_URLCONF="universal_memory.urls_testing")``.
Never referenced by the running application.
"""
from django.urls import include, path

from universal_memory.urls import routes

urlpatterns = [path("api/v2/", include(routes))]
