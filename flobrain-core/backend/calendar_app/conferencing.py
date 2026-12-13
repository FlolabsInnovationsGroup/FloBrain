"""
Video conferencing for meetings.

Zoom is FloLabs' meeting platform, so it is the default provider. When the
Zoom Server-to-Server OAuth app is configured (``ZOOM_ACCOUNT_ID``,
``ZOOM_CLIENT_ID``, ``ZOOM_CLIENT_SECRET``) FloBrain creates, updates and
deletes the Zoom meeting itself. Otherwise the organizer pastes a join link,
which must be HTTPS on the provider's own domain.

Secrets and passcodes are never logged.
"""
import logging
from urllib.parse import urlsplit

import requests
from django.conf import settings
from django.core.cache import cache

from flobrain.sanitize import validate_safe_url

from .models import CalendarEvent

logger = logging.getLogger(__name__)

ZOOM_OAUTH_URL = "https://zoom.us/oauth/token"
ZOOM_API_URL = "https://api.zoom.us/v2"
ZOOM_TOKEN_CACHE_KEY = "calendar:zoom:s2s-token"
HTTP_TIMEOUT = 10

# Hosts a pasted join link may use, per provider (exact host or subdomain).
PROVIDER_HOSTS = {
    CalendarEvent.PROVIDER_ZOOM: ("zoom.us",),
    CalendarEvent.PROVIDER_GOOGLE_MEET: ("meet.google.com",),
    CalendarEvent.PROVIDER_TEAMS: ("teams.microsoft.com", "teams.live.com"),
}
# Only Zoom allows arbitrary vanity subdomains (company.zoom.us).
SUBDOMAIN_PROVIDERS = {CalendarEvent.PROVIDER_ZOOM}


class ConferencingError(Exception):
    """A provider call failed. The message is safe to show to the user."""


def _host_matches(provider, host):
    for allowed in PROVIDER_HOSTS.get(provider, ()):
        if host == allowed:
            return True
        if provider in SUBDOMAIN_PROVIDERS and host.endswith("." + allowed):
            return True
    return False


def provider_for_url(url):
    """The provider whose domain serves ``url``, or None."""
    host = (urlsplit(url).hostname or "").lower()
    for provider in PROVIDER_HOSTS:
        if _host_matches(provider, host):
            return provider
    return None


def validate_join_url(url, provider):
    """Return the cleaned URL or raise ValueError with a user-facing message."""
    try:
        url = validate_safe_url(url)
    except Exception:
        raise ValueError("Enter a valid https:// meeting link.")
    parts = urlsplit(url)
    if parts.scheme.lower() != "https":
        raise ValueError("Meeting links must use https://.")
    if parts.username or parts.password or "@" in parts.netloc:
        raise ValueError("Meeting links can't contain credentials.")
    if parts.port not in (None, 443):
        raise ValueError("Meeting links can't use a custom port.")
    host = (parts.hostname or "").lower()
    if not _host_matches(provider, host):
        names = ", ".join(PROVIDER_HOSTS.get(provider, ()))
        raise ValueError(f"This link isn't a {provider_label(provider)} link ({names}).")
    return url


def provider_label(provider):
    return dict(CalendarEvent.PROVIDER_CHOICES).get(provider, provider)


# ----- Zoom Server-to-Server OAuth ------------------------------------------


def zoom_configured():
    return all(
        getattr(settings, name, "")
        for name in ("ZOOM_ACCOUNT_ID", "ZOOM_CLIENT_ID", "ZOOM_CLIENT_SECRET")
    )


def _zoom_token(force_refresh=False):
    if not force_refresh:
        token = cache.get(ZOOM_TOKEN_CACHE_KEY)
        if token:
            return token
    try:
        response = requests.post(
            ZOOM_OAUTH_URL,
            params={
                "grant_type": "account_credentials",
                "account_id": settings.ZOOM_ACCOUNT_ID,
            },
            auth=(settings.ZOOM_CLIENT_ID, settings.ZOOM_CLIENT_SECRET),
            timeout=HTTP_TIMEOUT,
        )
    except requests.RequestException as exc:
        logger.warning("Zoom OAuth request failed: %s", type(exc).__name__)
        raise ConferencingError("Couldn't reach Zoom. The meeting was saved without a Zoom link.")
    if response.status_code != 200:
        logger.warning("Zoom OAuth returned HTTP %s", response.status_code)
        raise ConferencingError("Zoom rejected FloBrain's credentials. The meeting was saved without a Zoom link.")
    data = response.json()
    token = data.get("access_token")
    if not token:
        raise ConferencingError("Zoom returned no access token.")
    ttl = max(60, int(data.get("expires_in", 3600)) - 60)
    cache.set(ZOOM_TOKEN_CACHE_KEY, token, ttl)
    return token


def _zoom_request(method, path, payload=None):
    for attempt in range(2):
        token = _zoom_token(force_refresh=attempt > 0)
        try:
            response = requests.request(
                method,
                f"{ZOOM_API_URL}{path}",
                json=payload,
                headers={"Authorization": f"Bearer {token}"},
                timeout=HTTP_TIMEOUT,
            )
        except requests.RequestException as exc:
            logger.warning("Zoom API %s %s failed: %s", method, path.split("/")[1], type(exc).__name__)
            raise ConferencingError("Couldn't reach Zoom.")
        if response.status_code == 401 and attempt == 0:
            cache.delete(ZOOM_TOKEN_CACHE_KEY)
            continue
        if response.status_code >= 400:
            logger.warning("Zoom API %s returned HTTP %s", method, response.status_code)
            raise ConferencingError(f"Zoom returned an error (HTTP {response.status_code}).")
        return response.json() if response.content else {}
    raise ConferencingError("Zoom rejected FloBrain's credentials.")


def _zoom_payload(event):
    from .recurrence import event_bounds

    start, end = event_bounds(event, event.date)
    payload = {
        "topic": event.title[:200],
        # 2 = scheduled meeting; 3 = recurring with no fixed time (one link for the series).
        "type": 3 if event.recurrence else 2,
        "start_time": start.replace(tzinfo=None).strftime("%Y-%m-%dT%H:%M:%S"),
        "duration": max(1, int((end - start).total_seconds() // 60)),
        "timezone": event.timezone or "UTC",
        "agenda": (event.description or "")[:2000],
        "settings": {
            "join_before_host": False,
            "waiting_room": True,
        },
    }
    return payload


def create_zoom_meeting(event):
    """Create the Zoom meeting and store its id, link and passcode on ``event`` (not saved)."""
    data = _zoom_request("POST", "/users/me/meetings", _zoom_payload(event))
    join_url = data.get("join_url", "")
    if not join_url or provider_for_url(join_url) != CalendarEvent.PROVIDER_ZOOM:
        raise ConferencingError("Zoom returned an unexpected meeting link.")
    event.conference_provider = CalendarEvent.PROVIDER_ZOOM
    event.conference_id = str(data.get("id", ""))[:64]
    event.join_url = join_url[:500]
    event.conference_passcode = str(data.get("password", "") or "")[:32]


def update_zoom_meeting(event):
    _zoom_request("PATCH", f"/meetings/{event.conference_id}", _zoom_payload(event))


def delete_zoom_meeting(conference_id):
    try:
        _zoom_request("DELETE", f"/meetings/{conference_id}")
    except ConferencingError:
        logger.warning("Couldn't delete Zoom meeting for a removed calendar event.")


def is_managed_zoom(event):
    return event.conference_provider == CalendarEvent.PROVIDER_ZOOM and bool(event.conference_id)
