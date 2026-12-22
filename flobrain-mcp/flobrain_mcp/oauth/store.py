"""What the OAuth server remembers, in one SQLite file.

Codes, tokens and sign-in request ids are kept only as SHA-256 hashes. Client records (they hold the client secret)
and the backend's memory access tokens are encrypted, because they are needed again in plain form.

A grant is one connection: a user who let one client in. Deleting it deletes its codes and tokens.
"""

import hashlib
import secrets
import sqlite3
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from mcp.server.auth.provider import AuthorizationParams
from mcp.shared.auth import OAuthClientInformationFull

from ..store.backend import MintedToken

REQUEST_SECONDS = 600
CODE_SECONDS = 300
UNUSED_CLIENT_SECONDS = 30 * 24 * 3600
BACKEND_TOKEN_DAYS = 365
"""A connection's memory access token ends after this long at the latest, even if the gateway never deletes it."""
_CLEANUP_EVERY = 60

# Prefixes tell the kinds apart, and a gateway token from a FloBrain credential.
CODE, ACCESS, REFRESH = "fbc_", "fba_", "fbr_"

_SCHEMA = (
    """CREATE TABLE clients (
        client_id TEXT PRIMARY KEY, info BLOB NOT NULL, last_used_at REAL NOT NULL)""",
    """CREATE TABLE requests (
        hash BLOB PRIMARY KEY, client_id TEXT NOT NULL REFERENCES clients ON DELETE CASCADE,
        params TEXT NOT NULL, expires_at REAL NOT NULL)""",
    """CREATE TABLE grants (
        id TEXT PRIMARY KEY, client_id TEXT NOT NULL REFERENCES clients ON DELETE CASCADE, user_id TEXT NOT NULL,
        scopes TEXT NOT NULL, resource TEXT NOT NULL, backend_token_id TEXT NOT NULL, backend_token BLOB NOT NULL,
        expires_at REAL NOT NULL)""",
    # kind is CODE, ACCESS or REFRESH. A used code or refresh token stays until it expires, to notice a second use.
    """CREATE TABLE tokens (
        hash BLOB PRIMARY KEY, kind TEXT NOT NULL, grant_id TEXT NOT NULL REFERENCES grants ON DELETE CASCADE,
        scopes TEXT NOT NULL, params TEXT, expires_at REAL NOT NULL, used INTEGER NOT NULL DEFAULT 0)""",
    # Backend tokens of ended grants that the backend has not yet been seen to delete.
    """CREATE TABLE leftover_tokens (
        backend_token_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, expires_at REAL NOT NULL)""",
    "CREATE INDEX requests_client ON requests (client_id)",
    "CREATE INDEX grants_client ON grants (client_id)",
    "CREATE INDEX tokens_grant ON tokens (grant_id)",
    "CREATE INDEX leftover_user ON leftover_tokens (user_id)",
)


@dataclass(frozen=True)
class SignInRequest:
    client: OAuthClientInformationFull = field(repr=False)
    params: AuthorizationParams = field(repr=False)


@dataclass(frozen=True)
class Grant:
    id: str
    client_id: str
    user_id: str
    scopes: tuple[str, ...]
    resource: str
    backend_token: MintedToken


@dataclass(frozen=True)
class Credential:
    """A code or token that exists and has not expired."""

    grant: Grant
    scopes: tuple[str, ...]
    expires_at: float
    used: bool
    params: AuthorizationParams | None = field(default=None, repr=False)
    """The authorization request; for a code only."""


@dataclass(frozen=True)
class Issued:
    access: str = field(repr=False)
    refresh: str | None = field(repr=False)


def _hash(secret: str) -> bytes:
    return hashlib.sha256(secret.encode("utf-8", "surrogateescape")).digest()


class OAuthStore:
    """Methods are synchronous and may be called from several threads and processes at once."""

    def __init__(self, data_dir: Path, fernet: Fernet, clock: Callable[[], float] = time.time) -> None:
        self._fernet, self._clock = fernet, clock
        self._next_cleanup = 0.0
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "oauth.sqlite3"
        self.path.touch(mode=0o600)
        with self._write() as db:
            if db.execute("PRAGMA user_version").fetchone()[0] == 0:
                for statement in _SCHEMA:
                    db.execute(statement)
                db.execute("PRAGMA user_version = 1")

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        # One connection per operation: calls arrive on different worker threads.
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            yield db
        finally:
            db.close()  # Also rolls back a transaction that an exception left open.

    @contextmanager
    def _write(self) -> Iterator[sqlite3.Connection]:
        """A transaction that holds the write lock from the start, so what it reads cannot change under it."""
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.execute("COMMIT")

    # Clients

    def add_client(self, client: OAuthClientInformationFull) -> None:
        self._cleanup_if_due()
        info = self._fernet.encrypt(client.model_dump_json(exclude_none=True).encode())
        with self._write() as db:
            db.execute("INSERT INTO clients VALUES (?, ?, ?)", (client.client_id, info, self._clock()))

    def client(self, client_id: str) -> OAuthClientInformationFull | None:
        with self._connect() as db:
            row = db.execute("SELECT info FROM clients WHERE client_id = ?", (client_id,)).fetchone()
        return self._client(row["info"]) if row else None

    def _client(self, info: bytes) -> OAuthClientInformationFull | None:
        plain = self._decrypt(info)
        return OAuthClientInformationFull.model_validate_json(plain) if plain is not None else None

    def _decrypt(self, value: bytes) -> bytes | None:
        """None when SECRET_KEY has changed since: such a record counts as unknown."""
        try:
            return self._fernet.decrypt(value)
        except InvalidToken:
            return None

    # Sign-in requests

    def add_request(self, client_id: str, params: AuthorizationParams) -> str:
        self._cleanup_if_due()
        id = secrets.token_urlsafe(32)
        with self._write() as db:
            db.execute(
                "INSERT INTO requests VALUES (?, ?, ?, ?)",
                (_hash(id), client_id, params.model_dump_json(), self._clock() + REQUEST_SECONDS),
            )
        return id

    def request(self, id: str) -> SignInRequest | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT params, info FROM requests JOIN clients USING (client_id) WHERE hash = ? AND expires_at > ?",
                (_hash(id), self._clock()),
            ).fetchone()
        client = self._client(row["info"]) if row else None
        return SignInRequest(client, AuthorizationParams.model_validate_json(row["params"])) if client else None

    def drop_request(self, id: str) -> bool:
        with self._write() as db:
            return db.execute("DELETE FROM requests WHERE hash = ?", (_hash(id),)).rowcount == 1

    # Grants, codes and tokens

    def add_grant(
        self, request_id: str, user_id: str, scopes: tuple[str, ...], resource: str, backend_token: MintedToken
    ) -> str | None:
        """Turn a sign-in request into a grant and return its authorization code. None if the request is gone."""
        grant_id, code, now = uuid.uuid4().hex, CODE + secrets.token_urlsafe(32), self._clock()
        expires_at = now + CODE_SECONDS
        encrypted = self._fernet.encrypt(backend_token.token.encode())
        with self._write() as db:
            row = db.execute(
                "DELETE FROM requests WHERE hash = ? AND expires_at > ? RETURNING client_id, params",
                (_hash(request_id), now),
            ).fetchone()
            if row is None:
                return None
            db.execute(
                "INSERT INTO grants VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (grant_id, row["client_id"], user_id, " ".join(scopes), resource, backend_token.id, encrypted, expires_at),
            )
            self._add_token(db, code, CODE, grant_id, scopes, expires_at, row["params"])
            db.execute("UPDATE clients SET last_used_at = ? WHERE client_id = ?", (now, row["client_id"]))
        return code

    @staticmethod
    def _add_token(
        db: sqlite3.Connection,
        secret: str,
        kind: str,
        grant_id: str,
        scopes: tuple[str, ...],
        expires_at: float,
        params: str | None = None,
    ) -> None:
        db.execute(
            "INSERT INTO tokens (hash, kind, grant_id, scopes, params, expires_at) VALUES (?, ?, ?, ?, ?, ?)",
            (_hash(secret), kind, grant_id, " ".join(scopes), params, expires_at),
        )

    def find(self, kind: str, secret: str) -> Credential | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT grants.*, tokens.scopes AS token_scopes, tokens.expires_at AS token_expires_at, used, params "
                "FROM tokens JOIN grants ON grants.id = grant_id "
                "WHERE hash = ? AND kind = ? AND tokens.expires_at > ?",
                (_hash(secret), kind, self._clock()),
            ).fetchone()
        grant = self._grant(row) if row else None
        if grant is None:
            return None
        return Credential(
            grant,
            tuple(row["token_scopes"].split()),
            row["token_expires_at"],
            bool(row["used"]),
            AuthorizationParams.model_validate_json(row["params"]) if row["params"] else None,
        )

    def _grant(self, row: sqlite3.Row) -> Grant | None:
        token = self._decrypt(row["backend_token"])
        if token is None:
            return None
        return Grant(
            row["id"],
            row["client_id"],
            row["user_id"],
            tuple(row["scopes"].split()),
            row["resource"],
            MintedToken(row["backend_token_id"], token.decode()),
        )

    def exchange(
        self, kind: str, secret: str, scopes: tuple[str, ...], access_ttl: int, refresh_ttl: int | None
    ) -> Issued | None:
        """Use up a code or refresh token and issue new tokens. None if it was already used or is gone.

        Earlier access tokens stay valid until they expire. Otherwise a client with parallel requests would
        get a 401 in one of them, refresh again with the old refresh token, and lose the whole grant.
        """
        self._cleanup_if_due()
        now = self._clock()
        with self._write() as db:
            row = db.execute(
                "UPDATE tokens SET used = 1 WHERE hash = ? AND kind = ? AND used = 0 AND expires_at > ? "
                "RETURNING grant_id",
                (_hash(secret), kind, now),
            ).fetchone()
            if row is None:
                return None
            grant = db.execute("SELECT client_id, scopes FROM grants WHERE id = ?", (row["grant_id"],)).fetchone()
            access, refresh = ACCESS + secrets.token_urlsafe(32), None
            self._add_token(db, access, ACCESS, row["grant_id"], scopes, now + access_ttl)
            if refresh_ttl is not None:
                refresh = REFRESH + secrets.token_urlsafe(32)
                self._add_token(
                    db, refresh, REFRESH, row["grant_id"], tuple(grant["scopes"].split()), now + refresh_ttl
                )
            db.execute(
                "UPDATE grants SET expires_at = ? WHERE id = ?",
                (now + max(access_ttl, refresh_ttl or 0), row["grant_id"]),
            )
            db.execute("UPDATE clients SET last_used_at = ? WHERE client_id = ?", (now, grant["client_id"]))
        return Issued(access, refresh)

    def end_grant(self, grant_id: str) -> bool:
        """Delete a grant with its tokens, and note its backend token as left over. False if it was already gone."""
        with self._write() as db:
            return self._end_grants(db, "id = ?", grant_id) == 1

    def _end_grants(self, db: sqlite3.Connection, where: str, value: object) -> int:
        db.execute(
            "INSERT OR IGNORE INTO leftover_tokens "
            f"SELECT backend_token_id, user_id, ? FROM grants WHERE {where}",
            (self._clock() + BACKEND_TOKEN_DAYS * 24 * 3600, value),
        )
        return db.execute(f"DELETE FROM grants WHERE {where}", (value,)).rowcount

    def leftover_tokens(self, user_id: str) -> list[str]:
        with self._connect() as db:
            rows = db.execute("SELECT backend_token_id FROM leftover_tokens WHERE user_id = ?", (user_id,)).fetchall()
        return [row["backend_token_id"] for row in rows]

    def forget_leftover(self, backend_token_id: str) -> None:
        with self._write() as db:
            db.execute("DELETE FROM leftover_tokens WHERE backend_token_id = ?", (backend_token_id,))

    # Cleanup

    def _cleanup_if_due(self) -> None:
        if self._clock() >= self._next_cleanup:
            self.cleanup()

    def cleanup(self) -> None:
        now = self._clock()
        self._next_cleanup = now + _CLEANUP_EVERY
        with self._write() as db:
            db.execute("DELETE FROM requests WHERE expires_at <= ?", (now,))
            db.execute("DELETE FROM tokens WHERE expires_at <= ?", (now,))
            self._end_grants(db, "expires_at <= ?", now)
            db.execute("DELETE FROM leftover_tokens WHERE expires_at <= ?", (now,))
            db.execute(
                "DELETE FROM clients WHERE last_used_at <= ? "
                "AND NOT EXISTS (SELECT 1 FROM grants WHERE grants.client_id = clients.client_id) "
                "AND NOT EXISTS (SELECT 1 FROM requests WHERE requests.client_id = clients.client_id)",
                (now - UNUSED_CLIENT_SECONDS,),
            )
