"""The server in api mode, over HTTP in process, with the backend replaced by a fake httpx transport."""

import contextlib
import json

import httpx
import httpx2
import pytest
from conftest import error_text, make_settings, payload
from fake_backend import FakeBackend
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from flobrain_mcp.server import build_app

URL = "http://127.0.0.1:8765/mcp"
TOOLS = [
    ("search", {"query": "tea"}),
    ("fetch", {"id": "n1"}),
    ("list_memories", {}),
    ("import_memories", {"source": "claude", "memories": [{"content": "fact"}]}),
]


@pytest.fixture
def backend():
    fake = FakeBackend()
    fake.add("user-1", "n1", "Synthetic tea habit", "The fictional user drinks tea.", "claude", type="summary")
    fake.add("user-2", "n2", "Other tea", "Belongs to the second fictional user.")
    return fake


@pytest.fixture
def connect(tmp_path, backend):
    settings = make_settings(tmp_path, STORE="api", API_URL="http://backend.test")

    @contextlib.asynccontextmanager
    async def _connect(token, mode="auto"):
        app = build_app(settings, backend=backend.client())
        async with app.router.lifespan_context(app):
            async with httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app), headers={"Authorization": f"Bearer {token}"}
            ) as http:
                async with Client(streamable_http_client(URL, http_client=http), mode=mode) as client:
                    yield client

    return _connect


@pytest.mark.parametrize("mode", ["auto", "legacy"])
async def test_each_callers_token_is_forwarded_and_checked_once(connect, backend, mode):
    for user, id in (("user-1", "n1"), ("user-2", "n2")):
        token = backend.add_credential(user)
        backend.requests.clear()
        async with connect(token, mode) as client:
            assert payload(await client.call_tool("fetch", {"id": id}))["id"] == id
        assert {r.headers["authorization"] for r in backend.requests} == {f"Bearer {token}"}
        assert backend.paths() == ["GET whoami/", f"GET memories/{id}/"]


async def test_read_tools_map_backend_fields(connect, backend):
    async with connect(backend.add_credential("user-1")) as client:
        found = payload(await client.call_tool("search", {"query": "drinks"}))
        memory = payload(await client.call_tool("fetch", {"id": "n1"}))
        page = payload(await client.call_tool("list_memories", {"source": "Claude"}))
        other = payload(await client.call_tool("list_memories", {"source": "chatgpt"}))
        foreign = await client.call_tool("fetch", {"id": "n2"})
        missing = await client.call_tool("fetch", {"id": "zzz"})
    assert [r["id"] for r in found["results"]] == ["n1"]
    assert set(found["results"][0]) == {"id", "title", "url"}
    assert (memory["title"], memory["text"]) == ("Synthetic tea habit", "The fictional user drinks tea.")
    assert (memory["metadata"]["type"], memory["metadata"]["source"]) == ("summary", "claude")
    assert (page["total"], page["next_offset"], page["memories"][0]["source"]) == (1, None, "claude")
    assert (other["total"], other["memories"]) == (0, [])
    assert error_text(foreign) == error_text(missing)
    assert "No memory with this id." in error_text(missing)


async def test_import_is_one_request_with_gateway_and_backend_rejections(connect, backend):
    memories = [
        {"content": ""},
        {"content": "\u4e2d" * 10_000, "importance": 0.8},
        {"content": "refuse me SECRET"},
        {"content": "The fictional user  DRINKS tea."},
    ]
    async with connect(backend.add_credential("user-1")) as client:
        backend.requests.clear()
        report = payload(await client.call_tool("import_memories", {"source": "Claude", "memories": memories}))
    assert (report["batch_id"], report["received"], report["created"], report["duplicates"]) == ("batch-1", 4, 1, 1)
    # Positions are those of the caller's list, not of the shorter one the backend got.
    assert [r["index"] for r in report["rejected"]] == [0, 2]
    assert "SECRET" not in json.dumps(report)
    assert backend.paths() == ["POST import/"]
    body = json.loads(backend.requests[0].content)
    assert (body["source"], body["via"], len(body["memories"])) == ("claude", "mcp", 3)


async def test_read_only_credential_reads_but_does_not_write(connect, backend):
    async with connect(backend.add_credential("user-1", can_write=False)) as client:
        assert payload(await client.call_tool("search", {"query": "tea"}))["results"]
        backend.requests.clear()
        assert "read-only" in error_text(await client.call_tool(*TOOLS[3]))
    assert backend.requests == []


@pytest.mark.parametrize(("status", "message"), [(401, "sign in again"), (429, "Try again later"), (500, "Try again later")])
@pytest.mark.parametrize(("tool", "arguments"), TOOLS)
async def test_backend_failures_are_clean_tool_errors(connect, backend, caplog, status, message, tool, arguments):
    token = backend.add_credential("user-1")
    async with connect(token) as client:
        backend.answer = httpx.Response(status, text="BACKEND-INTERNAL-DETAIL Traceback")
        text = error_text(await client.call_tool(tool, arguments))
    assert message in text
    for leak in ("BACKEND-INTERNAL-DETAIL", "Traceback", token, "backend.test", "internal error"):
        assert leak not in text
    assert token not in caplog.text
