"""Who is calling, and what they may do.

Bearer tokens go through the SDK's `TokenVerifier` hook. To move to OAuth, replace the verifier and fill in
`AuthSettings.resource_server_url`; the tools only ever see a `Caller`.
"""

import hashlib
import hmac
import secrets
from collections.abc import Iterable
from dataclasses import dataclass, field

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from starlette.types import ASGIApp, Receive, Scope, Send

from .config import ANONYMOUS_OWNER, TOKEN_PATTERN, TokenEntry

READ_SCOPE = "memories:read"
WRITE_SCOPE = "memories:write"
READ_WRITE = (READ_SCOPE, WRITE_SCOPE)


@dataclass(frozen=True)
class Caller:
    owner: str
    scopes: tuple[str, ...] = READ_WRITE
    token: str | None = field(default=None, repr=False)


def current_caller(local_caller: Caller | None = None) -> Caller | None:
    """The caller of the current HTTP request, or `local_caller` when there is none (stdio, in-process tests)."""
    access = get_access_token()
    if access is None or access.subject is None:
        return local_caller
    return Caller(access.subject, tuple(access.scopes), access.token)


def _digest(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8", "surrogateescape")).digest()


def _access(token: str, owner: str, scopes: Iterable[str]) -> AccessToken:
    return AccessToken(token=token, client_id=owner, subject=owner, scopes=list(scopes))


class StaticTokenVerifier:
    """Checks tokens against the configured list, in constant time."""

    def __init__(self, entries: Iterable[TokenEntry], anonymous_token: str | None = None) -> None:
        self._known = [
            (_digest(e.token), e.owner, (READ_SCOPE,) if e.read_only else READ_WRITE) for e in entries
        ]
        if anonymous_token is not None:
            self._known.append((_digest(anonymous_token), ANONYMOUS_OWNER, READ_WRITE))

    async def verify_token(self, token: str) -> AccessToken | None:
        presented = _digest(token)
        match = None
        # No early exit: the time taken must not depend on which entry matched.
        for digest, owner, scopes in self._known:
            if hmac.compare_digest(digest, presented):
                match = (owner, scopes)
        return _access(token, *match) if match else None


class ForwardingTokenVerifier:
    """For the api store: any well-formed token is let through, and the backend decides whose it is.

    The owner is only a label for logs, made from a one-way hash.
    """

    async def verify_token(self, token: str) -> AccessToken | None:
        if not TOKEN_PATTERN.fullmatch(token):
            return None
        return _access(token, f"api:{_digest(token).hex()[:8]}", READ_WRITE)


class AnonymousAccessMiddleware:
    """Lets requests without an Authorization header in as the fixed anonymous owner.

    It adds a secret, per-process token that the verifier maps to that owner, so such a request takes
    the same path as any other. A request that sends a wrong token is left alone and gets its 401.
    """

    def __init__(self, app: ASGIApp, anonymous_token: str) -> None:
        self.app = app
        self._header = (b"authorization", f"Bearer {anonymous_token}".encode())

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and all(name.lower() != b"authorization" for name, _ in scope["headers"]):
            scope = {**scope, "headers": [*scope["headers"], self._header]}
        await self.app(scope, receive, send)


def new_anonymous_token() -> str:
    return secrets.token_urlsafe(32)
