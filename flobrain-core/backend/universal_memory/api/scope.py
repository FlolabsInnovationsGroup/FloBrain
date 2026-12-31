"""The ``AuthContext`` of an API request (04-INTERFACES.md section 3). Owner seat: M2; wired by M3.

Who is asking comes from the Bearer JWT and the URL only, never from the request body.
"""
from __future__ import annotations

from rest_framework.response import Response

from flobrain.api_support import authenticate
from universal_memory.api.envelope import error, unauthorized
from universal_memory.services.authz import (
    AuthContext,
    AuthzError,
    NotAuthenticated,
    NotFound,
    require_scope,
    resolve_org_space,
    resolve_personal_space,
)


def resolve_from_request(request, *, org_id: int | None = None, purpose: str = "") -> AuthContext:
    user = authenticate(request)
    if user is None:
        raise NotAuthenticated("Authentication required.")
    if org_id is None:
        return resolve_personal_space(user, purpose=purpose)
    return resolve_org_space(user, org_id, purpose=purpose)


def authz_error_response(exc: AuthzError) -> Response:
    """401, 404 or 403 in the envelope. The messages are fixed text, never content."""
    if isinstance(exc, NotAuthenticated):
        return unauthorized()
    if isinstance(exc, NotFound):
        return error(404, "not_found", "Not found.")
    return error(exc.status, exc.code, str(exc))


class UMContextMixin:
    """Put before ``APIView``: sets ``self.ctx`` before the handler runs.

    ``required_scope`` is one scope, or a dict of HTTP method to scope; a method
    missing from the dict is refused. ``org_id`` comes from the URL kwargs.
    Only the FloBrain JWT counts: DRF's session and basic logins are switched off.
    """

    authentication_classes = ()
    permission_classes = ()
    required_scope: str | dict[str, str] | None = None
    ctx: AuthContext | None = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.ctx = resolve_from_request(request, org_id=kwargs.get("org_id"))
        scope = self.required_scope
        if isinstance(scope, dict):
            if request.method not in scope:
                raise NotFound("Not found.")
            scope = scope[request.method]
        if scope:
            require_scope(self.ctx, scope)

    def handle_exception(self, exc):
        if isinstance(exc, AuthzError):
            return authz_error_response(exc)
        return super().handle_exception(exc)
