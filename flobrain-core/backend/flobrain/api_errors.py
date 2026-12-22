"""
The one JSON error format for the FloBrain HTTP API (DRF's native shape).

- Non-field errors (401/403/404/409/429/5xx, business rules):
  ``{"detail": "<human message>"}``, optionally with ``"code": "<slug>"``
  where a client needs to branch on it.
- Validation errors (400, or 422 where already used): the serializer's
  errors as-is, ``{"field": ["msg", ...], "non_field_errors": [...]}``.
- Never put exception text in a response: log it and return a generic
  ``detail``.

This module imports nothing from the apps, so any view (including
``users.views``, which ``flobrain.api_support`` itself imports) can use it.
"""
from rest_framework import status
from rest_framework.response import Response

AUTH_REQUIRED_DETAIL = "Authentication required. Valid Bearer token required."


def error_response(detail, status_code, code=None):
    """``{"detail": detail}`` (plus ``code`` if given) with ``status_code``."""
    body = {"detail": detail}
    if code:
        body["code"] = code
    return Response(body, status=status_code)


def unauthorized(detail=AUTH_REQUIRED_DETAIL):
    return error_response(detail, status.HTTP_401_UNAUTHORIZED)


def forbidden(detail="You do not have permission to perform this action."):
    return error_response(detail, status.HTTP_403_FORBIDDEN)


def not_found(detail="Not found."):
    return error_response(detail, status.HTTP_404_NOT_FOUND)


def conflict(detail, code=None):
    return error_response(detail, status.HTTP_409_CONFLICT, code=code)


def bad_request(detail, code=None):
    """A 400 that is not tied to a field (e.g. a business rule)."""
    return error_response(detail, status.HTTP_400_BAD_REQUEST, code=code)


def validation_error(errors, status_code=status.HTTP_400_BAD_REQUEST):
    """Field errors as-is: ``{"field": ["msg"], "non_field_errors": [...]}``.

    ``errors`` may be a serializer's ``.errors`` or a plain dict; bare string
    values are wrapped in a list so every field maps to a list of messages.
    """
    body = {
        field: (messages if isinstance(messages, (list, dict)) else [messages])
        for field, messages in dict(errors).items()
    }
    return Response(body, status=status_code)


def server_error(detail="Something went wrong. Please try again later."):
    return error_response(detail, status.HTTP_500_INTERNAL_SERVER_ERROR)
