"""Store backed by the FloBrain REST API.

The caller's own access token is sent on, so the backend decides who the owner is; `owner` is not used here.

What the backend does not offer today:
- the graph endpoint matches titles only, so search does not look inside memory text;
- no endpoint returns metadata, so `source` is unknown on read and cannot be used as a filter;
- the graph endpoint does not say which memories the user excluded, and a title can be the start of the
  text. So every search hit and list row is looked up on its own before it is returned, and excluded ones
  are dropped. That costs one more request per row until the endpoint returns or filters `is_excluded`.
"""

import re
import uuid
from collections.abc import Callable
from http.cookiejar import CookieJar, DefaultCookiePolicy
from typing import Any

import httpx

from .base import ImportResult, Memory, NewMemory, StoreError, overlap_score, query_terms

_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_MAX_TERM_REQUESTS = 5
_UNAVAILABLE = "The FloBrain API is not available. Try again later."
_UNEXPECTED = "The FloBrain API sent an unexpected answer."


class ApiStore:
    def __init__(
        self,
        base_url: str,
        token_provider: Callable[[], str | None],
        transport: httpx.BaseTransport | None = None,
        timeout: float = 15.0,
    ) -> None:
        """`token_provider` returns the current caller's token. Tests pass an `httpx.MockTransport`."""
        self._token = token_provider
        # All callers share this client, so it must keep no cookies: one caller's session cookie would
        # otherwise be sent with the next caller's request.
        no_cookies = CookieJar(DefaultCookiePolicy(allowed_domains=[]))
        self._http = httpx.Client(base_url=base_url, transport=transport, timeout=timeout, cookies=no_cookies)

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        token = self._token()
        if not token:
            raise StoreError("A FloBrain access token is required.")
        try:
            response = self._http.request(method, path, headers={"Authorization": f"Bearer {token}"}, **kwargs)
        except httpx.HTTPError:
            # `from None`: the original can carry the URL, which holds the search text.
            raise StoreError(_UNAVAILABLE) from None
        if response.status_code in (401, 403):
            raise StoreError("FloBrain did not accept the access token. Reconnect with a new one.")
        if response.status_code >= 500 or response.status_code == 429:
            raise StoreError(_UNAVAILABLE)
        return response

    def _json(self, response: httpx.Response) -> dict[str, Any]:
        try:
            data = response.json() if response.status_code == 200 else None
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise StoreError(_UNEXPECTED)
        return data

    def _graph(self, search: str | None = None) -> list[Memory]:
        params = {"search": search} if search else {}
        data = self._json(self._request("GET", "/api/memory/graph/", params=params))
        nodes = data.get("nodes")
        if not isinstance(nodes, list):
            raise StoreError(_UNEXPECTED)
        return [_memory(node) for node in nodes]

    def search(self, owner: str, query: str, limit: int) -> list[Memory]:
        terms = query_terms(query)
        if not terms:
            return []
        found = {memory.id: memory for memory in self._graph(query.strip())}
        exact = set(found)
        # The backend looks for the whole phrase, so also ask for its longest words one by one.
        if len(found) < limit:
            for term in sorted(terms, key=len, reverse=True)[:_MAX_TERM_REQUESTS]:
                if term != query.strip().lower():
                    found |= {memory.id: memory for memory in self._graph(term)}
        ranked = sorted(found.values(), key=lambda m: m.created_at, reverse=True)
        ranked.sort(key=lambda m: (m.id in exact, overlap_score(terms, m.title, "")), reverse=True)
        shared: list[Memory] = []
        for candidate in ranked[: 2 * limit]:  # Bounded, in case most matches are excluded.
            if len(shared) == limit:
                break
            if memory := self.get(owner, candidate.id):
                shared.append(memory)
        return shared

    def get(self, owner: str, id: str) -> Memory | None:
        # Checked first, so an id can never change the path of the request.
        if not _ID.fullmatch(id):
            return None
        response = self._request("GET", f"/api/memory/nodes/{id}/")
        if response.status_code == 404:
            return None
        node = self._json(response)
        return None if node.get("is_excluded") else _memory(node)

    def list(self, owner: str, limit: int, offset: int, source: str | None = None) -> tuple["list[Memory]", int]:
        if source is not None:
            raise StoreError("The FloBrain API cannot filter by source yet. Call list_memories without source.")
        memories = sorted(self._graph(), key=lambda m: (m.created_at, m.id), reverse=True)
        page = [self.get(owner, memory.id) for memory in memories[offset : offset + limit]]
        # `total` and offsets count excluded memories too, so a page can be shorter than `limit`.
        return [memory for memory in page if memory], len(memories)

    def import_batch(self, owner: str, source: str, items: "list[NewMemory]") -> ImportResult:
        result = ImportResult(batch_id=uuid.uuid4().hex)
        metadata = {"source": source, "import_batch_id": result.batch_id, "imported_via": "mcp"}
        for position, item in enumerate(items):
            body = {
                "content": item.content,
                "name": item.title,
                "memory_type": item.memory_type,
                "importance": item.importance,
                "metadata": metadata,
            }
            try:
                response = self._request("POST", "/api/memory/save/", json=body)
                if response.status_code == 400:
                    result.failed[position] = "FloBrain did not accept this memory"
                    continue
                saved = self._json(response)
            except StoreError as error:
                if not result.created and not result.duplicates:
                    raise
                # Some are saved already: report them, and do not wait for a timeout on each of the rest.
                # The item that failed may have been saved before its answer was lost.
                result.failed[position] = f"Not confirmed as saved: {error}"
                result.failed |= {rest: f"Not sent: {error}" for rest in range(position + 1, len(items))}
                break
            if saved.get("deduplicated"):
                result.duplicates += 1
            else:
                result.created += 1
        return result

    def close(self) -> None:
        self._http.close()


def _memory(node: dict[str, Any]) -> Memory:
    try:
        return Memory(
            id=str(node["id"]),
            title=str(node.get("name") or "untitled"),
            content=str(node.get("content") or ""),
            memory_type=str(node["memory_type"]),
            importance=float(node["relevance"]),
            source=None,
            created_at=str(node.get("created_at") or ""),
        )
    except (KeyError, TypeError, ValueError):
        raise StoreError(_UNEXPECTED) from None
