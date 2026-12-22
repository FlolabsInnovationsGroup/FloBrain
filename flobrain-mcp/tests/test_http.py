"""Real HTTP against `python -m flobrain_mcp` on a loopback port, and the stdio entry point."""

import asyncio
import json
import subprocess
import sys

import httpx2
import pytest
from conftest import (
    OTHER_TOKEN,
    RO_TOKEN,
    ROOT,
    RW_TOKEN,
    TOKENS,
    clean_env,
    error_text,
    payload,
    run_server,
)
from mcp import Client, StdioServerParameters
from mcp.client.oauth import BearerAuth

INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}},
}


@pytest.fixture(autouse=True)
def no_proxy(monkeypatch):
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")


@pytest.fixture
def server(tmp_path):
    with run_server(tmp_path, TOKENS=TOKENS) as running:
        yield running


def post(url, token=None, headers=None, body=INITIALIZE):
    send = {"Accept": "application/json, text/event-stream"} | (headers or {})
    if token is not None:
        send["Authorization"] = f"Bearer {token}"
    with httpx2.Client(trust_env=False, timeout=15) as http:
        return http.post(url, json=body, headers=send)


@pytest.mark.parametrize("mode", ["auto", "legacy"])
async def test_sdk_client_over_http(server, mode):
    async with Client(server.url, auth=BearerAuth(RW_TOKEN), mode=mode) as client:
        assert len((await client.list_tools()).tools) == 4
        results = payload(await client.call_tool("search", {"query": "jasmine tea"}))["results"]
        assert [r["id"] for r in results] == ["seed-test-user"]


def test_answers_are_plain_json_and_stateless(server):
    response = post(server.url, RW_TOKEN)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert "mcp-session-id" not in response.headers


@pytest.mark.parametrize("token", [None, "wrong-token", "test-rw-toke", RW_TOKEN + "x"])
def test_missing_or_wrong_token_is_401(server, token):
    response = post(server.url, token)
    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Bearer")


def test_token_is_only_read_from_the_authorization_header(server):
    assert post(f"{server.url}?token={RW_TOKEN}&access_token={RW_TOKEN}").status_code == 401
    assert post(server.url, headers={"Authorization": f"Basic {RW_TOKEN}"}).status_code == 401
    assert post(server.url, headers={"Authorization": "Bearer"}).status_code == 401
    assert post(server.url, headers={"Cookie": f"token={RW_TOKEN}"}).status_code == 401


async def test_two_owners_stay_isolated_and_read_token_cannot_write(server):
    item = {"content": "Synthetic HTTP fact about SECRETKITES", "title": "SECRETTITLE"}
    async with Client(server.url, auth=BearerAuth(RW_TOKEN)) as mine:
        report = payload(await mine.call_tool("import_memories", {"source": "claude", "memories": [item]}))
        assert report["created"] == 1
        new_id = payload(await mine.call_tool("search", {"query": "SECRETKITES"}))["results"][0]["id"]
    async with Client(server.url, auth=BearerAuth(OTHER_TOKEN)) as other:
        assert payload(await other.call_tool("search", {"query": "SECRETKITES"}))["results"] == []
        assert payload(await other.call_tool("list_memories", {}))["total"] == 0
        foreign = await other.call_tool("fetch", {"id": new_id})
        unknown = await other.call_tool("fetch", {"id": "nope"})
        assert error_text(foreign) == error_text(unknown)
    async with Client(server.url, auth=BearerAuth(RO_TOKEN)) as reader:
        assert payload(await reader.call_tool("fetch", {"id": new_id}))["title"] == "SECRETTITLE"
        refused = await reader.call_tool("import_memories", {"source": "claude", "memories": [{"content": "no"}]})
        assert "read-only" in error_text(refused)
        assert payload(await reader.call_tool("list_memories", {}))["total"] == 2

    log = server.log()
    assert "tool=import_memories owner=test-user outcome=ok" in log
    assert "tool=search owner=second-user outcome=ok" in log
    for secret in (RW_TOKEN, OTHER_TOKEN, RO_TOKEN, "SECRETKITES", "SECRETTITLE"):
        assert secret not in log


def test_disallowed_host_and_origin_are_refused(server):
    assert post(server.url, RW_TOKEN, {"Host": "evil.example"}).status_code == 421
    assert post(server.url, RW_TOKEN, {"Origin": "http://evil.example"}).status_code == 403
    assert post(server.url, RW_TOKEN, {"Origin": f"http://localhost:{server.port}"}).status_code == 200


def test_configured_host_and_origin_are_allowed(tmp_path):
    with run_server(
        tmp_path, TOKENS=TOKENS, ALLOWED_HOSTS="tunnel.example", ALLOWED_ORIGINS="https://client.example"
    ) as server:
        headers = {"Host": "tunnel.example", "Origin": "https://client.example"}
        assert post(server.url, RW_TOKEN, headers).status_code == 200
        assert post(server.url, RW_TOKEN, {"Host": "evil.example"}).status_code == 421


async def test_anonymous_mode_maps_to_the_demo_owner(tmp_path):
    with run_server(tmp_path, TOKENS=TOKENS, ALLOW_ANONYMOUS="true") as server:
        async with Client(server.url) as anonymous:
            listed = payload(await anonymous.call_tool("list_memories", {}))
            assert [m["id"] for m in listed["memories"]] == ["seed-demo"]
            assert (await anonymous.call_tool("fetch", {"id": "seed-test-user"})).is_error
        async with Client(server.url, auth=BearerAuth(RW_TOKEN)) as mine:
            assert payload(await mine.call_tool("fetch", {"id": "seed-test-user"}))["id"] == "seed-test-user"
        # A wrong token is not quietly downgraded to anonymous.
        assert post(server.url, "wrong-token").status_code == 401
        assert "owner=demo" in server.log()


@pytest.mark.parametrize("arguments", [[], ["--stdio"]])
def test_entry_point_refuses_an_unusable_configuration(tmp_path, arguments):
    variables = {"DATA_DIR": str(tmp_path)} | ({"STORE": "api"} if arguments else {})
    done = subprocess.run(
        [sys.executable, "-m", "flobrain_mcp", *arguments],
        cwd=ROOT, env=clean_env(**variables), capture_output=True, text=True, timeout=30,
    )
    assert done.returncode == 2
    assert "FLOBRAIN_MCP_TOKEN" in done.stderr
    assert done.stdout == ""


async def test_stdio_with_the_sdk_client(tmp_path):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "flobrain_mcp", "--stdio"],
        cwd=str(ROOT),
        env=clean_env(DATA_DIR=str(tmp_path), OWNER="demo"),
    )
    async with Client(params) as client:
        listed = payload(await client.call_tool("list_memories", {}))
    assert [m["id"] for m in listed["memories"]] == ["seed-demo"]


def test_stdio_keeps_stdout_for_the_protocol(tmp_path):
    requests = [
        INITIALIZE,
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "search", "arguments": {"query": "tea"}}},
    ]
    process = subprocess.Popen(
        [sys.executable, "-m", "flobrain_mcp", "--stdio"],
        cwd=ROOT, env=clean_env(DATA_DIR=str(tmp_path)), text=True, encoding="utf-8",
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=(tmp_path / "stderr.log").open("w"),
    )
    lines = []
    try:
        process.stdin.write("".join(json.dumps(r) + "\n" for r in requests))
        process.stdin.flush()
        # Closing stdin at once could cancel the call, so read both answers first.
        lines = [process.stdout.readline(), process.stdout.readline()]
        rest, _ = process.communicate(timeout=20)
        lines += rest.splitlines()
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
    messages = [json.loads(line) for line in lines if line.strip()]
    assert all(m["jsonrpc"] == "2.0" for m in messages)
    assert {m.get("id") for m in messages} >= {1, 2}
    assert "tool=search owner=test-user" in (tmp_path / "stderr.log").read_text()


def test_smoke_script_passes(server):
    done = subprocess.run(
        [sys.executable, "scripts/smoke.py", server.url, "--token", RW_TOKEN, "--other-token", OTHER_TOKEN],
        cwd=ROOT, env=clean_env(), capture_output=True, text=True, timeout=60,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "FAIL" not in done.stdout and "All checks passed" in done.stdout


@pytest.mark.parametrize("name", [["SECRETNAME"], {"SECRETNAME": 1}, "SECRETNAME\nforged line", None])
def test_odd_tool_name_is_refused_and_not_logged(server, name):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": {}}}
    answer = post(server.url, RW_TOKEN, body=body).json()
    assert answer["result"]["isError"] if isinstance(name, str) else answer["error"]["code"] == -32602
    log = server.log()
    assert "tool=unknown owner=test-user outcome=error" in log
    assert "SECRETNAME" not in log and "Traceback" not in log


async def test_parallel_calls_of_two_owners_do_not_mix(server):
    async with Client(server.url, auth=BearerAuth(RW_TOKEN)) as mine, Client(
        server.url, auth=BearerAuth(OTHER_TOKEN)
    ) as other:
        async def save(client, source, n):
            memories = [{"content": f"{source} fact {n}"}]
            payload(await client.call_tool("import_memories", {"source": source, "memories": memories}))

        await asyncio.gather(*(save(c, s, n) for n in range(15) for c, s in ((mine, "one"), (other, "two"))))
        for client, sources in ((mine, {"one", "seed"}), (other, {"two"})):
            page = payload(await client.call_tool("list_memories", {"limit": 50}))
            assert {m["source"] for m in page["memories"]} == sources
            assert page["total"] == 15 + ("seed" in sources)


def test_api_mode_refuses_a_malformed_token_with_401(tmp_path):
    with run_server(tmp_path, STORE="api", API_URL="http://127.0.0.1:9") as api:
        for value in (b"Bearer \xe9", b"Bearer a b"):
            assert post(api.url, headers={"Authorization": value}).status_code == 401
        # The backend is down, so nobody can say whether this one is good: not a 401.
        assert post(api.url, "well-formed").status_code == 503
        assert "well-formed" not in api.log()
