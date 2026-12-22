"""The sign-in page: `GET` and `POST /oauth/login`."""

import base64
import hashlib
import hmac
import logging
import time
from collections.abc import Callable
from html import escape
from urllib.parse import urlsplit

from mcp.server.auth.provider import construct_redirect_uri
from mcp.server.transport_security import RequestBodyLimitMiddleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.routing import Route, request_response

from ..auth import WRITE_SCOPE
from ..limits import RateLimiter
from ..store import StoreError
from ..store.backend import CredentialRefused, TokenLimitReached
from ..threads import run_in_thread
from .provider import LOGIN_PATH, GatewayOAuthProvider, address_key, client_label
from .store import SignInRequest

logger = logging.getLogger("flobrain_mcp")

MAX_FORM_BYTES = 16 * 1024
MAX_EMAIL_CHARS = 254
MAX_PASSWORD_CHARS = 1024
ATTEMPT_WINDOW_SECONDS = 300
ATTEMPTS_PER_ADDRESS = 10
ATTEMPTS_PER_EMAIL = 5

WRONG_CREDENTIALS = "The email or password is not correct."
UNAVAILABLE = "FloBrain could not sign you in right now. Try again in a moment."
TOO_MANY = "Too many attempts. Wait a few minutes, then try again."
EXPIRED = "This sign-in link has expired or was already used. Go back to your assistant and connect FloBrain again."
BAD_FORM = "This form could not be checked. Go back to your assistant and connect FloBrain again."

_STYLE = """
:root{color-scheme:light dark;--bg:#f5f4f7;--card:#fff;--text:#1f1a24;--muted:#625a6b;--line:#8b8394;
--accent:#6d28d9;--on-accent:#fff;--error:#a61b1b}
@media (prefers-color-scheme:dark){:root{--bg:#131016;--card:#1d1922;--text:#f1edf5;--muted:#b3aabd;--line:#7a7185;
--accent:#c4a7fb;--on-accent:#1f1a24;--error:#ff9d9d}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.5 system-ui,sans-serif}
main{max-width:26rem;margin:0 auto;padding:clamp(1rem,8vh,5rem) 1rem 2rem}
.card{background:var(--card);border-radius:12px;padding:1.75rem}
h1{font-size:1.35rem;line-height:1.3;margin:0 0 1rem;overflow-wrap:anywhere}
p{margin:0 0 1rem}
form+p{margin:1.25rem 0 0}
.muted{color:var(--muted);font-size:.9rem}
strong{overflow-wrap:anywhere}
.error{color:var(--error);font-weight:600}
label{display:block;font-weight:600;margin:0 0 .3rem}
input[type=email],input[type=password]{width:100%;min-height:44px;font:inherit;color:inherit;background:transparent;
border:1px solid var(--line);border-radius:8px;padding:.5rem .7rem;margin:0 0 1rem}
.check{display:flex;gap:.6rem;align-items:flex-start;font-weight:400;padding:.4rem 0;margin:0 0 1rem}
.check input{width:1.2rem;height:1.2rem;margin:.15rem 0 0;flex:none;accent-color:var(--accent)}
button{width:100%;min-height:44px;font:inherit;font-weight:600;border-radius:8px;cursor:pointer;
border:1px solid var(--accent);background:var(--accent);color:var(--on-accent)}
button.quiet{margin-top:.6rem;background:transparent;color:inherit;border-color:var(--line)}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
"""
_STYLE_HASH = base64.b64encode(hashlib.sha256(_STYLE.encode()).digest()).decode()


class SignInPage:
    def __init__(
        self,
        provider: GatewayOAuthProvider,
        csrf_key: bytes,
        public_url: str,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._provider, self._csrf_key, self._public_url = provider, csrf_key, public_url
        self._by_address = RateLimiter(ATTEMPTS_PER_ADDRESS, clock, window=ATTEMPT_WINDOW_SECONDS)
        self._by_email = RateLimiter(ATTEMPTS_PER_EMAIL, clock, window=ATTEMPT_WINDOW_SECONDS)

    def route(self) -> Route:
        endpoint = RequestBodyLimitMiddleware(request_response(self._handle), MAX_FORM_BYTES)
        return Route(LOGIN_PATH, endpoint=endpoint, methods=["GET", "POST"])

    async def _handle(self, request: Request) -> Response:
        return await (self._submit(request) if request.method == "POST" else self._show(request))

    async def _find(self, id: str) -> SignInRequest | None:
        return await run_in_thread(self._provider.store.request, id)

    def _csrf_token(self, id: str) -> str:
        return hmac.new(self._csrf_key, id.encode("utf-8", "surrogateescape"), hashlib.sha256).hexdigest()

    async def _show(self, request: Request) -> Response:
        id = request.query_params.get("request", "")
        found = await self._find(id)
        return self._form(id, found) if found else _message(EXPIRED, 400)

    async def _submit(self, request: Request) -> Response:
        # A browser always sends Origin with a form, so a form on another site is refused here.
        if request.headers.get("origin", self._public_url) != self._public_url:
            return _message(BAD_FORM, 403)
        form = await request.form()
        fields = {name: value for name, value in form.items() if isinstance(value, str)}
        id = fields.get("request", "")
        if not hmac.compare_digest(fields.get("csrf", "").encode("utf-8", "replace"), self._csrf_token(id).encode()):
            return _message(BAD_FORM, 403)
        found = await self._find(id)
        if found is None:
            return _message(EXPIRED, 400)
        if fields.get("action") == "cancel":
            if not await run_in_thread(self._provider.store.drop_request, id):
                return _message(EXPIRED, 400)
            return self._back(found, error="access_denied", error_description="The user did not allow access")

        email, password = fields.get("email", "").strip(), fields.get("password", "")
        can_write = fields.get("allow_write") == "yes"
        wait = self._by_address.check(address_key(request.client.host if request.client else None))
        # Kept as a hash, so that no email address stays in memory.
        wait = wait or self._by_email.check(hashlib.sha256(email.lower().encode("utf-8", "replace")).hexdigest())
        if wait:
            response = self._form(id, found, email, can_write, TOO_MANY, 429)
            response.headers["Retry-After"] = str(wait)
            return response
        if not 0 < len(email) <= MAX_EMAIL_CHARS or not 0 < len(password) <= MAX_PASSWORD_CHARS:
            return self._form(id, found, email, can_write, WRONG_CREDENTIALS, 400)
        try:
            code = await run_in_thread(self._provider.connect, id, found, email, password, can_write)
        except CredentialRefused:
            return self._form(id, found, email, can_write, WRONG_CREDENTIALS, 400)
        except TokenLimitReached as error:
            return self._form(id, found, email, can_write, str(error), 409)
        except StoreError as error:
            logger.warning("oauth: sign-in failed: %s", error)
            return self._form(id, found, email, can_write, UNAVAILABLE, 503)
        return self._back(found, code=code) if code else _message(EXPIRED, 400)

    @staticmethod
    def _back(found: SignInRequest, **params: str) -> Response:
        """Send the browser back to the client."""
        url = construct_redirect_uri(str(found.params.redirect_uri), **params, state=found.params.state)
        return RedirectResponse(url, status_code=303, headers=_headers("'none'"))

    def _form(
        self,
        id: str,
        found: SignInRequest,
        email: str = "",
        can_write: bool | None = None,
        error: str | None = None,
        status: int = 200,
    ) -> Response:
        if can_write is None:
            # A client that names no scopes asks for all it may have.
            requested = found.params.scopes or (found.client.scope or "").split()
            can_write = WRITE_SCOPE in requested
        redirect = urlsplit(str(found.params.redirect_uri))
        if redirect.scheme == "https":
            destination = redirect.netloc
        elif redirect.scheme == "http":
            destination = f"{redirect.netloc} (an app on this computer)"
        else:
            destination = f"the app that opens {redirect.scheme}: links on this device"
        alert = f'<p class="error" role="alert">{escape(error)}</p>' if error else ""
        body = f"""<h1>{escape(client_label(found.client, 80))} wants to use your FloBrain memories</h1>
<p>After you sign in, you go back to <strong>{escape(destination)}</strong>. Continue only if you started this there.
The app chose the name shown above; FloBrain has not checked it.</p>
{alert}
<form method="post" action="{LOGIN_PATH}">
<input type="hidden" name="request" value="{escape(id)}">
<input type="hidden" name="csrf" value="{self._csrf_token(id)}">
<label for="email">FloBrain email</label>
<input id="email" name="email" type="email" autocomplete="username" maxlength="{MAX_EMAIL_CHARS}" required value="{escape(email)}">
<label for="password">Password</label>
<input id="password" name="password" type="password" autocomplete="current-password" maxlength="{MAX_PASSWORD_CHARS}" required>
<p>It will be able to search and read your memories.</p>
<label class="check"><input type="checkbox" name="allow_write" value="yes"{" checked" if can_write else ""}>
<span>Also allow this assistant to save memories</span></label>
<button name="action" value="allow">Sign in and allow</button>
<button class="quiet" name="action" value="cancel" formnovalidate>Cancel</button>
</form>
<p class="muted">Your password is used once to check who you are. It is not stored, and the app never sees it.</p>"""
        # Chromium applies form-action to every redirect after the form too. The client may redirect on from its
        # callback to another host or, for an app on this computer, another port; naming only the callback breaks that.
        if redirect.scheme != "http":
            target = f"{redirect.scheme}:"
        elif redirect.hostname == "::1":
            target = "http: https:"  # A policy cannot name an IPv6 address.
        else:
            target = "http://localhost:* http://127.0.0.1:* https:"
        return _page(body, status, f"'self' {target}")


def _message(text: str, status: int) -> Response:
    return _page(f"<h1>FloBrain sign-in</h1><p>{escape(text)}</p>", status, "'none'")


def _page(body: str, status: int, form_action: str) -> HTMLResponse:
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Connect to FloBrain</title>
<style>{_STYLE}</style>
</head>
<body><main><div class="card">
{body}
</div></main></body>
</html>"""
    return HTMLResponse(html, status_code=status, headers=_headers(form_action))


def _headers(form_action: str) -> dict[str, str]:
    return {
        "Cache-Control": "no-store",
        "Content-Security-Policy": f"default-src 'none'; style-src 'sha256-{_STYLE_HASH}'; "
        f"form-action {form_action}; frame-ancestors 'none'; base-uri 'none'",
        "X-Frame-Options": "DENY",
        "X-Content-Type-Options": "nosniff",
        # Not no-referrer: with that, browsers send "Origin: null" with the form.
        "Referrer-Policy": "same-origin",
    }
