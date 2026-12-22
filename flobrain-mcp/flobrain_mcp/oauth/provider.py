"""The OAuth 2.1 authorization server, on top of the SDK's handlers, and the check of the tokens it issues."""

import ipaddress
import logging
import re
import time
from collections.abc import Callable

from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    OAuthAuthorizationServerProvider,
    RefreshToken,
    RegistrationError,
    TokenError,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from pydantic import AnyUrl
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from ..auth import READ_SCOPE, READ_WRITE, BackendTokenVerifier, ConnectionToken
from ..limits import RateLimiter
from ..store import StoreError
from ..store.backend import BackendClient, Session
from ..threads import run_in_thread
from .store import ACCESS, BACKEND_TOKEN_DAYS, CODE, REFRESH, Credential, Grant, OAuthStore, SignInRequest

logger = logging.getLogger("flobrain_mcp")

LOGIN_PATH = "/oauth/login"
MAX_CLIENT_BYTES = 16 * 1024
MAX_STATE_CHARS = 8192
MAX_LABEL_CHARS = 100
_CHALLENGE = re.compile(r"[A-Za-z0-9_-]{43}")  # An S256 code challenge.
_LOOPBACK = ("localhost", "127.0.0.1", "[::1]")
# Desktop apps may use a scheme of their own. Only known ones and those with a dot (com.example.app, RFC 8252)
# are accepted, because other schemes can start unrelated programs on the user's computer.
_APP_SCHEMES = frozenset({"claude", "cursor", "vscode", "vscode-insiders", "windsurf"})


class GatewayCode(AuthorizationCode):
    grant_id: str


class GatewayRefreshToken(RefreshToken):
    grant_id: str


class GatewayAccessToken(AccessToken):
    grant_id: str


def client_label(client: OAuthClientInformationFull, limit: int = MAX_LABEL_CHARS) -> str:
    """The client's name for itself, without markup, line breaks or invisible characters."""
    name = "".join(c for c in client.client_name or "" if c.isprintable() and c not in "<>&")
    return " ".join(name.split())[:limit].strip() or "MCP client"


def _check_redirect_uri(uri: AnyUrl) -> None:
    scheme, host = uri.scheme, uri.host
    if scheme == "https":
        allowed = bool(host)
    elif scheme == "http":
        allowed = host in _LOOPBACK
    else:
        allowed = scheme in _APP_SCHEMES or "." in scheme
    if not allowed or uri.fragment is not None or uri.username or uri.password:
        raise RegistrationError(
            "invalid_redirect_uri",
            "redirect_uris must use https, http on localhost, or an app scheme such as com.example.app, "
            "without a fragment or a user name",
        )


class GatewayOAuthProvider(OAuthAuthorizationServerProvider[GatewayCode, GatewayRefreshToken, GatewayAccessToken]):
    """Issues tokens for this gateway only. Each grant holds a memory access token of its own at the backend."""

    def __init__(
        self,
        store: OAuthStore,
        backend: BackendClient,
        backend_verifier: BackendTokenVerifier,
        *,
        public_url: str,
        resource: str,
        access_ttl: int,
        refresh_ttl: int,
    ) -> None:
        self.store = store
        self.resource = resource
        self._backend = backend
        self._backend_verifier = backend_verifier
        self._public_url = public_url
        self._access_ttl, self._refresh_ttl = access_ttl, refresh_ttl

    # Clients

    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        return await run_in_thread(self.store.client, client_id)

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        for uri in client_info.redirect_uris or []:
            _check_redirect_uri(uri)
        if len(client_info.model_dump_json().encode()) > MAX_CLIENT_BYTES:
            raise RegistrationError("invalid_client_metadata", "The client metadata is too large")
        await run_in_thread(self.store.add_client, client_info)

    # Authorization

    async def authorize(self, client: OAuthClientInformationFull, params: AuthorizationParams) -> str:
        # Clients made before resource indicators leave it out. There is only one resource here to mean.
        if params.resource is not None and params.resource.removesuffix("/") != self.resource:
            raise AuthorizeError("invalid_target", f"resource must be {self.resource}")
        if not _CHALLENGE.fullmatch(params.code_challenge):
            raise AuthorizeError("invalid_request", "code_challenge must be an S256 challenge")
        if len(params.state or "") > MAX_STATE_CHARS:
            raise AuthorizeError("invalid_request", "state is too long")
        id = await run_in_thread(self.store.add_request, client.client_id, params)
        return f"{self._public_url}{LOGIN_PATH}?request={id}"

    def connect(self, request_id: str, request: SignInRequest, email: str, password: str, can_write: bool) -> str | None:
        """Sign the user in at the backend and create the grant. Returns the authorization code.

        None if the sign-in request was used or expired meanwhile. Raises a `StoreError`: `CredentialRefused` for
        a wrong email or password. Blocks, so call it from a worker thread.
        """
        session = self._backend.sign_in(email, password)
        for id in self.store.leftover_tokens(session.user_id):
            self._delete_with_session(session, id)
        minted = self._backend.create_access_token(
            session.jwt, client_label(request.client), can_write, BACKEND_TOKEN_DAYS
        )
        scopes = READ_WRITE if can_write else (READ_SCOPE,)
        try:
            code = self.store.add_grant(request_id, session.user_id, scopes, self.resource, minted)
        except Exception:
            self._delete_with_session(session, minted.id)
            raise
        if code is None:
            self._delete_with_session(session, minted.id)
        else:
            logger.info("oauth: connected client=%s owner=%s write=%s", request.client.client_id, session.user_id, can_write)
        return code

    def _delete_with_session(self, session: Session, backend_token_id: str) -> None:
        try:
            if self._backend.delete_access_token(session.jwt, backend_token_id):
                self.store.forget_leftover(backend_token_id)
        except StoreError as error:
            logger.warning("oauth: a memory access token could not be deleted: %s", error)

    async def load_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: str
    ) -> GatewayCode | None:
        found = await self._load(client, CODE, authorization_code)
        if found is None or found.params is None:
            return None
        return GatewayCode(
            code=authorization_code,
            scopes=list(found.scopes),
            expires_at=found.expires_at,
            client_id=found.grant.client_id,
            code_challenge=found.params.code_challenge,
            redirect_uri=found.params.redirect_uri,
            redirect_uri_provided_explicitly=found.params.redirect_uri_provided_explicitly,
            resource=found.grant.resource,
            subject=found.grant.user_id,
            grant_id=found.grant.id,
        )

    async def _load(self, client: OAuthClientInformationFull, kind: str, secret: str) -> Credential | None:
        """A code or refresh token of this client. A second use means it was stolen, so it ends the grant."""
        found = await run_in_thread(self.store.find, kind, secret)
        if found is None or found.grant.client_id != client.client_id:
            return None
        if found.used:
            logger.warning("oauth: a used code or refresh token came back, client=%s", client.client_id)
            await self.end_grant(found.grant)
            return None
        return found

    async def exchange_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: GatewayCode
    ) -> OAuthToken:
        return await self._exchange(client, CODE, authorization_code.code, authorization_code.scopes)

    async def load_refresh_token(
        self, client: OAuthClientInformationFull, refresh_token: str
    ) -> GatewayRefreshToken | None:
        found = await self._load(client, REFRESH, refresh_token)
        if found is None:
            return None
        return GatewayRefreshToken(
            token=refresh_token,
            client_id=found.grant.client_id,
            scopes=list(found.scopes),
            expires_at=int(found.expires_at),
            resource=found.grant.resource,
            subject=found.grant.user_id,
            grant_id=found.grant.id,
        )

    async def exchange_refresh_token(
        self, client: OAuthClientInformationFull, refresh_token: GatewayRefreshToken, scopes: list[str]
    ) -> OAuthToken:
        return await self._exchange(client, REFRESH, refresh_token.token, scopes)

    async def _exchange(
        self, client: OAuthClientInformationFull, kind: str, secret: str, scopes: list[str]
    ) -> OAuthToken:
        refresh_ttl = self._refresh_ttl if "refresh_token" in client.grant_types else None
        issued = await run_in_thread(
            self.store.exchange, kind, secret, tuple(scopes), self._access_ttl, refresh_ttl
        )
        if issued is None:
            # Another request used it after it was loaded: the same as a second use.
            await self._load(client, kind, secret)
            raise TokenError("invalid_grant", "The code or refresh token was already used")
        return OAuthToken(
            access_token=issued.access,
            expires_in=self._access_ttl,
            scope=" ".join(scopes),
            refresh_token=issued.refresh,
        )

    # Access tokens

    async def load_access_token(self, token: str) -> GatewayAccessToken | None:
        """The token as this server issued it. `GatewayTokenVerifier` also asks the backend."""
        found = await self.find_access_token(token)
        if found is None:
            return None
        return GatewayAccessToken(
            token=token,
            client_id=found.grant.client_id,
            scopes=list(found.scopes),
            expires_at=int(found.expires_at),
            resource=found.grant.resource,
            subject=found.grant.user_id,
            grant_id=found.grant.id,
        )

    async def find_access_token(self, token: str) -> Credential | None:
        if not token.startswith(ACCESS):
            return None
        return await run_in_thread(self.store.find, ACCESS, token)

    async def revoke_token(self, token: GatewayAccessToken | GatewayRefreshToken) -> None:
        kind = ACCESS if isinstance(token, GatewayAccessToken) else REFRESH
        found = await run_in_thread(self.store.find, kind, token.token)
        if found is not None:
            await self.end_grant(found.grant)

    async def end_grant(self, grant: Grant) -> None:
        """End a connection. The backend token is deleted too if possible, or else at the user's next sign-in."""

        def end() -> None:
            if not self.store.end_grant(grant.id):
                return
            self._backend_verifier.forget(grant.backend_token.token)
            logger.info("oauth: connection ended client=%s owner=%s", grant.client_id, grant.user_id)
            try:
                deleted = self._backend.delete_access_token(grant.backend_token.token)
            except StoreError:
                deleted = False
            if deleted:
                self.store.forget_leftover(grant.backend_token.id)

        await run_in_thread(end)


class GatewayTokenVerifier:
    """Accepts this server's access tokens, and FloBrain credentials (`fbm_...` or a user JWT) sent directly."""

    def __init__(self, provider: GatewayOAuthProvider, backend_verifier: BackendTokenVerifier) -> None:
        self._provider = provider
        self._backend_verifier = backend_verifier

    async def verify_token(self, token: str) -> AccessToken | None:
        resource = self._provider.resource
        if token.startswith((CODE, REFRESH)):  # Secrets of this server that open nothing here. Not sent on.
            return None
        if not token.startswith(ACCESS):
            direct = await self._backend_verifier.verify_token(token)
            return direct.model_copy(update={"resource": resource}) if direct else None

        found = await self._provider.find_access_token(token)
        if found is None:
            return None
        grant = found.grant
        identity = await self._backend_verifier.verify_token(grant.backend_token.token)
        if identity is None:  # Revoked in FloBrain. Without the grant the client gets a 401 and signs in again.
            await self._provider.end_grant(grant)
            return None
        return ConnectionToken(
            token=token,
            client_id=grant.client_id,
            subject=identity.subject,
            scopes=[scope for scope in found.scopes if scope in identity.scopes],
            expires_at=int(found.expires_at),
            resource=grant.resource,
            backend_token=grant.backend_token.token,
        )


def address_key(host: str | None) -> str:
    """What to count requests by: the address, or the /64 network for IPv6, which one user has all of."""
    try:
        address = ipaddress.ip_address((host or "").partition("%")[0])
    except ValueError:
        return host or "unknown"
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped:
            return str(address.ipv4_mapped)
        return str(ipaddress.ip_network((address, 64), strict=False))
    return str(address)


class AddressLimitMiddleware:
    """Limits how often one address may call the OAuth endpoints."""

    def __init__(
        self, app: ASGIApp, *, register_limit: int, token_limit: int, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.app = app
        self._limiters = {
            "/register": RateLimiter(register_limit, clock, window=3600),
            "/authorize": RateLimiter(60, clock),
            "/token": RateLimiter(token_limit, clock),
            "/revoke": RateLimiter(token_limit, clock),
        }

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        limiter = self._limiters.get(scope["path"]) if scope["type"] == "http" else None
        if limiter is not None and scope["method"] != "OPTIONS":
            client = scope.get("client")
            if wait := limiter.check(address_key(client[0] if client else None)):
                body = {"error": "temporarily_unavailable", "error_description": "Too many requests. Try again later."}
                headers = {"Retry-After": str(wait), "Cache-Control": "no-store", "Access-Control-Allow-Origin": "*"}
                await JSONResponse(body, status_code=429, headers=headers)(scope, receive, send)
                return
        await self.app(scope, receive, send)

