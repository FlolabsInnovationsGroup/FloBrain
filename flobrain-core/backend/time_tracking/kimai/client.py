"""
Minimal Kimai 2 REST API client.

Kimai is the open-source time-tracking engine behind the FloBrain timer
(Notion: "Research open source time tracking tools"). FloBrain keeps the
UI, the rules (one active session, task/room links, pause) and the source
of truth; this client only mirrors finished and running work to Kimai.

API reference: https://www.kimai.org/documentation/rest-api.html and the
controllers in https://github.com/kimai/kimai (src/API).

Rules from the Kimai docs that this client follows:
- Auth is ``Authorization: Bearer <API token>`` over HTTPS.
- Date-times are sent as HTML5 local date-times (``YYYY-MM-DDTHH:MM:SS``)
  without a zone; Kimai reads them in the *user's* time zone. FloBrain
  creates its Kimai users with time zone UTC and always sends UTC.
- Booleans are always sent explicitly (an omitted boolean is false, null
  is true).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone as dt_timezone
from urllib.parse import urlsplit

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

KIMAI_DATETIME_FORMAT = "%Y-%m-%dT%H:%M:%S"


class KimaiError(Exception):
    """A Kimai call failed. ``retryable`` is False for 4xx client errors."""

    def __init__(self, message, *, status=None, retryable=True):
        super().__init__(message)
        self.status = status
        self.retryable = retryable


class KimaiNotFound(KimaiError):
    def __init__(self, message="Not found in Kimai."):
        super().__init__(message, status=404, retryable=False)


@dataclass(frozen=True)
class KimaiConfig:
    base_url: str
    token: str
    timeout: float
    verify_tls: bool


def kimai_config() -> KimaiConfig | None:
    """The Kimai settings, or None when the integration is switched off."""

    base_url = (getattr(settings, "KIMAI_URL", "") or "").strip().rstrip("/")
    token = (getattr(settings, "KIMAI_API_TOKEN", "") or "").strip()
    if not base_url or not token:
        return None

    parts = urlsplit(base_url)
    allow_http = bool(getattr(settings, "KIMAI_ALLOW_HTTP", False))
    if parts.scheme not in ("https", "http") or not parts.netloc:
        logger.error("KIMAI_URL is not a valid URL; Kimai sync is disabled.")
        return None
    if parts.scheme == "http" and not allow_http:
        # The token must never travel in clear text unless an operator
        # explicitly allows it (e.g. a private Docker network).
        logger.error("KIMAI_URL must use https (set KIMAI_ALLOW_HTTP for a private network).")
        return None

    return KimaiConfig(
        base_url=base_url,
        token=token,
        timeout=float(getattr(settings, "KIMAI_TIMEOUT_SECONDS", 10)),
        verify_tls=bool(getattr(settings, "KIMAI_VERIFY_TLS", True)),
    )


def kimai_enabled() -> bool:
    return kimai_config() is not None


def to_kimai_datetime(value: datetime) -> str:
    """UTC HTML5 local date-time, the format Kimai expects."""

    if value.tzinfo is not None:
        value = value.astimezone(dt_timezone.utc)
    return value.replace(microsecond=0).strftime(KIMAI_DATETIME_FORMAT)


class KimaiClient:
    def __init__(self, config: KimaiConfig | None = None, session: requests.Session | None = None):
        config = config or kimai_config()
        if config is None:
            raise KimaiError("Kimai is not configured.", retryable=False)
        self.config = config
        self.session = session or requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {config.token}",
            "Accept": "application/json",
            "User-Agent": "FloBrain-Kimai-Adapter/1.0",
        })

    # ------------------------------------------------------------------
    # Transport
    # ------------------------------------------------------------------

    def _request(self, method, path, *, params=None, json=None):
        url = f"{self.config.base_url}/api/{path.lstrip('/')}"
        try:
            response = self.session.request(
                method,
                url,
                params=params,
                json=json,
                timeout=self.config.timeout,
                verify=self.config.verify_tls,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            # Never include the request (and so the token) in the message.
            raise KimaiError(f"Kimai unreachable: {exc.__class__.__name__}") from None

        if response.status_code == 404:
            raise KimaiNotFound()
        if response.status_code >= 400:
            retryable = response.status_code >= 500 or response.status_code == 429
            raise KimaiError(
                f"Kimai {method} {path} failed with {response.status_code}: {_error_text(response)}",
                status=response.status_code,
                retryable=retryable,
            )
        if response.status_code == 204 or not response.content:
            return None
        try:
            return response.json()
        except ValueError:
            raise KimaiError(f"Kimai {method} {path} returned invalid JSON.") from None

    # ------------------------------------------------------------------
    # Health
    # ------------------------------------------------------------------

    def ping(self) -> dict:
        return self._request("GET", "version") or {}

    # ------------------------------------------------------------------
    # Users
    # ------------------------------------------------------------------

    def find_user(self, term: str) -> dict | None:
        users = self._request("GET", "users", params={"term": term, "visible": 3}) or []
        lowered = term.lower()
        for user in users:
            if str(user.get("username", "")).lower() == lowered:
                return user
        return None

    def create_user(self, *, username, email, alias, password) -> dict:
        return self._request("POST", "users", json={
            "username": username,
            "email": email,
            "alias": alias,
            "plainPassword": password,
            "language": "en",
            "timezone": "UTC",
            "enabled": True,
            "roles": ["ROLE_USER"],
        })

    # ------------------------------------------------------------------
    # Customers, projects, activities
    # Kimai's API forms reject unknown fields, so only documented fields
    # are sent (see the CSV importer in the Kimai REST API examples).
    # ------------------------------------------------------------------

    def create_customer(self, name: str) -> dict:
        return self._request("POST", "customers", json={
            "name": name[:150],
            "country": getattr(settings, "KIMAI_CUSTOMER_COUNTRY", "US"),
            "currency": getattr(settings, "KIMAI_CUSTOMER_CURRENCY", "USD"),
            "timezone": "UTC",
            "visible": True,
        })

    def create_project(self, name: str, customer_id: int) -> dict:
        return self._request("POST", "projects", json={
            "name": name[:150],
            "customer": customer_id,
            "visible": True,
        })

    def create_activity(self, name: str) -> dict:
        # No project: a global activity usable with every project.
        return self._request("POST", "activities", json={
            "name": name[:150],
            "visible": True,
        })

    # ------------------------------------------------------------------
    # Timesheets
    # ------------------------------------------------------------------

    def find_timesheet_by_marker(self, user_id: int, marker: str, since: datetime) -> dict | None:
        """The user's timesheet whose description contains ``marker``."""

        rows = self._request("GET", "timesheets", params={
            "user": user_id,
            "term": marker,
            "begin": to_kimai_datetime(since),
            "size": 10,
        }) or []
        for row in rows:
            if marker in str(row.get("description") or ""):
                return row
        return None

    def create_timesheet(self, payload: dict) -> dict:
        return self._request("POST", "timesheets", json=payload)

    def update_timesheet(self, timesheet_id: int, payload: dict) -> dict:
        return self._request("PATCH", f"timesheets/{int(timesheet_id)}", json=payload)

    def delete_timesheet(self, timesheet_id: int) -> None:
        self._request("DELETE", f"timesheets/{int(timesheet_id)}")


def _error_text(response) -> str:
    try:
        data = response.json()
    except ValueError:
        return response.text[:200]
    if isinstance(data, dict):
        message = data.get("message") or data.get("error") or ""
        errors = data.get("errors")
        if errors:
            return f"{message} {str(errors)[:300]}".strip()
        return str(message)[:300]
    return str(data)[:300]
