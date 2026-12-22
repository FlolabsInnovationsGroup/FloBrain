"""Settings, read from FLOBRAIN_MCP_* environment variables."""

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
        )

    def check_http(self) -> None:
        """Refuse HTTP configurations that would leave the server open or unusable."""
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
