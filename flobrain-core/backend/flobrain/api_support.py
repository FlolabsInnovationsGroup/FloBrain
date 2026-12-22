"""
Shared plumbing for the V2 API views: authentication, throttling and paging.

The project authenticates with its own Bearer JWT (``users.views.
get_user_from_request``), not DRF's authentication classes, so DRF's
``request.user`` is always anonymous. The throttle here keys on the JWT user
instead, falling back to the client IP for unauthenticated requests.
"""
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle

from flobrain.api_errors import (  # noqa: F401  (re-exported for views)
    AUTH_REQUIRED_DETAIL,
    bad_request,
    conflict,
    error_response,
    not_found,
    server_error,
    validation_error,
)
from flobrain.api_errors import forbidden as _forbidden
from flobrain.api_errors import unauthorized as _unauthorized
from users.views import get_user_from_request


def authenticate(request):
    """Return the JWT user (cached on the request) or None."""
    cached = getattr(request, "_flobrain_user", None)
    if cached is not None:
        return cached
    user = get_user_from_request(request)
    if user is not None:
        request._flobrain_user = user
    return user


def unauthorized():
    return _unauthorized()


def forbidden(detail="You do not have permission to perform this action."):
    return _forbidden(detail)


class JWTUserRateThrottle(SimpleRateThrottle):
    """Per-user (or per-IP when anonymous) rate limit for write endpoints.

    Views set ``throttle_scope``; rates live in
    ``REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]``. Safe (read) methods are not
    throttled by this class.
    """

    scope_attr = "throttle_scope"
    default_scope = None

    def __init__(self):
        # Rate is resolved per view in allow_request.
        pass

    def allow_request(self, request, view):
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        self.scope = getattr(view, self.scope_attr, None) or self.default_scope
        if not self.scope:
            return True
        self.rate = self.get_rate()
        self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)

    def get_cache_key(self, request, view):
        user = authenticate(request)
        ident = f"user:{user.id}" if user else f"ip:{self.get_ident(request)}"
        return self.cache_format % {"scope": self.scope, "ident": ident}


class V2WriteThrottle(JWTUserRateThrottle):
    """For function-based views: always the "v2_write" scope."""

    default_scope = "v2_write"


class V2UploadThrottle(JWTUserRateThrottle):
    default_scope = "v2_upload"


def parse_bounded_int(raw, *, default, minimum, maximum):
    """Parse a query-string integer, clamped to [minimum, maximum].

    Returns ``None`` if ``raw`` is present but not an integer, so callers can
    answer 400 instead of silently guessing.
    """
    if raw in (None, ""):
        return default
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        return None
    return max(minimum, min(maximum, value))


def paginate(queryset, request, *, default_size=25, max_size=100):
    """Page a queryset with ``?page=&page_size=``.

    Returns ``(items, meta, error_response)``.
    """
    page = parse_bounded_int(
        request.query_params.get("page"), default=1, minimum=1, maximum=100000
    )
    size = parse_bounded_int(
        request.query_params.get("page_size"),
        default=default_size,
        minimum=1,
        maximum=max_size,
    )
    if page is None or size is None:
        return None, None, Response(
            {"detail": "page and page_size must be integers."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    total = queryset.count()
    start = (page - 1) * size
    items = list(queryset[start:start + size])
    meta = {
        "count": total,
        "page": page,
        "page_size": size,
        "total_pages": (total + size - 1) // size if total else 0,
        "has_next": start + size < total,
        "has_previous": page > 1,
    }
    return items, meta, None
