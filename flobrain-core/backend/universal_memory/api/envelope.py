"""The error envelope of every Universal Memory endpoint (ADR-008).

``{"detail": "<human message>", "code": "<slug>"}``, plus ``"errors"`` with the
field messages on a 400 ``validation_error``. The codes are listed in
``03-CONTRACTS.md`` section 1.1. Never put submitted content, memory values or
exception text in ``detail`` or ``errors``.
"""
from rest_framework import status as http_status
from rest_framework.response import Response

from flobrain.api_errors import AUTH_REQUIRED_DETAIL, error_response


def error(status: int, code: str, detail: str, errors: dict | None = None) -> Response:
    """An error response in the envelope; ``errors`` is included only when given."""
    response = error_response(detail, status, code=code)
    if errors is not None:
        response.data["errors"] = errors
    return response


def unauthorized() -> Response:
    """The shared 401 of ``flobrain.api_support``, with the ``code`` key added."""
    return error(
        http_status.HTTP_401_UNAUTHORIZED, "authentication_required", AUTH_REQUIRED_DETAIL
    )
