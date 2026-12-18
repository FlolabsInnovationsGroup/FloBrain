"""Load-balancer health checks.

Answered by the first middleware, before ALLOWED_HOSTS validation, the HTTPS
redirect and CORS: an ALB probe uses the task's private IP as its Host header
and plain HTTP, so routing it through the normal stack would return 400 or 301.

- GET /healthz/  liveness: the process is serving requests. Touches nothing
  else, so a database or Redis outage does not make ECS restart every task.
- GET /readyz/   readiness: also runs ``SELECT 1`` against the database.

Neither response says anything about the deployment beyond "ok"/"unavailable".
"""

import logging

from django.db import connection
from django.http import JsonResponse

logger = logging.getLogger(__name__)

LIVENESS_PATH = "/healthz/"
READINESS_PATH = "/readyz/"


def _database_ok() -> bool:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return True
    except Exception:  # any driver error means "not ready"
        logger.warning("Readiness check: database unavailable", exc_info=True)
        return False


def _response(ok: bool) -> JsonResponse:
    response = JsonResponse({"status": "ok" if ok else "unavailable"}, status=200 if ok else 503)
    response["Cache-Control"] = "no-store"
    return response


class HealthCheckMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method in ("GET", "HEAD"):
            if request.path == LIVENESS_PATH:
                return _response(True)
            if request.path == READINESS_PATH:
                return _response(_database_ok())
        return self.get_response(request)
