"""
Minimal Notion REST client (API version 2025-09-03, data sources).

- Bearer token from settings.NOTION_API_TOKEN; never logged or echoed.
- Retries 429 (honouring Retry-After) and 5xx with exponential backoff.
- Paces paginated queries to stay under Notion's ~3 requests/second limit.
"""
import logging
import time

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 5
PAGE_SIZE = 100
MIN_SECONDS_BETWEEN_REQUESTS = 0.35
MAX_PAGES = 500  # hard stop: 50k rows per data source per run


class NotionError(Exception):
    """Notion request failed. The message never contains the token."""


class NotionNotConfigured(NotionError):
    pass


def is_configured():
    return bool(getattr(settings, "NOTION_API_TOKEN", ""))


class NotionClient:
    def __init__(self, token=None, *, session=None, sleep=time.sleep):
        self._token = token if token is not None else settings.NOTION_API_TOKEN
        if not self._token:
            raise NotionNotConfigured("NOTION_API_TOKEN is not set.")
        self._session = session or requests.Session()
        self._sleep = sleep
        self._last_request_at = 0.0

    def _headers(self):
        return {
            "Authorization": f"Bearer {self._token}",
            "Notion-Version": settings.NOTION_API_VERSION,
            "Content-Type": "application/json",
        }

    def _pace(self):
        wait = MIN_SECONDS_BETWEEN_REQUESTS - (time.monotonic() - self._last_request_at)
        if wait > 0:
            self._sleep(wait)
        self._last_request_at = time.monotonic()

    def _post(self, path, payload):
        url = f"{settings.NOTION_API_BASE_URL}{path}"
        delay = 1.0
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._pace()
            try:
                response = self._session.post(
                    url,
                    json=payload,
                    headers=self._headers(),
                    timeout=settings.NOTION_HTTP_TIMEOUT_SECONDS,
                )
            except requests.RequestException as exc:
                if attempt == MAX_ATTEMPTS:
                    raise NotionError(f"Notion request failed: {type(exc).__name__}") from None
                self._sleep(delay)
                delay *= 2
                continue

            if response.status_code == 429 or response.status_code >= 500:
                if attempt == MAX_ATTEMPTS:
                    raise NotionError(f"Notion returned HTTP {response.status_code}")
                retry_after = response.headers.get("Retry-After")
                try:
                    wait = float(retry_after) if retry_after else delay
                except ValueError:
                    wait = delay
                self._sleep(min(wait, 60.0))
                delay *= 2
                continue

            if response.status_code >= 400:
                code = ""
                try:
                    code = response.json().get("code", "")
                except ValueError:
                    pass
                raise NotionError(
                    f"Notion returned HTTP {response.status_code} {code}".strip()
                )

            try:
                return response.json()
            except ValueError:
                raise NotionError("Notion returned a non-JSON response") from None
        raise NotionError("Notion request failed")  # pragma: no cover

    def query_data_source(self, data_source_id, *, edited_since=None):
        """Yield every page of a data source, optionally only those edited
        at or after ``edited_since`` (aware datetime)."""
        payload = {"page_size": PAGE_SIZE}
        if edited_since is not None:
            payload["filter"] = {
                "timestamp": "last_edited_time",
                "last_edited_time": {"on_or_after": edited_since.isoformat()},
            }
        cursor = None
        for _ in range(MAX_PAGES):
            if cursor:
                payload["start_cursor"] = cursor
            data = self._post(f"/data_sources/{data_source_id}/query", payload)
            for page in data.get("results", []):
                if page.get("object") == "page":
                    yield page
            if not data.get("has_more"):
                return
            cursor = data.get("next_cursor")
            if not cursor:
                return
        logger.warning("Notion query for %s stopped at %s pages", data_source_id, MAX_PAGES)
