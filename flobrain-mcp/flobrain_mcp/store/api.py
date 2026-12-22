"""Store backed by the FloBrain backend's memory gateway endpoints (docs/backend-contract.md).

The caller's own credential is sent on, so the backend decides who the owner is; `owner` is not used here.
"""

import uuid
from collections.abc import Callable
from typing import Any
from urllib.parse import quote

import httpx

from .backend import (
    GATEWAY,
    BackendBusy,
    BackendClient,
    BackendUnavailable,
    CredentialRefused,
    json_object,
    unexpected_answer,
)
from .base import ImportResult, Memory, NewMemory, StoreError

_MAX_ID_CHARS = 200
# The backend indexes each memory before it answers: 25 of the longest ones take about 20 seconds, more under load.
IMPORT_SECONDS = 120.0


class ApiStore:
    def __init__(
        self,
        backend: BackendClient,
        token_provider: Callable[[], str | None],
        on_refused: Callable[[str], None] | None = None,
    ) -> None:
        """`token_provider` returns the current caller's backend credential.

        `on_refused` is told which credential the backend answered 401 for.
        """
        self._backend = backend
        self._token = token_provider
        self._on_refused = on_refused

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        token = self._token()
        if not token:
            raise StoreError("A FloBrain access token is required.")
        try:
            return self._backend.request(method, f"{GATEWAY}/{path}", token, **kwargs)
        except CredentialRefused:
            if self._on_refused:
                self._on_refused(token)
            raise

    def search(self, owner: str, query: str, limit: int) -> list[Memory]:
        # Characters that JSON or the backend refuses would otherwise fail the whole search.
        query = query.replace("\x00", " ").encode("utf-8", "replace").decode("utf-8").strip()
        if not query:
            return []
        data = json_object(self._request("POST", "search/", json={"q": query, "limit": limit}))
        return [_memory(row, score=_number(row.get("score"))) for row in _rows(data)]

    def get(self, owner: str, id: str) -> Memory | None:
        # "." and ".." would survive the encoding and change the path.
        if not id.strip(".") or len(id) > _MAX_ID_CHARS:
            return None
        response = self._request("GET", f"memories/{quote(id, safe='', errors='replace')}/")
        if response.status_code == 404:
            return None
        node = json_object(response)
        if not isinstance(node.get("content"), str):
            raise unexpected_answer()
        return _memory(node)

    def list(self, owner: str, limit: int, offset: int, source: str | None = None) -> tuple["list[Memory]", int]:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if source is not None:
            params["source"] = source
        data = json_object(self._request("GET", "memories/", params=params))
        return [_memory(row) for row in _rows(data)], _count(data, "total")

    def import_batch(self, owner: str, source: str, items: "list[NewMemory]") -> ImportResult:
        if not items:  # Every item was already rejected here, and the backend refuses an empty list.
            return ImportResult(batch_id=uuid.uuid4().hex)
        body = {
            "source": source,
            "via": "mcp",
            "memories": [
                {"content": i.content, "title": i.title, "type": i.memory_type, "importance": i.importance}
                for i in items
            ],
        }
        try:
            timeout = max(self._backend.timeout, IMPORT_SECONDS)
            response = self._request("POST", "import/", json=body, timeout=timeout)
            if response.status_code == 400:
                raise StoreError("FloBrain did not accept this import. Nothing was saved.")
            return _import_result(json_object(response), len(items))
        except BackendBusy:
            raise
        except BackendUnavailable:
            raise StoreError(
                "FloBrain did not confirm the import, so some memories may not be saved. "
                "Try again later; sending the same memories again is safe."
            ) from None

    def close(self) -> None:
        self._backend.close()


def _import_result(data: dict[str, Any], sent: int) -> ImportResult:
    batch_id, rejected = data.get("batch_id"), data.get("rejected")
    if not isinstance(batch_id, str) or not 0 < len(batch_id) <= 100 or not isinstance(rejected, list):
        raise unexpected_answer()
    result = ImportResult(batch_id, _count(data, "created"), _count(data, "duplicates"))
    for item in rejected:
        index = _count(item, "index") if isinstance(item, dict) else sent
        if index >= sent:
            raise unexpected_answer()
        # A fixed reason: the backend's own wording is not passed on, in case it repeats the text.
        result.failed[index] = "FloBrain did not accept this memory"
    return result


def _rows(data: dict[str, Any]) -> list[dict[str, Any]]:
    rows = data.get("results")
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise unexpected_answer()
    return rows


def _count(data: dict[str, Any], name: str) -> int:
    value = data.get(name)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise unexpected_answer()
    return value


def _number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise unexpected_answer()
    return float(value)


def _memory(node: dict[str, Any], score: float | None = None) -> Memory:
    texts = [node.get(name) for name in ("id", "title", "type", "created_at")]
    source = node.get("source")
    if not all(isinstance(text, str) for text in texts) or not (source is None or isinstance(source, str)):
        raise unexpected_answer()
    id, title, memory_type, created_at = texts
    return Memory(
        id=id,
        title=title or "untitled",
        content=node.get("content") or "",
        memory_type=memory_type,
        importance=_number(node.get("importance")),
        source=source,
        created_at=created_at,
        score=score,
    )
