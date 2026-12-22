"""ApiStore against a fake backend that behaves like memory/views.py."""

import json

import httpx
import pytest

from flobrain_mcp.store import ApiStore, NewMemory, StoreError, content_hash_for

TOKEN = "backend-token"


class FakeBackend:
    def __init__(self) -> None:
        self.nodes: dict[str, dict] = {}
        self.saved: list[dict] = []
        self.requests: list[httpx.Request] = []
        self.fail_after: int | None = None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.headers.get("authorization") != f"Bearer {TOKEN}":
            return httpx.Response(401, json={"detail": "Authentication required."})
        path = request.url.path
        if path == "/api/memory/graph/":
            wanted = request.url.params.get("search", "").lower()
            nodes = [n for n in self.nodes.values() if wanted in n["name"].lower()]
            hidden = ("content", "is_excluded")
            return httpx.Response(
                200, json={"nodes": [{k: v for k, v in n.items() if k not in hidden} for n in nodes], "links": []}
            )
        if path == "/api/memory/save/":
            if self.fail_after is not None and len(self.saved) >= self.fail_after:
                raise httpx.ConnectError("down")
            body = json.loads(request.content)
            if body["content"] == "refuse me":
                return httpx.Response(400, json={"content": ["no"]})
            duplicate = content_hash_for(body["content"]) in {content_hash_for(s["content"]) for s in self.saved}
            self.saved.append(body)
            return httpx.Response(200, json={"status": "saved", "deduplicated": duplicate, "node_id": "n"})
        node = self.nodes.get(path.removeprefix("/api/memory/nodes/").rstrip("/"))
        return httpx.Response(200, json=node) if node else httpx.Response(404, json={"detail": "Node not found"})

    def add(self, id: str, name: str, created_at: str, **extra) -> None:
        self.nodes[id] = {
            "id": id,
            "name": name,
            "memory_type": "chunk",
            "relevance": 1.05,
            "created_at": created_at,
            "content": f"text of {name}",
            "is_excluded": False,
        } | extra


@pytest.fixture
def backend() -> FakeBackend:
    fake = FakeBackend()
    fake.add("a1", "Green tea habit", "2026-01-01T00:00:00+00:00")
    fake.add("b2", "Morning tea and running", "2026-01-02T00:00:00+00:00")
    fake.add("c3", "Running shoes", "2026-01-03T00:00:00+00:00")
    return fake


def store_for(backend: FakeBackend, token: str | None = TOKEN) -> ApiStore:
    return ApiStore("http://backend.test", lambda: token, transport=httpx.MockTransport(backend))


def test_search_falls_back_to_single_words_and_ranks(backend):
    assert [m.id for m in store_for(backend).search("x", "tea running", 20)] == ["b2", "c3", "a1"]
    assert [m.id for m in store_for(backend).search("x", "green tea", 1)] == ["a1"]


def test_get_maps_fields_and_hides_missing_and_excluded(backend):
    backend.add("d4", "Hidden", "2026-01-04T00:00:00+00:00", is_excluded=True)
    store = store_for(backend)
    memory = store.get("x", "a1")
    assert (memory.title, memory.content, memory.importance, memory.source) == (
        "Green tea habit", "text of Green tea habit", 1.05, None,
    )
    assert store.get("x", "nope") is None
    assert store.get("x", "d4") is None


@pytest.mark.parametrize("id", ["..", "../graph", "a/b", "a?x=1", ""])
def test_get_never_puts_an_odd_id_in_the_path(backend, id):
    assert store_for(backend).get("x", id) is None
    assert backend.requests == []


def test_list_is_newest_first_and_paged(backend):
    page, total = store_for(backend).list("x", limit=2, offset=1)
    assert ([m.id for m in page], total) == (["b2", "a1"], 3)
    with pytest.raises(StoreError, match="source"):
        store_for(backend).list("x", 20, 0, "claude")


def test_excluded_memories_are_left_out_of_search_and_list(backend):
    backend.add("d4", "Excluded tea secret", "2026-01-04T00:00:00+00:00", is_excluded=True)
    store = store_for(backend)
    assert {m.id for m in store.search("x", "tea", 20)} == {"a1", "b2"}
    assert [m.id for m in store.search("x", "tea", 1)] == ["b2"]
    first, total = store.list("x", limit=2, offset=0)
    second, _ = store.list("x", limit=2, offset=2)
    assert ([m.id for m in first], [m.id for m in second], total) == (["c3"], ["b2", "a1"], 4)


def test_import_sends_serializer_fields_and_counts(backend):
    items = [NewMemory("One fact", "One", "summary", 0.9), NewMemory("one  FACT", "Again"), NewMemory("refuse me", "No")]
    result = store_for(backend).import_batch("x", "claude", items)
    assert (result.created, result.duplicates, list(result.failed)) == (1, 1, [2])
    sent = backend.saved[0]
    assert sent == {
        "content": "One fact",
        "name": "One",
        "memory_type": "summary",
        "importance": 0.9,
        "metadata": {"source": "claude", "import_batch_id": result.batch_id, "imported_via": "mcp"},
    }
    assert len(json.dumps(sent["metadata"]).encode()) < 4096


def test_import_reports_what_was_saved_before_an_outage(backend):
    backend.fail_after = 1
    items = [NewMemory(f"fact {n}", "t") for n in range(4)]
    result = store_for(backend).import_batch("x", "claude", items)
    assert (result.created, sorted(result.failed)) == (1, [1, 2, 3])
    assert len(backend.requests) == 2  # It stops at the first failure.
    # The answer to the second request was lost, so it may have been saved; the others were never sent.
    assert result.failed[1].startswith("Not confirmed as saved")
    assert result.failed[2].startswith("Not sent")


@pytest.mark.parametrize("token", [None, "someone-else"])
def test_a_missing_or_refused_token_is_an_error(backend, token):
    with pytest.raises(StoreError) as error:
        store_for(backend, token).search("x", "tea", 5)
    assert "someone-else" not in str(error.value)


def test_no_cookie_is_carried_from_one_caller_to_the_next():
    cookies = []

    def handler(request):
        cookies.append(request.headers.get("cookie"))
        return httpx.Response(200, json={"nodes": []}, headers={"set-cookie": "sessionid=first-caller; Path=/"})

    tokens = iter(["first", "second"])
    store = ApiStore("http://backend.test", lambda: next(tokens), transport=httpx.MockTransport(handler))
    store.list("x", 1, 0)
    store.list("x", 1, 0)
    assert cookies == [None, None]


@pytest.mark.parametrize("answer", [{"nodes": None}, {"nodes": ["text"]}, {}, []])
def test_an_odd_graph_answer_is_a_store_error(answer):
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=answer))
    with pytest.raises(StoreError, match="unexpected answer"):
        ApiStore("http://backend.test", lambda: TOKEN, transport=transport).list("x", 1, 0)
