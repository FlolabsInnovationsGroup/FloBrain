"""Credential check, rate limit, body limit, health check, public address and proxy headers."""

import asyncio
import contextlib
import json
import logging

import httpx
import httpx2
import pytest
from conftest import RO_TOKEN, RW_TOKEN, TOKENS, error_text, make_settings, payload
from fake_backend import FakeBackend
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from starlette.responses import JSONResponse
from starlette.routing import Route

from flobrain_mcp.auth import READ_SCOPE, READ_WRITE, BackendTokenVerifier
from flobrain_mcp.limits import RateLimiter, TurnTaker
from flobrain_mcp.server import MAX_BODY_BYTES, build_app
from flobrain_mcp.store.backend import BackendUnavailable

LOCAL = "http://127.0.0.1:8765"
LIST_TOOLS = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}


def call_body(tool, **arguments):
    return {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


@contextlib.asynccontextmanager
async def serve(app, client=("127.0.0.1", 5000)):
    async with app.router.lifespan_context(app):
        async with httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app, client=client), base_url=LOCAL,
            headers={"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25"},
        ) as http:
            yield http


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


# Credential check


async def test_verifier_maps_the_owner_and_scopes():
    backend = FakeBackend()
    verifier = BackendTokenVerifier(backend.client())
    writer = await verifier.verify_token(backend.add_credential("user-1"))
    reader = await verifier.verify_token(backend.add_credential("user-1", can_write=False))
    assert (writer.subject, tuple(writer.scopes)) == ("user-1", READ_WRITE)
    assert (reader.subject, tuple(reader.scopes)) == ("user-1", (READ_SCOPE,))


async def test_a_good_answer_is_kept_sixty_seconds_and_a_bad_one_ten():
    backend, clock = FakeBackend(), Clock()
    verifier = BackendTokenVerifier(backend.client(), clock=clock)
    token = backend.add_credential("user-1")
    assert await verifier.verify_token(token)
    del backend.credentials[token]  # Revoked.
    clock.now += 59.9
    assert await verifier.verify_token(token) and len(backend.requests) == 1
    clock.now += 0.1
    assert await verifier.verify_token(token) is None and len(backend.requests) == 2
    backend.credentials[token] = ("user-1", True)
    clock.now += 9.9
    assert await verifier.verify_token(token) is None and len(backend.requests) == 2
    clock.now += 0.1
    assert await verifier.verify_token(token) and len(backend.requests) == 3


async def test_the_cache_is_bounded_holds_no_plain_credential_and_bad_ones_do_not_evict_good_ones():
    backend = FakeBackend()
    verifier = BackendTokenVerifier(backend.client(), max_entries=3)
    good = backend.add_credential("user-1")
    await verifier.verify_token(good)
    for n in range(10):
        assert await verifier.verify_token(f"made-up-{n}") is None
    assert (len(verifier._good._entries), len(verifier._bad._entries)) == (1, 3)
    assert all(len(key) == 32 for key in [*verifier._good._entries, *verifier._bad._entries])
    assert good not in repr(vars(verifier._good))
    backend.requests.clear()
    assert await verifier.verify_token(good) and backend.requests == []


async def test_a_malformed_credential_is_not_sent_to_the_backend():
    backend = FakeBackend()
    for token in ("a b", "", "caf\u00e9", "a\nb"):
        assert await BackendTokenVerifier(backend.client()).verify_token(token) is None
    assert backend.requests == []


@pytest.mark.parametrize(
    "answer",
    [httpx.ConnectError("x"), httpx.Response(500), httpx.Response(429), httpx.Response(404), httpx.Response(200, json=[]),
     httpx.Response(200, json={"user_id": 5, "can_write": True}), httpx.Response(200, json={"user_id": "u"}),
     httpx.Response(200, json={"user_id": "u\nforged log line", "can_write": True})],
)
async def test_an_unclear_answer_is_neither_good_nor_bad_nor_kept(answer):
    backend = FakeBackend()
    token = backend.add_credential("user-1")
    verifier = BackendTokenVerifier(backend.client())
    backend.whoami_answer = answer
    with pytest.raises(BackendUnavailable):
        await verifier.verify_token(token)
    backend.whoami_answer = None
    assert await verifier.verify_token(token)


@pytest.fixture
def api(tmp_path):
    backend = FakeBackend()
    settings = make_settings(tmp_path, STORE="api", API_URL="http://backend.test")
    return backend, build_app(settings, backend=backend.client())


async def test_unknown_credential_is_401_with_a_challenge(api):
    backend, app = api
    async with serve(app) as http:
        for headers in ({}, bearer("made-up")):
            response = await http.post("/mcp", json=LIST_TOOLS, headers=headers)
            assert response.status_code == 401
            assert response.headers["www-authenticate"].startswith("Bearer")
        response = await http.post("/mcp", json=LIST_TOOLS, headers=bearer(backend.add_credential("user-1")))
        assert response.status_code == 200


async def test_a_401_during_a_tool_call_makes_the_next_request_a_401(api):
    backend, app = api
    token = backend.add_credential("user-1")
    async with serve(app) as http:
        assert (await http.post("/mcp", json=LIST_TOOLS, headers=bearer(token))).status_code == 200
        del backend.credentials[token]
        # The cached answer still lets this one in, and the backend refuses the call itself.
        refused = await http.post("/mcp", json=call_body("search", query="tea"), headers=bearer(token))
        assert refused.status_code == 200 and "sign in again" in refused.json()["result"]["content"][0]["text"]
        assert (await http.post("/mcp", json=LIST_TOOLS, headers=bearer(token))).status_code == 401


async def test_backend_outage_during_the_check_is_503_not_401(api, caplog):
    backend, app = api
    token = backend.add_credential("user-1")
    backend.whoami_answer = httpx.ReadTimeout("x")
    async with serve(app) as http:
        response = await http.post("/mcp", json=LIST_TOOLS, headers=bearer(token))
        assert (response.status_code, response.headers["retry-after"]) == (503, "5")
        assert "www-authenticate" not in response.headers
        assert (await http.get("/healthz")).status_code == 200
    assert "could not be checked" in caplog.text and token not in caplog.text


# Rate limit


def test_the_window_slides_per_caller():
    clock = Clock()
    limiter = RateLimiter(2, clock)
    assert limiter.check("a") == 0
    clock.now += 30
    assert (limiter.check("a"), limiter.check("a"), limiter.check("b")) == (0, 30, 0)
    clock.now += 29.5
    assert limiter.check("a") == 1
    clock.now += 0.5
    assert (limiter.check("a"), limiter.check("a")) == (0, 30)


def test_idle_callers_are_forgotten(monkeypatch):
    monkeypatch.setattr("flobrain_mcp.limits._SWEEP_AT", 3)
    clock = Clock()
    limiter = RateLimiter(2, clock)
    for caller in "abc":
        limiter.check(caller)
    clock.now += 60
    limiter.check("d")
    assert set(limiter._calls) == {"d"}


def test_a_flood_of_new_callers_does_not_sweep_on_every_call(monkeypatch):
    monkeypatch.setattr("flobrain_mcp.limits._SWEEP_AT", 3)
    limiter = RateLimiter(2, Clock())
    limiter._sweep_at, sweeps = 3, set()
    for n in range(100):
        limiter.check(str(n))
        sweeps.add(limiter._sweep_at)
    assert len(limiter._calls) == 100 and len(sweeps) < 8


async def test_a_caller_waits_for_a_turn_and_is_forgotten_afterwards():
    turns, running, most = TurnTaker(2), 0, 0

    async def work(caller):
        nonlocal running, most
        async with turns.turn(caller):
            running += 1
            most = max(most, running)
            await asyncio.sleep(0.01)
            running -= 1

    await asyncio.gather(*(work("a") for _ in range(6)))
    assert most == 2 and turns._callers == {}
    task = asyncio.gather(*(work("a") for _ in range(6)))
    await asyncio.sleep(0.005)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert turns._callers == {}


@pytest.mark.parametrize("mode", ["auto", "legacy"])
async def test_calls_over_the_limit_get_a_tool_error(tmp_path, caplog, mode):
    caplog.set_level(logging.INFO, logger="flobrain_mcp")
    app = build_app(make_settings(tmp_path, TOKENS=f"{RW_TOKEN}=one,{RO_TOKEN}=two", RATE_LIMIT="2"))
    async with app.router.lifespan_context(app):
        for token in (RW_TOKEN, RO_TOKEN):  # Each caller has a limit of its own.
            async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), headers=bearer(token)) as http:
                async with Client(streamable_http_client(f"{LOCAL}/mcp", http_client=http), mode=mode) as client:
                    payload(await client.call_tool("list_memories", {}))
                    assert (await client.call_tool("list_memories", {"limit": 500})).is_error  # Counts too.
                    text = error_text(await client.call_tool("list_memories", {}))
                    assert "at most 2 per minute" in text and "Try again in" in text
                    assert (await client.list_tools()).tools  # Only tool calls are limited.
    assert "outcome=error" in caplog.text and "rate_limited=1" in caplog.text


# Body limit and health check


@pytest.fixture
def local_app(tmp_path):
    return build_app(make_settings(tmp_path, TOKENS=TOKENS))


async def test_a_body_over_one_megabyte_is_413(local_app):
    headers = bearer(RW_TOKEN) | {"Content-Type": "application/json"}
    body = json.dumps(LIST_TOOLS).encode()

    async def chunks():  # No Content-Length.
        for _ in range(3):
            yield b" " * (MAX_BODY_BYTES // 2)

    async with serve(local_app) as http:
        exact = await http.post("/mcp", content=body.ljust(MAX_BODY_BYTES), headers=headers)
        over = await http.post("/mcp", content=body.ljust(MAX_BODY_BYTES + 1), headers=headers)
        streamed = await http.post("/mcp", content=chunks(), headers=headers)
    assert (MAX_BODY_BYTES, exact.status_code, over.status_code, streamed.status_code) == (1048576, 200, 413, 413)


async def test_healthz_needs_no_token_and_no_known_host(local_app):
    async with serve(local_app) as http:
        for headers in ({}, {"Host": "10.1.2.3:9999"}):
            response = await http.get("/healthz", headers=headers)
            assert (response.status_code, response.json()) == (200, {"status": "ok"})
        assert (await http.post("/healthz")).status_code == 405


# Public address and proxy headers


async def test_the_public_address_is_an_accepted_host_and_origin(tmp_path, caplog):
    app = build_app(make_settings(tmp_path, TOKENS=TOKENS, PUBLIC_URL="https://Memory.example.com/"))
    assert "local store is for testing" in caplog.text

    async def status(host, origin=None):
        headers = bearer(RW_TOKEN) | {"Host": host} | ({"Origin": origin} if origin else {})
        return (await http.post("/mcp", json=LIST_TOOLS, headers=headers)).status_code

    async with serve(app) as http:
        assert await status("memory.example.com", "https://memory.example.com") == 200
        assert await status("memory.example.com", "http://memory.example.com") == 403
        assert await status("other.example.com") == 421


@pytest.mark.parametrize("variables", [{}, {"PUBLIC_URL": "http://localhost:8765"}, {"PUBLIC_URL": "https://127.0.0.1"}])
def test_no_local_store_warning_on_this_machine(tmp_path, caplog, variables):
    build_app(make_settings(tmp_path, TOKENS=TOKENS, **variables))
    assert caplog.text == ""


@pytest.mark.parametrize(
    ("trust", "peer", "forwarded", "seen"),
    [
        ("false", "10.0.0.2", "203.0.113.9", ["10.0.0.2", "http"]),
        ("true", "10.0.0.2", "203.0.113.9", ["203.0.113.9", "https"]),
        # What the client itself put in the header comes first and is not believed.
        ("true", "10.0.0.2", "198.51.100.1, 203.0.113.9, 10.0.0.7", ["203.0.113.9", "https"]),
        ("true", "203.0.113.5", "198.51.100.1", ["203.0.113.5", "http"]),
    ],
)
async def test_forwarded_headers_are_read_only_when_trusted(tmp_path, trust, peer, forwarded, seen):
    app = build_app(make_settings(tmp_path, TOKENS=TOKENS, TRUST_PROXY=trust))
    app.router.routes.append(Route("/who", lambda r: JSONResponse([r.client.host, r.url.scheme])))
    async with serve(app, client=(peer, 5000)) as http:
        response = await http.get("/who", headers={"X-Forwarded-For": forwarded, "X-Forwarded-Proto": "https"})
    assert response.json() == seen
