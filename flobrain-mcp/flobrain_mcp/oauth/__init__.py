"""OAuth 2.1 sign-in for clients that cannot be given a token by hand, such as ChatGPT.

The gateway is its own authorization server. The SDK's handlers serve the protocol; this package stores the state,
shows the sign-in page, and gives every connection its own memory access token at the backend.
"""

import base64
from dataclasses import dataclass

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from mcp.server.auth.routes import create_auth_routes
from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from starlette.routing import Route

from ..auth import READ_WRITE, BackendTokenVerifier
from ..config import Settings
from ..store.backend import BackendClient
from .page import SignInPage
from .provider import AddressLimitMiddleware, GatewayOAuthProvider, GatewayTokenVerifier
from .store import OAuthStore

__all__ = ["AddressLimitMiddleware", "OAuth", "build_oauth"]


@dataclass(frozen=True)
class OAuth:
    provider: GatewayOAuthProvider
    verifier: GatewayTokenVerifier
    settings: AuthSettings
    routes: list[Route]


def build_oauth(
    settings: Settings, backend: BackendClient, backend_verifier: BackendTokenVerifier, mcp_path: str
) -> OAuth:
    """`settings` must have passed `check_http`."""
    assert settings.public_url and settings.secret_key
    resource = settings.public_url + mcp_path
    fernet = Fernet(base64.urlsafe_b64encode(_derive(settings.secret_key, b"flobrain-mcp stored tokens")))
    provider = GatewayOAuthProvider(
        OAuthStore(settings.data_dir, fernet),
        backend,
        backend_verifier,
        public_url=settings.public_url,
        resource=resource,
        access_ttl=settings.access_ttl,
        refresh_ttl=settings.refresh_ttl,
    )
    # `AuthSettings` covers the /mcp side: the 401 challenge, the resource metadata and the audience check.
    auth = AuthSettings(
        issuer_url=settings.public_url,
        resource_server_url=resource,
        scopes_supported=list(READ_WRITE),
        validate_token_resource=True,
    )
    # The server gets our token verifier, which also accepts FloBrain credentials. MCPServer does not take a
    # provider next to a verifier, so the SDK's authorization server routes are added here.
    routes = create_auth_routes(
        provider,
        issuer_url=auth.issuer_url,
        client_registration_options=ClientRegistrationOptions(
            enabled=True, valid_scopes=list(READ_WRITE), default_scopes=list(READ_WRITE)
        ),
        revocation_options=RevocationOptions(enabled=True),
    )
    page = SignInPage(provider, _derive(settings.secret_key, b"flobrain-mcp sign-in form"), settings.public_url)
    return OAuth(provider, GatewayTokenVerifier(provider, backend_verifier), auth, [*routes, page.route()])


def _derive(secret: str, purpose: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=purpose).derive(secret.encode())
