"""Rules for sending credentials to the multimodal service.

The multimodal service is reached by URL (MULTIMODAL_SERVICE_URL). Anything
that carries a secret to it (the /process API key, signed request tokens)
must travel over HTTPS, except to a loopback address or when the operator
states the link is private (MULTIMODAL_ALLOW_HTTP=True, e.g. a VPC-internal
address or a Docker network). Same rule as KIMAI_URL / KIMAI_ALLOW_HTTP.
"""

import ipaddress
import logging
from urllib.parse import urlsplit

from django.conf import settings

logger = logging.getLogger(__name__)

INSECURE_TRANSPORT_MESSAGE = (
    "The multimodal service must use https before credentials can be sent to it "
    "(set MULTIMODAL_ALLOW_HTTP=True only for a private network)."
)


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def credentials_allowed(url: str) -> bool:
    """True when it is safe to send a secret to ``url``."""
    parts = urlsplit(url or "")
    scheme = parts.scheme.lower()
    if scheme == "https":
        return True
    if scheme != "http":
        return False
    if _is_loopback((parts.hostname or "").lower()):
        return True
    return bool(getattr(settings, "MULTIMODAL_ALLOW_HTTP", False))
