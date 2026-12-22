"""The server in api mode, over HTTP in process, with the backend replaced by a fake httpx transport."""

import contextlib
import functools
import json

import httpx
import httpx2
import pytest
from conftest import error_text, make_settings, payload
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

import flobrain_mcp.server
from flobrain_mcp.server import build_app
from flobrain_mcp.store import ApiStore

NODE = {
    "id": "n1",
    "name": "Synthetic tea habit",
    "memory_type": "summary",
    "relevance": 0.7,
    "created_at": "2026-01-01T00:00:00+00:00",
    "content": "The fictional user drinks tea.",
    "is_excluded": False,
}


class Backend:
    def __init__(self):
        self.requests: list[httpx.Request] = []
        self.status: int | None = None

    def __call__(self, request):
        self.requests.append(request)
        if self.status:
            return httpx.Response(self.status, text="BACKEND-INTERNAL-DETAIL Traceback")
        path = request.url.path
        if path == "/api/memory/graph/":
            return httpx.Response(200, json={"nodes": [NODE], "links": []})
        if path == "/api/memory/save/":
            return httpx.Response(200, json={"status": "saved", "deduplicated": False, "node_id": "n2"})
        if path == "/api/memory/nodes/n1/":
            return httpx.Response(200, json=NODE)
        return httpx.Response(404, json={"detail": "Node not found"})


@pytest.fixture
def backend(monkeypatch):
    """The server builds its own ApiStore, including its token provider; only the transport is replaced."""
    fake = Backend()
    monkeypatch.setattr(
        flobrain_mcp.server, "ApiStore", functools.partial(ApiStore, transport=httpx.MockTransport(fake))
    )
    return fake


@pytest.fixture
def connect(tmp_path, backend):
    settings = make_settings(tmp_path, STORE="api", API_URL="http://backend.test")

    @contextlib.asynccontextmanager
    async def _connect(token="caller-jwt-one", mode="auto"):
        app = build_app(settings)
        async with app.router.lifespan_context(app):
            async with httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app), headers={"Authorization": f"Bearer {token}"}
            ) as http:
                transport = streamable_http_client("http://127.0.0.1:8765/mcp", http_client=http)
                async with Client(transport, mode=mode) as client:
                    yield client

    return _connect


@pytest.mark.parametrize("mode", ["auto", "legacy"])
async def test_each_callers_token_is_forwarded(connect, backend, mode):
    for token in ("caller-jwt-one", "caller-jwt-two"):
        backend.requests.clear()
        async with connect(token, mode) as client:
            payload(await client.call_tool("fetch", {"id": "n1"}))
        assert [r.headers["authorization"] for r in backend.requests] == [f"Bearer {token}"]


async def test_read_tools_map_backend_fields(connect):
    async with connect() as client:
        found = payload(await client.call_tool("search", {"query": "tea"}))
        memory = payload(await client.call_tool("fetch", {"id": "n1"}))
        page = payload(await client.call_tool("list_memories", {}))
        missing = await client.call_tool("fetch", {"id": "zzz"})
    assert found["results"][0]["id"] == "n1"
    assert (memory["title"], memory["text"]) == (NODE["name"], NODE["content"])
    assert memory["metadata"] == {
        "type": "summary", "importance": 0.7, "source": None, "created_at": NODE["created_at"],
    }
    assert (page["total"], page["next_offset"], page["memories"][0]["id"]) == (1, None, "n1")
    assert "No memory with this id" in error_text(missing)


async def test_paging_goes_on_past_a_page_of_excluded_memories(connect, backend, monkeypatch):
    nodes = [NODE | {"id": f"n{i}", "name": f"Name {i}", "is_excluded": i < 2} for i in range(4)]

    def answer(self, request):
        if request.url.path == "/api/memory/graph/":
            return httpx.Response(200, json={"nodes": [{**n, "created_at": str(9 - i)} for i, n in enumerate(nodes)]})
        return httpx.Response(200, json=nodes[int(request.url.path.rstrip("/")[-1])])

    monkeypatch.setattr(Backend, "__call__", answer)
    async with connect() as client:
        first = payload(await client.call_tool("list_memories", {"limit": 2}))
        rest = payload(await client.call_tool("list_memories", {"limit": 2, "offset": first["next_offset"]}))
    assert (first["memories"], first["next_offset"]) == ([], 2)
    assert ([m["id"] for m in rest["memories"]], rest["next_offset"]) == (["n2", "n3"], None)


async def test_import_sends_the_save_payload(connect, backend):
    async with connect() as client:
        report = payload(
            await client.call_tool(
                "import_memories",
                {"source": "Claude", "memories": [{"content": "\u4e2d" * 10_000, "importance": 0.8}]},
            )
        )
    assert (report["created"], report["rejected"]) == (1, [])
    (request,) = backend.requests
    assert (request.method, request.url.path) == ("POST", "/api/memory/save/")
    body = json.loads(request.content)
    assert set(body) == {"content", "name", "memory_type", "importance", "metadata"}
    assert (body["memory_type"], body["importance"]) == ("chunk", 0.8)
    assert 0 < len(body["name"]) <= 255
    assert body["metadata"] == {"source": "claude", "import_batch_id": report["batch_id"], "imported_via": "mcp"}
    assert len(json.dumps(body["metadata"]).encode()) < 4096


@pytest.mark.parametrize("status", [401, 500])
@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("search", {"query": "tea"}),
        ("fetch", {"id": "n1"}),
        ("list_memories", {}),
        ("import_memories", {"source": "claude", "memories": [{"content": "fact"}]}),
    ],
)
async def test_backend_failures_are_clean_tool_errors(connect, backend, caplog, status, tool, arguments):
    backend.status = status
    async with connect() as client:
        text = error_text(await client.call_tool(tool, arguments))
    assert ("access token" if status == 401 else "not available") in text
    for leak in ("BACKEND-INTERNAL-DETAIL", "Traceback", "caller-jwt", "backend.test"):
        assert leak not in text
    assert "caller-jwt" not in caplog.text and "internal error" not in text


async def test_source_filter_is_a_clear_error_in_api_mode(connect):
    async with connect() as client:
        assert "source" in error_text(await client.call_tool("list_memories", {"source": "claude"}))
