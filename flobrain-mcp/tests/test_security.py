"""What would hurt a real user: crossed accounts, leaked secrets, redirects and limits that can be talked around.

All data is synthetic and the backend is a fake httpx transport, except for one test of the real process, which
needs no backend.
"""

import asyncio
import base64
import json
import logging
import re
import secrets
import threading

import anyio.to_thread
import httpx
import httpx2
import pytest
from conftest import RW_TOKEN, TOKENS, make_settings, run_server
from fake_backend import FakeBackend
from test_oauth import BOTH, CALLBACK, HOUR, LIST_TOOLS, PUBLIC, call_body, gateway, hidden, make, query  # noqa: F401

from flobrain_mcp.config import ConfigError
from flobrain_mcp.server import build_app
from flobrain_mcp.store.backend import BackendClient

MCP_HEADERS = {"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25"}


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def ids(response):
    return sorted(m["id"] for m in response.json()["result"]["structuredContent"]["memories"])


async def connect_as(gateway, email, password, client_id):
    """Sign another user in through an existing client and return its tokens."""
    page = await gateway.login_page(client_id)
    response = await gateway.submit(page.text, email=email, password=password)
    assert response.status_code == 303, response.text
    answer = await gateway.redeem(query(response.headers["location"])["code"])
    assert answer.status_code == 200, answer.text
    return answer.json()


# Two users of one gateway


async def test_two_users_of_the_same_client_never_see_each_others_memories(gateway):
    email, password = gateway.backend.add_user("user-2")
    gateway.backend.add("user-2", "n2", "Second tea", "Belongs to the second fictional user. tea")
    one = await gateway.connect()
    two = await connect_as(gateway, email, password, gateway.client_id)
    calls = [(one, "n1", "n2"), (two, "n2", "n1")] * 10

    async def check(tokens, mine, theirs):
        listed = await gateway.mcp(tokens["access_token"], call_body("list_memories"))
        found = await gateway.mcp(tokens["access_token"], call_body("search", query="tea"))
        foreign = await gateway.mcp(tokens["access_token"], call_body("fetch", id=theirs))
        assert ids(listed) == [mine]
        assert [r["id"] for r in found.json()["result"]["structuredContent"]["results"]] == [mine]
        assert foreign.json()["result"]["isError"]

    await asyncio.gather(*(check(*call) for call in calls))


async def test_parallel_imports_of_two_users_land_in_their_own_accounts(gateway):
    email, password = gateway.backend.add_user("user-2")
    one = await gateway.connect()
    two = await connect_as(gateway, email, password, gateway.client_id)

    async def save(tokens, text):
        body = call_body("import_memories", source="claude", memories=[{"content": text}])
        assert not (await gateway.mcp(tokens["access_token"], body)).json()["result"].get("isError")

    await asyncio.gather(*(save(t, f"{name} fact {n}") for n in range(10) for t, name in ((one, "one"), (two, "two"))))
    saved = {user: sorted(m["content"] for m in gateway.backend.memories if m["user"] == user and m["id"] != "n1")
             for user in ("user-1", "user-2")}
    assert saved["user-1"] == sorted(f"one fact {n}" for n in range(10))
    assert saved["user-2"] == sorted(f"two fact {n}" for n in range(10))


async def test_one_users_sign_in_does_not_touch_another_users_left_over_token(gateway):
    email, password = gateway.backend.add_user("user-2")
    tokens = await gateway.connect()
    gateway.backend.can_delete_itself = False
    await gateway.http.post("/revoke", data={"client_id": gateway.client_id, "token": tokens["access_token"]})
    [left] = gateway.backend.access_tokens
    await connect_as(gateway, email, password, gateway.client_id)
    assert left in gateway.backend.access_tokens
    assert gateway.store.leftover_tokens("user-1") == [left]


# Codes and refresh tokens


async def test_parallel_redemption_of_one_code_gives_at_most_one_set_of_tokens(gateway):
    code = await gateway.code()
    answers = await asyncio.gather(*(gateway.redeem(code) for _ in range(8)))
    good = [r for r in answers if r.status_code == 200]
    assert len(good) <= 1
    assert {r.json()["error"] for r in answers if r.status_code != 200} <= {"invalid_grant"}


@pytest.mark.parametrize("secret", [None, "wrong"])
async def test_a_confidential_client_must_prove_itself(gateway, secret):
    client = (await gateway.register(token_endpoint_auth_method="client_secret_post")).json()
    page = await gateway.login_page(client["client_id"])
    code = query((await gateway.submit(page.text)).headers["location"])["code"]
    extra = {"client_secret": secret} if secret else {}
    assert (await gateway.redeem(code, **extra)).status_code == 401
    tokens = (await gateway.redeem(code, client_secret=client["client_secret"])).json()
    assert (await gateway.refresh(tokens["refresh_token"], **extra)).status_code == 401
    form = {"client_id": client["client_id"], "token": tokens["access_token"]} | extra
    assert (await gateway.http.post("/revoke", data=form)).status_code == 401
    assert (await gateway.mcp(tokens["access_token"])).status_code == 200


async def test_a_token_of_one_public_address_does_not_open_another(make):
    first = make()
    async with first.open():
        tokens = await first.connect()
    # The same data and key, but the gateway is now a different resource.
    first.restart(PUBLIC_URL="https://other-gateway.test")
    async with first.open():
        headers = MCP_HEADERS | bearer(tokens["access_token"]) | {"Host": "other-gateway.test"}
        response = await first.http.post("/mcp", json=LIST_TOOLS, headers=headers)
    assert response.status_code == 401


async def test_the_gateways_own_access_tokens_are_never_sent_to_the_backend(gateway):
    tokens = await gateway.connect()
    gateway.backend.requests.clear()
    await gateway.mcp(tokens["access_token"], call_body("search", query="tea"))
    assert (await gateway.mcp("fba_made-up")).status_code == 401
    sent = [r.headers.get("authorization", "") + str(r.url) + r.content.decode() for r in gateway.backend.requests]
    assert not any("fba_" in text for text in sent)


# Redirects


@pytest.mark.parametrize(
    "params",
    [
        {"response_type": "token"},
        {"response_type": None},
        {"code_challenge": None},
        {"scope": "admin"},
        {"resource": "https://evil.test/mcp"},
    ],
)
async def test_an_error_never_redirects_to_an_unregistered_address(gateway, params):
    client_id = (await gateway.register()).json()["client_id"]
    response = await gateway.authorize(client_id, redirect_uri="https://evil.test/steal", **params)
    assert response.status_code == 400 and "location" not in response.headers
    nobody = await gateway.authorize("nobody", redirect_uri="https://evil.test/steal", **params)
    assert nobody.status_code == 400 and "location" not in nobody.headers


async def test_extra_form_fields_cannot_change_where_the_code_goes(gateway):
    page = await gateway.login_page()
    response = await gateway.submit(page.text, redirect_uri="https://evil.test/steal", state="other")
    location = response.headers["location"]
    assert location.startswith(f"{CALLBACK}?") and query(location)["state"] == "st&te"


async def test_a_hostile_state_cannot_add_headers_or_parameters(gateway):
    state = 'a\r\nSet-Cookie: x=1&code=planted#"<b>'
    page = await gateway.login_page(state=state)
    assert "<b>" not in page.text and "planted" not in page.text
    response = await gateway.submit(page.text)
    assert "set-cookie" not in response.headers
    location = response.headers["location"]
    assert query(location)["state"] == state and query(location)["code"].startswith("fbc_")
    assert "\r" not in location and "#" not in location


async def test_a_lookalike_redirect_host_is_shown_in_its_ascii_form(gateway):
    uri = "https://\u0430ssistant.test/cb"  # The first letter is Cyrillic.
    client = await gateway.register(redirect_uris=[uri])
    page = await gateway.login_page(client.json()["client_id"], redirect_uri=uri)
    shown = re.search(r"go back to <strong>([^<]*)</strong>", page.text)[1]
    assert shown.startswith("xn--")


@pytest.mark.parametrize(
    "uri", ["https://assistant.test/cb", "http://localhost:1234/cb", "http://127.0.0.1:1234/cb", "http://[::1]:1234/cb"]
)
async def test_the_policy_allows_every_redirect_address_that_can_be_registered(gateway, uri):
    """A browser that enforces form-action would otherwise leave the user stuck on the sign-in page."""
    client = await gateway.register(redirect_uris=[uri])
    assert client.status_code == 201, client.text
    page = await gateway.login_page(client.json()["client_id"], redirect_uri=uri)
    allowed = re.search(r"form-action ([^;]*);", page.headers["content-security-policy"])[1].split()
    scheme, host = uri.split("://")[0], uri.split("://")[1].split("/")[0].rsplit(":", 1)[0]
    # CSP host sources cannot name an IPv6 address (browsers drop such a source), so only the scheme works there.
    assert f"{scheme}:" in allowed or (not host.startswith("[") and f"{scheme}://{host}:*" in allowed)


# Secrets in answers and logs


async def test_no_refusal_of_the_sign_in_page_repeats_the_password(gateway, caplog):
    caplog.set_level(logging.DEBUG)
    page = (await gateway.login_page()).text
    answers = []
    gateway.backend.token_limit = 0
    answers.append(await gateway.submit(page))  # 409
    gateway.backend.token_limit = 25
    for planned in (httpx.ConnectError(gateway.password), httpx.Response(500, text=gateway.password),
                    httpx.Response(200, text=gateway.password), httpx.Response(429, text=gateway.password)):
        gateway.backend.answer = planned
        answers.append(await gateway.submit(page))
    gateway.backend.answer = None
    answers.append(await gateway.submit(page))  # 429 from the gateway: the sixth attempt for this email.
    assert [r.status_code for r in answers] == [409, 503, 503, 503, 503, 429]
    for response in answers:
        assert gateway.password not in response.text + str(response.headers)
    ours = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith(("flobrain_mcp", "mcp.server")))
    assert gateway.password not in ours and gateway.email not in ours


@pytest.mark.parametrize(
    "body",
    [
        call_body("import_memories", source=["SECRETTEXT"], memories="SECRETTEXT"),
        call_body("import_memories", source="claude", memories=[{"content": "SECRETTEXT \ud83d"}]),
        call_body("import_memories", source="SECRETTEXT!", memories=[{"content": "SECRETTEXT"}]),
        call_body("search", query={"SECRETTEXT": 1}),
        call_body("fetch", id=["SECRETTEXT"]),
        {"jsonrpc": "2.0", "id": 1, "method": "SECRETTEXT/unknown", "params": {}},
    ],
)
async def test_bad_calls_do_not_put_memory_text_or_queries_in_the_log(gateway, caplog, body):
    caplog.set_level(logging.DEBUG)
    token = gateway.backend.add_credential("user-1")
    content = json.dumps(body).encode()
    response = await gateway.http.post(
        "/mcp", content=content, headers=MCP_HEADERS | bearer(token) | {"Content-Type": "application/json"}
    )
    assert response.status_code < 500
    # The levels that `__main__` lets through.
    logged = "\n".join(
        r.getMessage() for r in caplog.records
        if r.name.startswith("flobrain_mcp") or (r.name.startswith("mcp") and r.levelno >= logging.WARNING)
    )
    assert "SECRETTEXT" not in logged and token not in logged


# Malformed and oversized requests

MALFORMED = [
    b"",
    b"{",
    b"\xff\xfe\x00",
    b"null",
    b"1",
    b'"text"',
    b"[]",
    b"[{}]",
    b"{}",
    b'{"jsonrpc":"1.0","id":1,"method":"tools/list"}',
    b'{"jsonrpc":"2.0","id":{},"method":"tools/list"}',
    b'{"jsonrpc":"2.0","id":1,"method":7}',
    b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":[1]}',
    b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":null}',
    b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"search","arguments":[1]}}',
    b"[" * 100_000 + b"]" * 100_000,
    b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"search","arguments":{"query":'
    + b"[" * 100_000 + b"]" * 100_000 + b"}}}",
    b'{"jsonrpc":"2.0","id":' + b"9" * 100_000 + b',"method":"tools/list"}',
]


@pytest.mark.parametrize("body", MALFORMED, ids=range(len(MALFORMED)))
async def test_malformed_json_rpc_is_never_a_server_error(gateway, body):
    token = gateway.backend.add_credential("user-1")
    headers = MCP_HEADERS | bearer(token) | {"Content-Type": "application/json"}
    response = await gateway.http.post("/mcp", content=body, headers=headers)
    assert response.status_code < 500, response.text
    assert "Traceback" not in response.text
    assert (await gateway.mcp(token)).status_code == 200  # And the server still works.


@pytest.mark.parametrize("path", ["/register", "/token", "/revoke", "/authorize", "/oauth/login", "/mcp"])
async def test_every_endpoint_refuses_a_huge_body(gateway, path):
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    if path == "/mcp":
        headers = MCP_HEADERS | bearer(gateway.backend.add_credential("user-1")) | {"Content-Type": "application/json"}
    response = await gateway.http.post(path, content=b"a" * (8 * 1024 * 1024), headers=headers)
    assert response.status_code == 413


@pytest.mark.parametrize("path", ["/register", "/token", "/revoke", "/authorize", "/oauth/login"])
@pytest.mark.parametrize(
    ("content_type", "body"),
    [
        ("application/json", b"{"),
        ("application/json", b"\xff" * 10),
        ("application/x-www-form-urlencoded", b"\xff=\xfe&%zz"),
        ("multipart/form-data; boundary=x", b"not multipart"),
        ("multipart/form-data", b""),
    ],
)
async def test_garbage_to_an_oauth_endpoint_is_a_client_error(gateway, path, content_type, body):
    response = await gateway.http.post(path, content=body, headers={"Content-Type": content_type})
    assert 400 <= response.status_code < 500, response.text


# Limits and header tricks


async def test_without_trust_proxy_a_forwarded_header_does_not_dodge_the_sign_in_limit(make):
    async with make(TRUST_PROXY="false").open() as gateway:
        page = (await gateway.login_page()).text
        statuses = []
        for n in range(11):
            spoofed = {"Origin": PUBLIC, "X-Forwarded-For": f"198.51.100.{n}", "X-Real-IP": f"198.51.100.{n}"}
            statuses.append((await gateway.submit(page, headers=spoofed, email=f"a{n}@example.test")).status_code)
        assert statuses == [400] * 10 + [429]


async def test_behind_a_proxy_a_made_up_first_address_does_not_dodge_the_limit(gateway):
    async with gateway.browser("10.0.0.2") as proxy:
        statuses = []
        for n in range(11):
            headers = {"X-Forwarded-For": f"198.51.100.{n}, 203.0.113.50"}
            response = await proxy.post("/register", json={"redirect_uris": [CALLBACK]}, headers=headers)
            statuses.append(response.status_code)
    assert statuses == [201] * 10 + [429]


def test_the_real_process_ignores_forwarded_headers_unless_told_to_trust_them(tmp_path):
    """uvicorn trusts them from loopback by default, which would let any local proxy user pick an address."""
    variables = {
        "STORE": "api", "API_URL": "http://127.0.0.1:9", "OAUTH": "true", "PUBLIC_URL": "http://localhost",
        "SECRET_KEY": secrets.token_hex(32), "REGISTER_LIMIT": "10",
    }
    with run_server(tmp_path, **variables) as server, httpx2.Client(trust_env=False, timeout=15) as http:
        url = server.url.removesuffix("/mcp") + "/register"
        statuses = [
            http.post(url, json={"redirect_uris": [CALLBACK]},
                      headers={"X-Forwarded-For": f"198.51.100.{n}"}).status_code
            for n in range(11)
        ]
    assert statuses == [201] * 10 + [429]


async def test_a_second_token_of_the_same_user_does_not_reset_the_tool_limit(tmp_path):
    backend = FakeBackend()
    settings = make_settings(tmp_path, STORE="api", API_URL="http://backend.test", RATE_LIMIT="2")
    app = build_app(settings, backend=backend.client())
    first, second, other = (backend.add_credential(user) for user in ("user-1", "user-1", "user-2"))
    async with app.router.lifespan_context(app):
        async with httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app), base_url="http://127.0.0.1:8765", headers=MCP_HEADERS
        ) as http:
            async def call(token):
                response = await http.post("/mcp", json=call_body("list_memories"), headers=bearer(token))
                return bool(response.json()["result"].get("isError"))

            assert [await call(t) for t in (first, first, second, other)] == [False, False, True, False]


# Revocation and the credential cache


async def test_a_revoked_credential_lists_tools_for_at_most_the_cache_time(gateway, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(gateway.oauth.verifier._backend_verifier._good, "_clock", lambda: now[0])
    tokens = await gateway.connect()
    assert (await gateway.mcp(tokens["access_token"])).status_code == 200
    gateway.backend.revoke(next(iter(gateway.backend.access_tokens)))
    for _ in range(5):  # Using it does not extend the answer's life.
        now[0] += 11.9
        assert (await gateway.mcp(tokens["access_token"])).status_code == 200
    now[0] += 0.6
    assert (await gateway.mcp(tokens["access_token"])).status_code == 401


async def test_a_direct_credential_that_was_refused_once_cannot_be_used_from_the_cache(gateway):
    token = gateway.backend.add_credential("user-1")
    assert (await gateway.mcp(token)).status_code == 200
    del gateway.backend.credentials[token]
    for _ in range(2):
        response = await gateway.mcp(token, call_body("search", query="tea"))
    assert response.status_code == 401


async def test_an_expired_access_token_cannot_be_used_to_revoke_or_call(gateway):
    tokens = await gateway.connect()
    gateway.offset = HOUR + 1
    assert (await gateway.mcp(tokens["access_token"], call_body("search", query="tea"))).status_code == 401
    assert (await gateway.refresh(tokens["refresh_token"])).status_code == 200


# Unsafe configurations


@pytest.mark.parametrize(
    ("variables", "named"),
    [
        ({"STORE": "api", "ALLOW_ANONYMOUS": "true"}, "ALLOW_ANONYMOUS"),
        ({"STORE": "api", "ALLOW_ANONYMOUS": "true", "OAUTH": "true", "PUBLIC_URL": PUBLIC,
          "SECRET_KEY": "k" * 32}, "ALLOW_ANONYMOUS"),
        ({"STORE": "api", "OAUTH": "true", "PUBLIC_URL": PUBLIC, "SECRET_KEY": " " * 40}, "SECRET_KEY"),
        ({"STORE": "api", "OAUTH": "true", "PUBLIC_URL": "http://memory.example.com",
          "SECRET_KEY": "k" * 32}, "PUBLIC_URL"),
        ({"TOKENS": TOKENS, "PUBLIC_URL": f"https://user:{base64.b64encode(b'x').decode()}@host.test"}, "PUBLIC_URL"),
        ({"TOKENS": f"{RW_TOKEN}="}, "TOKENS"),
    ],
)
def test_an_unsafe_configuration_does_not_start(tmp_path, variables, named):
    with pytest.raises(ConfigError, match=named):
        build_app(make_settings(tmp_path, **variables))
    assert not list(tmp_path.iterdir())


async def test_health_and_metadata_reveal_no_setting(gateway):
    for path in ("/healthz", "/.well-known/oauth-authorization-server", "/.well-known/oauth-protected-resource/mcp"):
        text = (await gateway.http.get(path)).text
        assert gateway.variables["SECRET_KEY"] not in text and "backend.test" not in text
    assert BOTH.split()[0] in text


# One user must not be able to stop the others


async def test_one_users_slow_calls_do_not_hold_up_another_user(tmp_path):
    """Tool calls wait for the backend in worker threads, of which there is a fixed number."""
    backend, release = FakeBackend(), threading.Event()
    slow, other = backend.add_credential("user-1"), backend.add_credential("user-2")

    def answer(request):
        if "whoami" not in request.url.path and request.headers["authorization"] == f"Bearer {slow}":
            release.wait(30)
        return backend(request)

    client = BackendClient("http://backend.test", transport=httpx.MockTransport(answer))
    app = build_app(make_settings(tmp_path, STORE="api", API_URL="http://backend.test"), backend=client)
    async with app.router.lifespan_context(app):
        async with httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app), base_url="http://127.0.0.1:8765", headers=MCP_HEADERS
        ) as http:
            async def call(token):
                response = await http.post("/mcp", json=call_body("list_memories"), headers=bearer(token))
                return response.json()["result"].get("isError", False)

            waiting = [asyncio.create_task(call(slow)) for _ in range(60)]
            try:
                await asyncio.sleep(0.5)
                assert await asyncio.wait_for(call(other), 5) is False
            finally:
                release.set()
            assert await asyncio.gather(*waiting) == [False] * 60  # They waited their turn; none was refused.


async def test_sign_ins_and_token_checks_do_not_wait_for_tool_calls(gateway):
    """They have worker threads of their own."""
    release = threading.Event()
    tools = [asyncio.create_task(anyio.to_thread.run_sync(release.wait, 30)) for _ in range(60)]
    try:
        await asyncio.sleep(0.2)
        tokens = await asyncio.wait_for(gateway.connect(), 10)
        assert (await asyncio.wait_for(gateway.mcp(tokens["access_token"]), 5)).status_code == 200
    finally:
        release.set()
        await asyncio.gather(*tools)


async def test_a_code_or_refresh_token_sent_as_a_bearer_is_not_passed_on(gateway):
    tokens = await gateway.connect()
    gateway.backend.requests.clear()
    for wrong in (tokens["refresh_token"], "fbc_x", "fba_x"):
        assert (await gateway.mcp(wrong)).status_code == 401
    assert gateway.backend.requests == []


async def test_search_words_are_not_in_the_backend_url(gateway):
    tokens = await gateway.connect()
    gateway.backend.requests.clear()
    await gateway.mcp(tokens["access_token"], call_body("search", query="tea habit"))
    assert gateway.backend.requests and all("tea" not in str(r.url) for r in gateway.backend.requests)
