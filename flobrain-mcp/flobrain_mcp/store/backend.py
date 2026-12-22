"""HTTP client for the FloBrain backend, shared by the credential check and the api store.

The endpoints and their shapes are in docs/backend-contract.md. Nothing the backend writes in an error body is
ever passed on: it could repeat memory text.
"""

import re
from dataclasses import dataclass, field
from http.cookiejar import CookieJar, DefaultCookiePolicy
from typing import Any

import httpx

from ..config import TOKEN_PATTERN
from .base import READ_ONLY, StoreError

GATEWAY = "/api/memory/gateway"
SIGN_IN = "/api/auth/signin/"
ACCESS_TOKENS = "/api/memory/access-tokens"

_TOKEN_ID = re.compile(r"[A-Za-z0-9-]{1,64}")
_USER_ID = re.compile(r"[\x21-\x7e]{1,128}")


class CredentialRefused(StoreError):
    """The backend answered 401: the credential is unknown, revoked or expired."""

    def __init__(self) -> None:
        super().__init__("FloBrain no longer accepts this sign-in. Reconnect FloBrain to sign in again.")


class BackendUnavailable(StoreError):
    """No usable answer: a network error, a timeout, a 5xx, or a body that does not follow the contract."""

    def __init__(self, message: str = "The FloBrain API is not available. Try again later.") -> None:
        super().__init__(message)


class BackendBusy(BackendUnavailable):
    def __init__(self) -> None:
        super().__init__("FloBrain is receiving too many requests. Try again later.")


class TokenLimitReached(StoreError):
    """The user already has as many memory access tokens as FloBrain allows."""

    def __init__(self) -> None:
        super().__init__(
            "Your FloBrain account has reached its limit of connected assistants. "
            "Remove one in FloBrain, then try again."
        )


@dataclass(frozen=True)
class Session:
    """A signed-in user. The JWT is for the sign-in request only and must not be kept."""

    user_id: str
    jwt: str = field(repr=False)


@dataclass(frozen=True)
class MintedToken:
    id: str
    token: str = field(repr=False)


@dataclass(frozen=True)
class Identity:
    user_id: str
    can_write: bool


class BackendClient:
    """Safe to use from several threads at once."""

    def __init__(self, base_url: str, timeout: float = 15.0, transport: httpx.BaseTransport | None = None) -> None:
        """Tests pass an `httpx.MockTransport`."""
        self.timeout = timeout
        # All callers share this client, so it must keep no cookies: one caller's session cookie would
        # otherwise be sent with the next caller's request.
        no_cookies = CookieJar(DefaultCookiePolicy(allowed_domains=[]))
        self._http = httpx.Client(base_url=base_url, transport=transport, timeout=timeout, cookies=no_cookies)

    def request(self, method: str, path: str, token: str | None, **kwargs: Any) -> httpx.Response:
        """Send one request. Raises a StoreError for 401, 403, 429, 5xx and network errors; returns the rest."""
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            response = self._http.request(method, path, headers=headers, **kwargs)
        except httpx.HTTPError:
            # `from None`: the original carries the request.
            raise BackendUnavailable() from None
        status = response.status_code
        if status == 401:
            raise CredentialRefused()
        if status == 403:
            raise StoreError(READ_ONLY if _code(response) == "read_only_token" else "FloBrain refused this request.")
        if status == 429:
            raise BackendBusy()
        if status >= 500:
            raise BackendUnavailable()
        return response

    def whoami(self, token: str) -> Identity:
        data = json_object(self.request("GET", f"{GATEWAY}/whoami/", token))
        user_id, can_write = data.get("user_id"), data.get("can_write")
        # The id is written to the log, so it must be one plain word.
        if not isinstance(user_id, str) or not _USER_ID.fullmatch(user_id) or not isinstance(can_write, bool):
            raise unexpected_answer()
        return Identity(user_id, can_write)

    def sign_in(self, email: str, password: str) -> Session:
        """Raises `CredentialRefused` when the email or the password is wrong or malformed."""
        response = self.request("POST", SIGN_IN, None, json={"email": email, "password": password})
        if response.status_code == 400:
            raise CredentialRefused()
        data = json_object(response)
        user_id, jwt = data.get("userId"), data.get("access_token")
        if not isinstance(user_id, str) or not _USER_ID.fullmatch(user_id) or not _is_token(jwt):
            raise unexpected_answer()
        return Session(user_id, jwt)

    def create_access_token(self, jwt: str, label: str, can_write: bool, days: int) -> MintedToken:
        body = {"label": label, "can_write": can_write, "expires_in_days": days}
        response = self.request("POST", f"{ACCESS_TOKENS}/", jwt, json=body)
        if response.status_code == 409 and _code(response) == "token_limit":
            raise TokenLimitReached()
        data = json_object(response, status=201)
        id, token = data.get("id"), data.get("token")
        if not isinstance(id, str) or not _TOKEN_ID.fullmatch(id) or not _is_token(token):
            raise unexpected_answer()
        return MintedToken(id, token)

    def delete_access_token(self, credential: str, id: str = "current") -> bool:
        """Revoke a memory access token; whether it is gone.

        With the user's JWT, `id` names the token. A memory access token can only name itself, as "current".
        """
        try:
            status = self.request("DELETE", f"{ACCESS_TOKENS}/{id}/", credential).status_code
        except CredentialRefused:
            return id == "current"  # The token no longer works. A refused JWT says nothing about the token.
        return status == 204 or (status == 404 and id != "current")

    def close(self) -> None:
        self._http.close()


def unexpected_answer() -> BackendUnavailable:
    return BackendUnavailable("The FloBrain API sent an unexpected answer. Try again later.")


def json_object(response: httpx.Response, status: int = 200) -> dict[str, Any]:
    """The JSON object in an answer that must have this status."""
    try:
        data = response.json() if response.status_code == status else None
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise unexpected_answer()
    return data


def _is_token(value: object) -> bool:
    return isinstance(value, str) and TOKEN_PATTERN.fullmatch(value) is not None


def _code(response: httpx.Response) -> object:
    try:
        data = response.json()
    except ValueError:
        return None
    return data.get("code") if isinstance(data, dict) else None
