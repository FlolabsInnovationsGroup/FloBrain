"""Who is calling, and what they may do.

Bearer tokens go through the SDK's `TokenVerifier` hook. The tools only ever see a `Caller`, and the api store only
ever sees what `current_backend_token` returns. OAuth sign-in, which puts another verifier in front, is in `oauth/`.
"""

import hashlib
import hmac
import logging
import secrets
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from pydantic import Field
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from .config import ANONYMOUS_OWNER, TOKEN_PATTERN, TokenEntry
from .store.backend import BackendClient, BackendUnavailable, CredentialRefused, Identity
from .threads import run_in_thread

logger = logging.getLogger("flobrain_mcp")

READ_SCOPE = "memories:read"
WRITE_SCOPE = "memories:write"
READ_WRITE = (READ_SCOPE, WRITE_SCOPE)

GOOD_CREDENTIAL_SECONDS = 60.0
BAD_CREDENTIAL_SECONDS = 10.0
MAX_CACHED_CREDENTIALS = 4096


class ConnectionToken(AccessToken):
    """A gateway access token (OAuth), with the backend credential that its connection uses."""

    backend_token: str = Field(repr=False, exclude=True)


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


def current_backend_token(fallback: str | None = None) -> str | None:
    """The credential to send to the backend for the current HTTP request, or `fallback` when there is none (stdio).

    That is the memory access token of an OAuth connection, or else the bearer token the caller sent.
    """
    access = get_access_token()
    if isinstance(access, ConnectionToken):
        return access.backend_token
    return access.token if access else fallback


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


class _ExpiringCache:
    """Answers by credential hash, each kept for a fixed time; the oldest goes first when it is full."""

    def __init__(self, seconds: float, size: int, clock: Callable[[], float]) -> None:
        self._seconds, self._size, self._clock = seconds, size, clock
        self._entries: OrderedDict[bytes, tuple[float, Identity | None]] = OrderedDict()
        self._lock = threading.Lock()  # Entries are dropped from the threads that run the tools.

    def get(self, key: bytes) -> tuple[bool, Identity | None]:
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return False, None
            if self._clock() >= entry[0]:
                del self._entries[key]
                return False, None
            return True, entry[1]

    def put(self, key: bytes, identity: Identity | None) -> None:
        with self._lock:
            self._entries.pop(key, None)
            self._entries[key] = (self._clock() + self._seconds, identity)
            if len(self._entries) > self._size:
                self._entries.popitem(last=False)

    def drop(self, key: bytes) -> None:
        with self._lock:
            self._entries.pop(key, None)


class BackendTokenVerifier:
    """For the api store: asks the backend whose credential it is, and remembers the answer for a short time.

    Raises `BackendUnavailable` when the backend cannot tell, because a 401 would make the client throw away
    a good credential. `CredentialCheckMiddleware` turns that into a 503.
    """

    def __init__(
        self,
        backend: BackendClient,
        *,
        clock: Callable[[], float] = time.monotonic,
        max_entries: int = MAX_CACHED_CREDENTIALS,
    ) -> None:
        self._backend = backend
        # Two caches, so that a flood of made-up credentials cannot push out the good ones.
        self._good = _ExpiringCache(GOOD_CREDENTIAL_SECONDS, max_entries, clock)
        self._bad = _ExpiringCache(BAD_CREDENTIAL_SECONDS, max_entries, clock)

    async def verify_token(self, token: str) -> AccessToken | None:
        if not TOKEN_PATTERN.fullmatch(token):
            return None
        key = _digest(token)
        if self._bad.get(key)[0]:
            return None
        _, identity = self._good.get(key)
        if identity is None:
            try:
                identity = await run_in_thread(self._backend.whoami, token)
            except CredentialRefused:
                self._bad.put(key, None)
                return None
            self._good.put(key, identity)
        return _access(token, identity.user_id, READ_WRITE if identity.can_write else (READ_SCOPE,))

    def forget(self, token: str) -> None:
        """Ask the backend again the next time this credential is used."""
        self._good.drop(_digest(token))


class CredentialCheckMiddleware:
    """Answers 503 when the credential could not be checked because the backend gave no usable answer."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await self.app(scope, receive, send)
        except BackendUnavailable as error:
            logger.warning("a credential could not be checked: %s", error)
            body = {"error": "temporarily_unavailable", "error_description": str(error)}
            await JSONResponse(body, status_code=503, headers={"Retry-After": "5"})(scope, receive, send)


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
