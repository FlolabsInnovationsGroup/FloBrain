"""Settings, read from FLOBRAIN_MCP_* environment variables."""

import ipaddress
import math
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

PREFIX = "FLOBRAIN_MCP_"
DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_OWNER = "test-user"
ANONYMOUS_OWNER = "demo"

MIN_SECRET_KEY_CHARS = 32

LOCAL_PUBLIC_HOSTS = ("localhost", "127.0.0.1")

_HOST_NAME = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*")
_OWNER = re.compile(r"[A-Za-z0-9_.@-]{1,64}")
TOKEN_PATTERN = re.compile(r"[\x21-\x7e]+")
"""Printable ASCII without spaces."""


class ConfigError(ValueError):
    """The environment is not usable. The message says what to set and never contains a token."""


@dataclass(frozen=True)
class TokenEntry:
    token: str = field(repr=False)
    owner: str
    read_only: bool = False


@dataclass(frozen=True)
class Settings:
    store: str = "local"
    data_dir: Path = DEFAULT_DATA_DIR
    tokens: tuple[TokenEntry, ...] = ()
    token: str | None = field(default=None, repr=False)
    """FLOBRAIN_MCP_TOKEN as given; stdio with the api store sends it to the backend."""
    allow_anonymous: bool = False
    host: str = "127.0.0.1"
    port: int = 8765
    allowed_hosts: tuple[str, ...] = ()
    allowed_origins: tuple[str, ...] = ()
    app_url: str = "http://localhost:3000"
    api_url: str = "http://localhost:8000"
    owner: str = DEFAULT_OWNER
    """The caller in stdio mode."""
    public_url: str | None = None
    """Where clients reach the server, as scheme://host or scheme://host:port, without a trailing slash."""
    trust_proxy: bool = False
    rate_limit: int = 120
    """Tool calls per minute per caller."""
    api_timeout: float = 15.0
    """Seconds to wait for the backend. An import waits at least `IMPORT_SECONDS` (store/api.py)."""
    oauth: bool = False
    """Serve OAuth sign-in, so that clients can connect without being given a token."""
    secret_key: str | None = field(default=None, repr=False)
    access_ttl: int = 3600
    refresh_ttl: int = 30 * 24 * 3600
    register_limit: int = 60
    """Client registrations per hour per address. An assistant's own servers register for all of its users."""
    token_limit: int = 600
    """Requests to /token, and to /revoke, per minute per address."""

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        source = os.environ if env is None else env

        def get(name: str, default: str = "") -> str:
            return source.get(PREFIX + name, "").strip() or default

        store = get("STORE", "local").lower()
        if store not in ("local", "api"):
            raise ConfigError(f"{PREFIX}STORE must be 'local' or 'api'")
        try:
            port = int(get("PORT", "8765"))
        except ValueError:
            port = -1
        if not 0 <= port <= 65535:
            raise ConfigError(f"{PREFIX}PORT must be a port number")
        owner = get("OWNER", DEFAULT_OWNER)
        if not _OWNER.fullmatch(owner):
            raise ConfigError(f"{PREFIX}OWNER may use only letters, digits and _ . @ - (at most 64)")

        token = get("TOKEN") or None
        tokens = _parse_tokens(get("TOKENS"))
        if token:
            tokens.append(_entry(token, DEFAULT_OWNER, False, f"{PREFIX}TOKEN"))
        if len({entry.token for entry in tokens}) != len(tokens):
            raise ConfigError(f"The same token appears twice in {PREFIX}TOKENS / {PREFIX}TOKEN")

        return cls(
            store=store,
            data_dir=Path(get("DATA_DIR", str(DEFAULT_DATA_DIR))),
            tokens=tuple(tokens),
            token=token,
            allow_anonymous=_parse_bool("ALLOW_ANONYMOUS", get("ALLOW_ANONYMOUS", "false")),
            host=get("HOST", "127.0.0.1"),
            port=port,
            allowed_hosts=_split(get("ALLOWED_HOSTS")),
            allowed_origins=_split(get("ALLOWED_ORIGINS")),
            app_url=_parse_url("APP_URL", get("APP_URL", "http://localhost:3000")),
            api_url=_parse_url("API_URL", get("API_URL", "http://localhost:8000")),
            owner=owner,
            public_url=_parse_public_url(get("PUBLIC_URL")),
            trust_proxy=_parse_bool("TRUST_PROXY", get("TRUST_PROXY", "false")),
            rate_limit=_parse_limit("RATE_LIMIT", get("RATE_LIMIT", "120")),
            api_timeout=_parse_timeout(get("API_TIMEOUT", "15")),
            oauth=_parse_bool("OAUTH", get("OAUTH", "false")),
            secret_key=get("SECRET_KEY") or None,
            access_ttl=_parse_seconds("ACCESS_TTL", get("ACCESS_TTL", "3600"), 60, 24 * 3600),
            refresh_ttl=_parse_seconds("REFRESH_TTL", get("REFRESH_TTL", "2592000"), 3600, 365 * 24 * 3600),
            register_limit=_parse_limit("REGISTER_LIMIT", get("REGISTER_LIMIT", "60")),
            token_limit=_parse_limit("TOKEN_LIMIT", get("TOKEN_LIMIT", "600")),
        )

    @property
    def is_public(self) -> bool:
        """Whether PUBLIC_URL names something other than this machine."""
        return self.public_url is not None and urlsplit(self.public_url).hostname not in LOCAL_PUBLIC_HOSTS

    @property
    def sends_secrets_unencrypted(self) -> bool:
        """Whether API_URL is plain http to a host that looks like it is outside this machine or network."""
        url = urlsplit(self.api_url)
        host = url.hostname or ""
        try:
            return url.scheme == "http" and ipaddress.ip_address(host).is_global
        except ValueError:  # A name. One without a dot, such as a container's, is on the same network.
            return url.scheme == "http" and "." in host and not host.endswith((".local", ".internal", ".localhost"))

    def check_http(self) -> None:
        """Refuse HTTP configurations that would leave the server open or unusable."""
        if self.oauth:
            self._check_oauth()
        if self.store == "api":
            if self.allow_anonymous:
                raise ConfigError(
                    f"{PREFIX}ALLOW_ANONYMOUS cannot be used with {PREFIX}STORE=api: "
                    "the backend needs each caller's own access token"
                )
        elif not self.tokens and not self.allow_anonymous:
            raise ConfigError(
                f"No access token is configured. Set {PREFIX}TOKENS (token=owner,...) or {PREFIX}TOKEN, "
                f"or set {PREFIX}ALLOW_ANONYMOUS=true to serve dummy data without a token"
            )

    def _check_oauth(self) -> None:
        if self.store != "api":
            raise ConfigError(f"{PREFIX}OAUTH needs {PREFIX}STORE=api: sign-in uses FloBrain accounts")
        if not self.public_url:
            raise ConfigError(f"{PREFIX}OAUTH needs {PREFIX}PUBLIC_URL, the address that clients use")
        if len(self.secret_key or "") < MIN_SECRET_KEY_CHARS:
            raise ConfigError(
                f"{PREFIX}OAUTH needs {PREFIX}SECRET_KEY, a random text of at least {MIN_SECRET_KEY_CHARS} characters"
            )
        if self.refresh_ttl < self.access_ttl:
            raise ConfigError(f"{PREFIX}REFRESH_TTL must not be shorter than {PREFIX}ACCESS_TTL")

    def check_stdio(self) -> None:
        if self.store == "api" and not self.token:
            raise ConfigError(f"With {PREFIX}STORE=api, --stdio needs a FloBrain access token in {PREFIX}TOKEN")


def _split(value: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in value.split(",") if part.strip())


def _parse_bool(name: str, value: str) -> bool:
    lowered = value.lower()
    if lowered in ("1", "true", "yes", "on"):
        return True
    if lowered in ("0", "false", "no", "off"):
        return False
    raise ConfigError(f"{PREFIX}{name} must be true or false")


def _parse_url(name: str, value: str) -> str:
    try:
        url = urlsplit(value)
        usable = url.scheme in ("http", "https") and bool(url.hostname) and (url.port is None or url.port > 0)
    except ValueError:
        usable = False
    # A query or fragment would swallow the path that is added to this address.
    if not usable or any(c.isspace() or c in "?#" for c in value):
        raise ConfigError(f"{PREFIX}{name} must be an address such as http://localhost:3000")
    return value.rstrip("/")


def _parse_public_url(value: str) -> str | None:
    if not value:
        return None
    try:
        url = urlsplit(value)
        host, port = url.hostname or "", url.port
    except ValueError:
        host, port = "", None
    if (
        not _HOST_NAME.fullmatch(host)
        or url.scheme not in ("https", "http")
        or (url.scheme == "http" and host not in LOCAL_PUBLIC_HOSTS)
        or port == 0
        or "@" in url.netloc
        or url.path not in ("", "/")
        or any(c.isspace() or c in "?#" for c in value)
    ):
        raise ConfigError(
            f"{PREFIX}PUBLIC_URL must be https://your-host without a path "
            "(http:// is allowed only for localhost and 127.0.0.1)"
        )
    # Browsers and clients leave out a default port, so it must not be in the value they are compared with.
    default_port = 443 if url.scheme == "https" else 80
    return f"{url.scheme}://{host}" + (f":{port}" if port not in (None, default_port) else "")


def _parse_limit(name: str, value: str) -> int:
    if not re.fullmatch(r"[0-9]{1,6}", value) or int(value) < 1:
        raise ConfigError(f"{PREFIX}{name} must be a whole number from 1 to 999999")
    return int(value)


def _parse_timeout(value: str) -> float:
    try:
        seconds = float(value)
    except ValueError:
        seconds = math.nan
    if not 0 < seconds <= 600:  # Also false for nan.
        raise ConfigError(f"{PREFIX}API_TIMEOUT must be a number of seconds, more than 0 and at most 600")
    return seconds


def _parse_seconds(name: str, value: str, low: int, high: int) -> int:
    if not re.fullmatch(r"[0-9]{1,9}", value) or not low <= int(value) <= high:
        raise ConfigError(f"{PREFIX}{name} must be a whole number of seconds from {low} to {high}")
    return int(value)


def _entry(token: str, owner: str, read_only: bool, where: str) -> TokenEntry:
    if not TOKEN_PATTERN.fullmatch(token):
        raise ConfigError(f"{where}: the token must be printable ASCII without spaces")
    if not _OWNER.fullmatch(owner):
        raise ConfigError(f"{where}: expected token=owner or token=owner:read")
    return TokenEntry(token, owner, read_only)


def _parse_tokens(value: str) -> list[TokenEntry]:
    entries = []
    for position, part in enumerate(_split(value), start=1):
        # Split at the last "=", because base64 tokens can end in "=".
        token, _, owner = part.rpartition("=")
        read_only = owner.endswith(":read")
        entries.append(_entry(token, owner.removesuffix(":read"), read_only, f"{PREFIX}TOKENS entry {position}"))
    return entries
