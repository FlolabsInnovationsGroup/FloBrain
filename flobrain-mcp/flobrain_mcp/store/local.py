"""SQLite store for the test build. Every query is limited to one owner."""

import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .base import ImportResult, Memory, NewMemory, content_hash_for, overlap_score, query_terms

SEED_OWNERS = ("test-user", "demo")
SEED_TITLE = "FloBrain test memory (synthetic)"
SEED_CONTENT = (
    "This is a synthetic test memory created by the FloBrain memory gateway. It is not about a real person. "
    "The fictional test user likes teal notebooks and drinks jasmine tea on Tuesdays."
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    memory_type TEXT NOT NULL,
    importance REAL NOT NULL,
    metadata TEXT NOT NULL,
    source TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (owner_id, content_hash)
)
"""
_INSERT = """
INSERT INTO memories
    (id, owner_id, title, content, memory_type, importance, metadata, source, content_hash, created_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (owner_id, content_hash) DO NOTHING
"""
_COLUMNS = "id, title, content, memory_type, importance, source, created_at"
_NEWEST_FIRST = "ORDER BY created_at DESC, rowid DESC"


class LocalStore:
    def __init__(self, data_dir: Path) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "memories.sqlite3"
        with self._connect() as db:
            # The default rollback journal is kept on purpose: switching to WAL does not wait for the busy
            # timeout, so two processes that open a new store together would fail with "database is locked".
            db.execute("BEGIN IMMEDIATE")
            # user_version marks a seeded file, so a deleted seed does not come back.
            if db.execute("PRAGMA user_version").fetchone()[0] == 0:
                db.execute(_SCHEMA)
                for owner in SEED_OWNERS:
                    self._insert(db, owner, "seed", f"seed-{owner}", NewMemory(SEED_CONTENT, SEED_TITLE), {"synthetic": True})
                db.execute("PRAGMA user_version = 1")
            db.execute("COMMIT")

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        # One connection per operation: calls arrive on different worker threads.
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        try:
            yield db
        finally:
            db.close()  # Also rolls back a transaction that an exception left open.

    @staticmethod
    def _insert(
        db: sqlite3.Connection, owner: str, source: str, id: str, item: NewMemory, metadata: dict[str, object]
    ) -> bool:
        row = (
            id,
            owner,
            item.title,
            item.content,
            item.memory_type,
            item.importance,
            json.dumps(metadata),
            source,
            content_hash_for(item.content),
            datetime.now(UTC).isoformat(),
        )
        return db.execute(_INSERT, row).rowcount == 1

    def search(self, owner: str, query: str, limit: int) -> list[Memory]:
        terms = query_terms(query)
        if not terms:
            return []
        with self._connect() as db:
            rows = db.execute(f"SELECT {_COLUMNS} FROM memories WHERE owner_id = ? {_NEWEST_FIRST}", (owner,))
            scored = [(overlap_score(terms, row[1], row[2]), Memory(*row)) for row in rows]
        # The sort is stable, so equal scores stay newest first.
        scored.sort(key=lambda pair: -pair[0])
        return [memory for score, memory in scored[:limit] if score]

    def get(self, owner: str, id: str) -> Memory | None:
        with self._connect() as db:
            row = db.execute(f"SELECT {_COLUMNS} FROM memories WHERE owner_id = ? AND id = ?", (owner, id)).fetchone()
        return Memory(*row) if row else None

    def list(self, owner: str, limit: int, offset: int, source: str | None = None) -> tuple["list[Memory]", int]:
        where, args = "owner_id = ?", [owner]
        if source is not None:
            where, args = f"{where} AND source = ?", [owner, source]
        with self._connect() as db:
            db.execute("BEGIN")  # The count and the page come from one snapshot.
            total = db.execute(f"SELECT COUNT(*) FROM memories WHERE {where}", args).fetchone()[0]
            rows = db.execute(
                f"SELECT {_COLUMNS} FROM memories WHERE {where} {_NEWEST_FIRST} LIMIT ? OFFSET ?",
                [*args, limit, offset],
            ).fetchall()
        return [Memory(*row) for row in rows], total

    def import_batch(self, owner: str, source: str, items: "list[NewMemory]") -> ImportResult:
        result = ImportResult(batch_id=uuid.uuid4().hex)
        metadata: dict[str, object] = {"source": source, "import_batch_id": result.batch_id, "imported_via": "mcp"}
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            for item in items:
                if self._insert(db, owner, source, uuid.uuid4().hex, item, metadata):
                    result.created += 1
                else:
                    result.duplicates += 1
            db.execute("COMMIT")
        return result

    def close(self) -> None:
        pass
