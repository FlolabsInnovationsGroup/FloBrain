"""
The current HTTP request, so signal receivers can tell *who* made a change
(the JWT user), not just what changed. Uses contextvars, so it is safe under
ASGI and threads.
"""
from contextvars import ContextVar

_current_request = ContextVar("activity_current_request", default=None)


class ActivityRequestMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = _current_request.set(request)
        try:
            return self.get_response(request)
        finally:
            _current_request.reset(token)


def current_user():
    """The JWT user of the current request, or None (Celery, shell, admin)."""
    request = _current_request.get()
    if request is None:
        return None
    from flobrain.api_support import authenticate

    try:
        return authenticate(request)
    except Exception:
        return None
