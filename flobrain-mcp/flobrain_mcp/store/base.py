"""The store interface and what both implementations share."""

import hashlib
import re
from dataclasses import dataclass, field
from typing import Protocol

_STOP_WORDS = frozenset(
    "a an and are about do does for how i in is it me my of on or s the to user was what when where which who with".split()
)


READ_ONLY = "This access token is read-only. Nothing was saved."


class StoreError(Exception):
    """A failure the caller may read. The message never contains memory text or a token."""


@dataclass(frozen=True)
class Memory:
    id: str
    title: str
    content: str
    memory_type: str
    importance: float
    source: str | None
    created_at: str
    score: float | None = None
    """How well it matches the search, 0 to 1, if the store says so."""


@dataclass(frozen=True)
class NewMemory:
    """An import item that has already been validated."""

    content: str
    title: str
    memory_type: str = "chunk"
    importance: float = 0.5


@dataclass
class ImportResult:
    batch_id: str
    created: int = 0
    duplicates: int = 0
    failed: dict[int, str] = field(default_factory=dict)
    """Position in the given items -> reason."""


class MemoryStore(Protocol):
    """Methods are synchronous and may be called from several threads at once."""

    def search(self, owner: str, query: str, limit: int) -> list[Memory]: ...

    def get(self, owner: str, id: str) -> Memory | None:
        """None both for an unknown id and for another owner's id."""
        ...

    def list(self, owner: str, limit: int, offset: int, source: str | None = None) -> tuple["list[Memory]", int]:
        """One page, newest first, and the total before paging. A page may leave out rows the caller may not see."""
        ...

    def import_batch(self, owner: str, source: str, items: "list[NewMemory]") -> ImportResult: ...

    def close(self) -> None: ...


def content_hash_for(content: str) -> str:
    """Same result as `content_hash_for` in the backend's memory/sorter.py."""
    return hashlib.sha256(" ".join(content.split()).lower().encode("utf-8")).hexdigest()


def query_terms(query: str) -> list[str]:
    """Distinct lower-case words, without common ones unless there is nothing else."""
    words = list(dict.fromkeys(re.findall(r"\w+", query.lower())))
    return [word for word in words if word not in _STOP_WORDS] or words


def overlap_score(terms: list[str], title: str, content: str) -> int:
    """How many terms occur; a term in the title counts double. Short terms must match a whole word."""

    def count(text: str) -> int:
        lowered = text.lower()
        words = set(re.findall(r"\w+", lowered))
        return sum(term in words or (len(term) > 2 and term in lowered) for term in terms)

    return 2 * count(title) + count(content)
