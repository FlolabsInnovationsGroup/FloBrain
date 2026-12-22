"""OAuth sign-in over HTTP in process: the SDK's client and raw requests against the gateway, with a fake backend."""

import asyncio
import base64
import contextlib
import hashlib
import logging
import re
import secrets
import time
from html import unescape
from urllib.parse import parse_qs, urlsplit

import httpx
import httpx2
import pytest
from conftest import make_settings, payload
from fake_backend import FakeBackend
from mcp import Client
from mcp.client.auth import OAuthClientProvider
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.auth import AuthorizationCodeResult, OAuthClientMetadata

import flobrain_mcp.server as server_module
from flobrain_mcp.config import ConfigError
from flobrain_mcp.limits import RateLimiter
from flobrain_mcp.oauth.page import BAD_FORM, EXPIRED, TOO_MANY, UNAVAILABLE, WRONG_CREDENTIALS
from flobrain_mcp.oauth.provider import address_key
from flobrain_mcp.server import build_app

PUBLIC = "https://gateway.test"
CALLBACK = "https://assistant.test/callback"
LIST_TOOLS = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
BOTH = "memories:read memories:write"
HOUR, DAY = 3600, 24 * 3600


def call_body(tool, **arguments):
    return {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}


def hidden(page, name):
    return unescape(re.search(rf'name="{name}" value="([^"]*)"', page)[1])


def query(url):
    return {name: values[0] for name, values in parse_qs(urlsplit(url).query).items()}


class Gateway:
    """One user, one gateway, and the steps of the flow."""

    def __init__(self, data_dir, monkeypatch, **variables):
        self.backend = FakeBackend()
        self.email, self.password = self.backend.add_user("user-1")
        self.backend.add("user-1", "n1", "Synthetic tea habit", "The fictional user drinks tea.", "claude")
        self.data_dir, self.offset = data_dir, 0.0
        self.variables = {
            "STORE": "api", "API_URL": "http://backend.test", "OAUTH": "true", "PUBLIC_URL": PUBLIC,
            "SECRET_KEY": secrets.token_hex(32), "TRUST_PROXY": "true",
            "REGISTER_LIMIT": "10", "TOKEN_LIMIT": "60",
        } | variables
        real = server_module.build_oauth

        def capture(*args):
            self.oauth = real(*args)
            self.store = self.oauth.provider.store
            self.store._clock = lambda: time.time() + self.offset
            return self.oauth

        monkeypatch.setattr(server_module, "build_oauth", capture)
        self.restart()

    def restart(self, **variables):
        self.variables |= variables
        self.app = build_app(make_settings(self.data_dir, **self.variables), backend=self.backend.client())

    @contextlib.asynccontextmanager
    async def open(self, **options):
        async with self.app.router.lifespan_context(self.app):
            async with self.browser(**options) as self.http:
                yield self

    def browser(self, address="203.0.113.1", **options):
        return httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=self.app, client=(address, 5000)), base_url=PUBLIC, **options
        )

    async def register(self, **metadata):
        body = {"redirect_uris": [CALLBACK], "client_name": "Test Assistant", "token_endpoint_auth_method": "none"}
        return await self.http.post("/register", json=body | metadata)

    async def authorize(self, client_id, verifier="v" * 43, **params):
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        params = {
            "client_id": client_id, "response_type": "code", "redirect_uri": CALLBACK, "state": "st&te",
            "code_challenge": challenge, "code_challenge_method": "S256", "resource": f"{PUBLIC}/mcp",
            "scope": BOTH,
        } | params
        return await self.http.get("/authorize", params={k: v for k, v in params.items() if v is not None})

    async def login_page(self, client_id=None, **params):
        client_id = client_id or (await self.register()).json()["client_id"]
        self.client_id = client_id
        response = await self.authorize(client_id, **params)
        assert response.status_code == 302, response.text
        self.login_url = response.headers["location"]
        assert self.login_url.startswith(f"{PUBLIC}/oauth/login?request=")
        return await self.http.get(self.login_url)

    async def submit(self, page, http=None, headers=None, **fields):
        form = {
            "request": hidden(page, "request"), "csrf": hidden(page, "csrf"), "email": self.email,
            "password": self.password, "allow_write": "yes", "action": "allow",
        } | fields
        return await (http or self.http).post(
            "/oauth/login", data={k: v for k, v in form.items() if v is not None},
            headers={"Origin": PUBLIC} if headers is None else headers,
        )

    async def code(self, allow_write="yes", **params):
        page = await self.login_page(**params)
        response = await self.submit(page.text, allow_write=allow_write)
        assert response.status_code == 303, response.text
        return query(response.headers["location"])["code"]

    async def token(self, **fields):
        return await self.http.post("/token", data={"client_id": self.client_id} | fields)

    async def redeem(self, code, verifier="v" * 43, **fields):
        return await self.token(
            grant_type="authorization_code", code=code, code_verifier=verifier, redirect_uri=CALLBACK, **fields
        )

    async def refresh(self, refresh_token, **fields):
        return await self.token(grant_type="refresh_token", refresh_token=refresh_token, **fields)

    async def connect(self, **options):
        response = await self.redeem(await self.code(**options))
        assert response.status_code == 200, response.text
        return response.json()

    async def mcp(self, token, body=LIST_TOOLS):
        headers = {"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25"}
        return await self.http.post("/mcp", json=body, headers=headers | {"Authorization": f"Bearer {token}"})


@pytest.fixture
def make(tmp_path, monkeypatch):
    return lambda **variables: Gateway(tmp_path, monkeypatch, **variables)


@pytest.fixture
async def gateway(make):
    """Held open by a task of its own, because the server must be stopped by the task that started it."""
    opened, ready, done = make(), asyncio.Event(), asyncio.Event()

    async def hold():
        async with opened.open():
            ready.set()
            await done.wait()

    task = asyncio.create_task(hold())
    await ready.wait()
    yield opened
    done.set()
    await task


# Settings


@pytest.mark.parametrize(
    ("changes", "named"),
    [
        ({"SECRET_KEY": ""}, "SECRET_KEY"),
        ({"SECRET_KEY": "k" * 31}, "SECRET_KEY"),
        ({"PUBLIC_URL": ""}, "PUBLIC_URL"),
        ({"STORE": "local", "TOKEN": "t"}, "STORE"),
        ({"ACCESS_TTL": "7200", "REFRESH_TTL": "3600"}, "REFRESH_TTL"),
    ],
)
def test_refuses_to_start_when_a_setting_is_missing(tmp_path, changes, named):
    variables = {"STORE": "api", "OAUTH": "true", "PUBLIC_URL": PUBLIC, "SECRET_KEY": "k" * 32}
    make_settings(tmp_path, **variables).check_http()
    with pytest.raises(ConfigError, match=named) as error:
        build_app(make_settings(tmp_path, **variables | changes))
    assert "k" * 31 not in str(error.value)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("variables", [{"OAUTH": "maybe"}, {"ACCESS_TTL": "59"}, {"ACCESS_TTL": "1e3"}, {"REFRESH_TTL": "99999999"}])
def test_bad_oauth_values_are_refused(tmp_path, variables):
    with pytest.raises(ConfigError, match=next(iter(variables))):
        make_settings(tmp_path, **variables)


def test_the_secret_key_is_not_in_the_settings_repr(tmp_path):
    assert "SECRETVALUE" not in repr(make_settings(tmp_path, SECRET_KEY="SECRETVALUE" * 4))


def test_a_public_address_without_trust_proxy_warns(make, caplog):
    make(TRUST_PROXY="false")
    assert "FLOBRAIN_MCP_TRUST_PROXY" in caplog.text


async def test_without_oauth_there_are_no_oauth_routes(tmp_path):
    app = build_app(make_settings(tmp_path, STORE="api", PUBLIC_URL=PUBLIC), backend=FakeBackend().client())
    async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url=PUBLIC) as http:
        for path in ("/.well-known/oauth-authorization-server", "/.well-known/oauth-protected-resource/mcp",
                     "/authorize", "/token", "/register", "/revoke", "/oauth/login"):
            assert (await http.get(path)).status_code == 404
    assert not (tmp_path / "oauth.sqlite3").exists()


# Discovery


async def test_metadata_and_challenge(gateway):
    server = (await gateway.http.get("/.well-known/oauth-authorization-server")).json()
    assert server["issuer"] == PUBLIC
    assert {name: server[f"{name}_endpoint"] for name in ("authorization", "token", "registration", "revocation")} == {
        "authorization": f"{PUBLIC}/authorize", "token": f"{PUBLIC}/token",
        "registration": f"{PUBLIC}/register", "revocation": f"{PUBLIC}/revoke",
    }
    assert server["code_challenge_methods_supported"] == ["S256"]
    assert server["scopes_supported"] == BOTH.split()

    refused = await gateway.http.post("/mcp", json=LIST_TOOLS)
    assert refused.status_code == 401
    challenge = refused.headers["www-authenticate"]
    metadata_url = re.search(r'resource_metadata="([^"]+)"', challenge)[1]
    assert metadata_url == f"{PUBLIC}/.well-known/oauth-protected-resource/mcp" and f'scope="{BOTH}"' in challenge
    resource = (await gateway.http.get(metadata_url)).json()
    assert (resource["resource"], resource["authorization_servers"]) == (f"{PUBLIC}/mcp", [PUBLIC])
    assert resource["scopes_supported"] == BOTH.split()


# The whole flow


class Storage:
    tokens = client = None

    async def get_tokens(self):
        return self.tokens

    async def set_tokens(self, tokens):
        self.tokens = tokens

    async def get_client_info(self):
        return self.client

    async def set_client_info(self, client):
        self.client = client


@pytest.mark.filterwarnings("ignore::DeprecationWarning")
@pytest.mark.parametrize("auth_method", ["none", "client_secret_post", "client_secret_basic"])
async def test_the_sdk_client_signs_in_calls_tools_and_refreshes(make, auth_method):
    gateway, storage, redirects = make(), Storage(), []

    async def open_browser(url):
        async with gateway.browser(follow_redirects=True) as browser:
            page = await browser.get(url)
        async with gateway.browser() as browser:
            redirects.append((await gateway.submit(page.text, http=browser)).headers["location"])

    async def wait_for_callback():
        return AuthorizationCodeResult(**query(redirects[-1]))

    metadata = OAuthClientMetadata(
        redirect_uris=[CALLBACK], client_name="SDK client", token_endpoint_auth_method=auth_method
    )
    auth = OAuthClientProvider(f"{PUBLIC}/mcp", metadata, storage, open_browser, wait_for_callback)
    async with gateway.open(auth=auth):
        async with Client(streamable_http_client(f"{PUBLIC}/mcp", http_client=gateway.http)) as client:
            assert len(payload(await client.call_tool("search", {"query": "tea"}))["results"]) == 1
            report = payload(await client.call_tool(
                "import_memories", {"source": "claude", "memories": [{"content": "A made-up fact."}]}
            ))
            assert report["created"] == 1
            first = storage.tokens
            gateway.offset = HOUR + 1  # The access token expires here, and the client is told by a 401.
            auth.context.token_expiry_time = time.time() - 1
            assert payload(await client.call_tool("list_memories", {}))["total"] == 2
    assert storage.tokens.access_token != first.access_token and storage.tokens.refresh_token != first.refresh_token
    assert len(redirects) == 1  # The refresh needed no second sign-in.
    [minted] = gateway.backend.access_tokens.values()
    assert (minted["label"], minted["can_write"], minted["expires_in_days"]) == ("SDK client", True, 365)


async def test_code_and_state_go_back_and_the_connection_works(gateway):
    page = await gateway.login_page()
    response = await gateway.submit(page.text)
    location = response.headers["location"]
    assert location.startswith(f"{CALLBACK}?") and query(location)["state"] == "st&te"
    answer = await gateway.redeem(query(location)["code"])
    tokens = answer.json()
    assert answer.headers["cache-control"] == "no-store"
    assert (tokens["token_type"], tokens["expires_in"], tokens["scope"]) == ("Bearer", 3600, BOTH)
    gateway.backend.requests.clear()
    result = (await gateway.mcp(tokens["access_token"], call_body("fetch", id="n1"))).json()["result"]
    assert result["structuredContent"]["text"] == "The fictional user drinks tea."
    # The backend only ever sees the connection's own memory access token.
    [minted] = gateway.backend.access_tokens.values()
    assert {r.headers["authorization"] for r in gateway.backend.requests} == {f"Bearer {minted['token']}"}


async def test_pkce_is_enforced(gateway):
    code = await gateway.code()
    wrong = await gateway.redeem(code, verifier="w" * 43)
    missing = await gateway.token(grant_type="authorization_code", code=code, redirect_uri=CALLBACK)
    assert (wrong.status_code, wrong.json()["error"]) == (400, "invalid_grant")
    assert (missing.status_code, missing.json()["error"]) == (400, "invalid_request")
    assert (await gateway.redeem(code)).status_code == 200

    for params in ({"code_challenge": None}, {"code_challenge": "short"}, {"code_challenge_method": "plain"}):
        response = await gateway.authorize(gateway.client_id, **params)
        assert query(response.headers["location"])["error"] == "invalid_request"


async def test_a_code_works_once_and_a_second_use_ends_the_connection(gateway):
    code = await gateway.code()
    access = (await gateway.redeem(code)).json()["access_token"]
    assert (await gateway.mcp(access)).status_code == 200
    assert (await gateway.redeem(code)).json()["error"] == "invalid_grant"
    assert (await gateway.mcp(access)).status_code == 401
    assert gateway.backend.access_tokens == {}


async def test_a_code_expires_after_five_minutes(gateway):
    code = await gateway.code()
    gateway.offset = 301
    assert (await gateway.redeem(code)).json()["error"] == "invalid_grant"


async def test_a_code_belongs_to_its_client_and_redirect_uri(gateway):
    code, owner = await gateway.code(), gateway.client_id
    gateway.client_id = (await gateway.register()).json()["client_id"]
    assert (await gateway.redeem(code)).json()["error"] == "invalid_grant"
    gateway.client_id = owner
    other = await gateway.token(
        grant_type="authorization_code", code=code, code_verifier="v" * 43, redirect_uri=f"{CALLBACK}/other"
    )
    assert other.status_code == 400
    assert (await gateway.redeem(code)).status_code == 200


# Authorization requests


@pytest.mark.parametrize(
    "uri", [f"{CALLBACK}/", f"{CALLBACK}?x=1", "https://assistant.test/", "https://evil.test/callback", "http://assistant.test/callback"]
)
async def test_an_unregistered_redirect_uri_is_refused_without_a_redirect(gateway, uri):
    client_id = (await gateway.register()).json()["client_id"]
    response = await gateway.authorize(client_id, redirect_uri=uri)
    assert response.status_code == 400 and "location" not in response.headers


async def test_unknown_client_scope_and_resource(gateway):
    assert (await gateway.authorize("nobody")).status_code == 400
    client_id = (await gateway.register()).json()["client_id"]
    for params, error in (
        ({"scope": "admin"}, "invalid_scope"),
        ({"resource": "https://other.test/mcp"}, "invalid_target"),
        ({"state": "s" * 8193}, "invalid_request"),
    ):
        response = await gateway.authorize(client_id, **params)
        assert query(response.headers["location"])["error"] == error
    for resource in (None, f"{PUBLIC}/mcp/"):
        assert "/oauth/login" in (await gateway.authorize(client_id, resource=resource)).headers["location"]


@pytest.mark.parametrize(
    ("uri", "status"),
    [
        ("https://assistant.test/cb", 201), ("http://localhost:1234/cb", 201), ("http://127.0.0.1:1234/cb", 201),
        ("cursor://anysphere.cursor-mcp/oauth/callback", 201), ("com.example.app:/cb", 201),
        ("http://assistant.test/cb", 400), ("javascript:alert(1)", 400), ("data:text/html,x", 400),
        ("ms-msdt:/id", 400), ("https://assistant.test/cb#x", 400), ("https://user@assistant.test/cb", 400),
    ],
)
async def test_which_redirect_uris_may_be_registered(gateway, uri, status):
    response = await gateway.register(redirect_uris=[uri])
    assert response.status_code == status, response.text
    if status == 400:
        assert response.json()["error"] == "invalid_redirect_uri"


async def test_large_client_metadata_is_refused(gateway):
    assert (await gateway.register(client_name="n" * 20_000)).json()["error"] == "invalid_client_metadata"


# The sign-in page


async def test_the_page_is_escaped_locked_down_and_names_the_client(gateway):
    client = await gateway.register(client_name='<script>alert(1)</script>"\u202e\n Assistant')
    page = await gateway.login_page(client.json()["client_id"])
    assert page.status_code == 200
    assert "<script" not in page.text and "\u202e" not in page.text
    assert "scriptalert(1)/script&quot; Assistant wants to use" in page.text and "assistant.test" in page.text
    assert "http" not in page.text  # Nothing is loaded from anywhere.
    headers = page.headers
    assert (headers["cache-control"], headers["x-frame-options"]) == ("no-store", "DENY")
    policy = headers["content-security-policy"]
    assert "default-src 'none'" in policy and "frame-ancestors 'none'" in policy and "unsafe" not in policy
    style = re.search(r"<style>(.*?)</style>", page.text, re.S)[1]
    assert base64.b64encode(hashlib.sha256(style.encode()).digest()).decode() in policy


@pytest.mark.parametrize(
    ("uri", "allowed"),
    [
        (CALLBACK, "'self' https:"),
        ("http://127.0.0.1:1234/cb", "'self' http://localhost:* http://127.0.0.1:* https:"),
        ("cursor://anysphere.cursor-mcp/oauth/callback", "'self' cursor:"),
    ],
)
async def test_the_policy_lets_the_browser_go_back_to_the_client(gateway, uri, allowed):
    """Chromium applies form-action to all redirects that follow the form."""
    client = await gateway.register(redirect_uris=[uri])
    page = await gateway.login_page(client.json()["client_id"], redirect_uri=uri)
    assert f"form-action {allowed};" in page.headers["content-security-policy"]


async def test_wrong_credentials_get_one_message(gateway, caplog):
    caplog.set_level(logging.DEBUG)
    page = await gateway.login_page()
    attempts = [{"password": "WRONGPASSWORD"}, {"email": "nobody@example.test"}, {"email": '"><b>x'}, {"password": ""}]
    for fields in attempts:
        response = await gateway.submit(page.text, **fields)
        assert response.status_code == 400 and WRONG_CREDENTIALS in response.text
        assert "WRONGPASSWORD" not in response.text and "<b>x" not in response.text
        assert 'name="allow_write" value="yes" checked' in response.text
    assert gateway.backend.access_tokens == {}
    assert (await gateway.submit(page.text)).status_code == 303  # The same page still works.
    for secret in ("WRONGPASSWORD", gateway.password, gateway.email, "nobody@"):
        assert secret not in caplog.text


@pytest.mark.parametrize(
    ("fields", "headers"),
    [
        ({"csrf": None}, None), ({"csrf": "0" * 64}, None), ({"csrf": "\u00e9"}, None), ({"request": "other"}, None),
        ({}, {"Origin": "https://evil.test"}), ({}, {"Origin": "null"}),
    ],
)
async def test_a_forged_form_is_refused(gateway, fields, headers):
    page = await gateway.login_page()
    gateway.backend.requests.clear()
    response = await gateway.submit(page.text, headers=headers, **fields)
    assert response.status_code == 403 and BAD_FORM in response.text
    assert gateway.backend.requests == []


async def test_the_csrf_token_of_one_request_does_not_fit_another(gateway):
    first = (await gateway.login_page()).text
    second = (await gateway.login_page(gateway.client_id)).text
    assert (await gateway.submit(second, csrf=hidden(first, "csrf"))).status_code == 403


async def test_a_sign_in_request_expires_and_is_used_once(gateway):
    page = await gateway.login_page()
    assert (await gateway.submit(page.text)).status_code == 303
    again = await gateway.submit(page.text)
    assert again.status_code == 400 and EXPIRED in again.text
    assert (await gateway.http.get(gateway.login_url)).status_code == 400

    page = await gateway.login_page(gateway.client_id)
    gateway.offset = 601
    for response in (await gateway.submit(page.text), await gateway.http.get(gateway.login_url)):
        assert response.status_code == 400 and EXPIRED in response.text
    assert len(gateway.backend.access_tokens) == 1


async def test_a_double_click_makes_one_connection(gateway):
    page = await gateway.login_page()
    answers = await asyncio.gather(*(gateway.submit(page.text) for _ in range(4)))
    assert sorted(r.status_code for r in answers) == [303, 400, 400, 400]
    assert len(gateway.backend.access_tokens) == 1


async def test_cancel_tells_the_client(gateway):
    page = await gateway.login_page()
    response = await gateway.submit(page.text, action="cancel", email="", password="")
    assert response.status_code == 303
    assert query(response.headers["location"]) | {"error_description": ""} == {
        "error": "access_denied", "error_description": "", "state": "st&te",
    }
    assert (await gateway.submit(page.text)).status_code == 400


async def test_sign_in_attempts_are_limited_per_email_and_per_address(gateway):
    page = (await gateway.login_page()).text
    async with gateway.browser("203.0.113.2") as second, gateway.browser("203.0.113.3") as third:
        for _ in range(5):
            assert (await gateway.submit(page, password="x")).status_code == 400
        # The sixth attempt for this email is refused from anywhere, even with the right password.
        for http in (gateway.http, second):
            limited = await gateway.submit(page, http=http, email=gateway.email.upper())
            assert limited.status_code == 429 and TOO_MANY in limited.text
            assert 0 < int(limited.headers["retry-after"]) <= 300
        for n in range(4):
            assert (await gateway.submit(page, email=f"a{n}@example.test")).status_code == 400
        gateway.backend.requests.clear()
        assert (await gateway.submit(page, email="b@example.test")).status_code == 429  # The eleventh here.
        assert gateway.backend.requests == []
        assert (await gateway.submit(page, http=third, email="b@example.test")).status_code == 400


async def test_a_backend_outage_during_sign_in(gateway):
    page = await gateway.login_page()
    for answer in (httpx.ConnectError("x"), httpx.Response(500), httpx.Response(200, json={"userId": "u"})):
        gateway.backend.answer = answer
        response = await gateway.submit(page.text)
        assert response.status_code == 503 and UNAVAILABLE in response.text
    gateway.backend.answer = None
    assert (await gateway.submit(page.text)).status_code == 303


async def test_the_token_limit_is_explained(gateway):
    gateway.backend.token_limit = 0
    response = await gateway.submit((await gateway.login_page()).text)
    assert response.status_code == 409 and "Remove one in FloBrain" in response.text


async def test_a_large_form_is_refused(gateway):
    page = await gateway.login_page()
    assert (await gateway.submit(page.text, password="p" * 20_000)).status_code == 413


# Read and write


@pytest.mark.parametrize(("scope", "checked"), [(BOTH, True), (None, True), ("memories:read", False)])
async def test_the_write_choice_starts_at_what_the_client_asked_for(gateway, scope, checked):
    page = await gateway.login_page(scope=scope)
    assert ('value="yes" checked' in page.text) is checked


async def test_read_only_consent_gives_a_read_only_connection(gateway):
    tokens = await gateway.connect(allow_write=None)
    assert tokens["scope"] == "memories:read"
    [minted] = gateway.backend.access_tokens.values()
    assert minted["can_write"] is False
    read = (await gateway.mcp(tokens["access_token"], call_body("search", query="tea"))).json()["result"]
    write = (await gateway.mcp(
        tokens["access_token"], call_body("import_memories", source="claude", memories=[{"content": "x"}])
    )).json()["result"]
    assert not read.get("isError")
    assert write["isError"] and "read-only" in write["content"][0]["text"]
    widened = await gateway.refresh(tokens["refresh_token"], scope=BOTH)
    assert widened.json()["error"] == "invalid_scope"


async def test_a_refresh_may_narrow_the_scope_of_the_access_token_only(gateway):
    tokens = await gateway.connect()
    narrowed = (await gateway.refresh(tokens["refresh_token"], scope="memories:read")).json()
    write = call_body("import_memories", source="claude", memories=[{"content": "x"}])
    assert (await gateway.mcp(narrowed["access_token"], write)).json()["result"]["isError"]
    assert (await gateway.refresh(narrowed["refresh_token"])).json()["scope"] == BOTH


# Token lifetime


async def test_an_access_token_expires(gateway):
    tokens = await gateway.connect()
    gateway.offset = HOUR - 5
    assert (await gateway.mcp(tokens["access_token"])).status_code == 200
    gateway.offset = HOUR + 1
    assert (await gateway.mcp(tokens["access_token"])).status_code == 401


async def test_refresh_rotates_and_a_second_use_ends_the_connection(gateway):
    first = await gateway.connect()
    second = (await gateway.refresh(first["refresh_token"])).json()
    third = (await gateway.refresh(second["refresh_token"])).json()
    assert len({t["refresh_token"] for t in (first, second, third)}) == 3
    # Earlier access tokens live on for their hour, so that parallel requests do not fail.
    for tokens in (first, third):
        assert (await gateway.mcp(tokens["access_token"])).status_code == 200
    assert (await gateway.refresh(first["refresh_token"])).json()["error"] == "invalid_grant"
    for tokens in (first, third):
        assert (await gateway.mcp(tokens["access_token"])).status_code == 401
    assert (await gateway.refresh(third["refresh_token"])).json()["error"] == "invalid_grant"
    assert gateway.backend.access_tokens == {}


async def test_parallel_use_of_one_refresh_token_never_gives_two_connections(gateway):
    tokens = await gateway.connect()
    answers = await asyncio.gather(*(gateway.refresh(tokens["refresh_token"]) for _ in range(8)))
    good = [r.json() for r in answers if r.status_code == 200]
    assert len(good) <= 1
    for issued in good:
        assert (await gateway.mcp(issued["access_token"])).status_code == 401


async def test_a_refresh_token_expires_unless_it_is_used(gateway):
    tokens = await gateway.connect()
    gateway.offset = 29 * DAY
    tokens = (await gateway.refresh(tokens["refresh_token"])).json()
    gateway.offset = 58 * DAY
    tokens = (await gateway.refresh(tokens["refresh_token"])).json()
    gateway.offset = 88 * DAY + 60
    assert (await gateway.refresh(tokens["refresh_token"])).json()["error"] == "invalid_grant"


async def test_a_refresh_token_belongs_to_its_client(gateway):
    tokens, owner = await gateway.connect(), gateway.client_id
    gateway.client_id = (await gateway.register()).json()["client_id"]
    assert (await gateway.refresh(tokens["refresh_token"])).json()["error"] == "invalid_grant"
    gateway.client_id = owner
    assert (await gateway.refresh(tokens["refresh_token"])).status_code == 200


async def test_a_client_without_the_refresh_grant_gets_no_refresh_token(gateway):
    client = await gateway.register(grant_types=["authorization_code"])
    assert "refresh_token" not in await gateway.connect(client_id=client.json()["client_id"])


async def test_lifetimes_come_from_the_settings(make):
    async with make(ACCESS_TTL="60", REFRESH_TTL="3600").open() as gateway:
        tokens = await gateway.connect()
        assert tokens["expires_in"] == 60
        gateway.offset = 3601
        assert (await gateway.refresh(tokens["refresh_token"])).json()["error"] == "invalid_grant"


# Revocation


@pytest.mark.parametrize("kind", ["access_token", "refresh_token"])
async def test_revoke_ends_the_connection_and_the_backend_token(gateway, kind):
    tokens = await gateway.connect()
    form = {"client_id": gateway.client_id, "token": tokens[kind], "token_type_hint": kind}
    for _ in range(2):  # The second time there is nothing to revoke, which is no error.
        assert (await gateway.http.post("/revoke", data=form)).status_code == 200
    assert (await gateway.mcp(tokens["access_token"])).status_code == 401
    assert (await gateway.refresh(tokens["refresh_token"])).json()["error"] == "invalid_grant"
    assert gateway.backend.access_tokens == {} and gateway.store.leftover_tokens("user-1") == []


async def test_another_client_cannot_revoke(gateway):
    tokens = await gateway.connect()
    other = (await gateway.register()).json()["client_id"]
    for token in (tokens["access_token"], tokens["refresh_token"]):
        await gateway.http.post("/revoke", data={"client_id": other, "token": token})
    assert (await gateway.mcp(tokens["access_token"])).status_code == 200


@pytest.mark.parametrize("reason", ["outage", "not supported"])
async def test_a_backend_token_that_could_not_be_deleted_goes_at_the_next_sign_in(gateway, reason):
    tokens = await gateway.connect()
    if reason == "outage":
        gateway.backend.answer = httpx.ConnectError("x")
    gateway.backend.can_delete_itself = False
    response = await gateway.http.post("/revoke", data={"client_id": gateway.client_id, "token": tokens["access_token"]})
    gateway.backend.answer = None
    assert response.status_code == 200
    assert (await gateway.mcp(tokens["access_token"])).status_code == 401
    [left] = gateway.backend.access_tokens
    assert gateway.store.leftover_tokens("user-1") == [left]
    gateway.backend.token_limit = 1  # The old one is deleted first, so it does not use up the limit.
    await gateway.connect()
    assert len(gateway.backend.access_tokens) == 1 and left not in gateway.backend.access_tokens
    assert gateway.store.leftover_tokens("user-1") == []


async def test_a_token_revoked_in_flobrain_ends_the_connection(gateway):
    tokens = await gateway.connect()
    assert (await gateway.mcp(tokens["access_token"])).status_code == 200
    gateway.backend.revoke(next(iter(gateway.backend.access_tokens)))
    # The cached check lets this call in, the backend refuses it, and then the client is told to sign in.
    refused = (await gateway.mcp(tokens["access_token"], call_body("search", query="tea"))).json()["result"]
    assert refused["isError"] and "sign in again" in refused["content"][0]["text"]
    response = await gateway.mcp(tokens["access_token"])
    assert response.status_code == 401 and "resource_metadata" in response.headers["www-authenticate"]
    assert (await gateway.refresh(tokens["refresh_token"])).json()["error"] == "invalid_grant"


async def test_a_backend_outage_does_not_end_the_connection(gateway):
    tokens = await gateway.connect()
    gateway.backend.whoami_answer = httpx.ConnectError("x")
    assert (await gateway.mcp(tokens["access_token"])).status_code == 503
    gateway.backend.whoami_answer = None
    assert (await gateway.mcp(tokens["access_token"])).status_code == 200


# Credentials sent directly


async def test_a_flobrain_credential_still_works_as_a_bearer(gateway):
    token = gateway.backend.add_credential("user-1")
    result = (await gateway.mcp(token, call_body("search", query="tea"))).json()["result"]
    assert len(result["structuredContent"]["results"]) == 1
    reader = gateway.backend.add_credential("user-1", can_write=False)
    write = call_body("import_memories", source="claude", memories=[{"content": "x"}])
    assert "read-only" in (await gateway.mcp(reader, write)).json()["result"]["content"][0]["text"]
    for unknown in ("fbm_unknown", "fba_unknown", "jwt.unknown"):
        assert (await gateway.mcp(unknown)).status_code == 401


async def test_only_access_tokens_open_the_server(gateway):
    code = await gateway.code()
    assert (await gateway.mcp(code)).status_code == 401
    assert (await gateway.mcp((await gateway.redeem(code)).json()["refresh_token"])).status_code == 401


# Limits on the endpoints


async def test_registrations_are_limited_per_address(gateway):
    answers = [(await gateway.register()).status_code for _ in range(11)]
    assert answers == [201] * 10 + [429]
    limited = await gateway.register()
    assert 0 < int(limited.headers["retry-after"]) <= HOUR and limited.headers["access-control-allow-origin"] == "*"
    async with gateway.browser("203.0.113.2") as other:
        assert (await other.post("/register", json={"redirect_uris": [CALLBACK]})).status_code == 201


@pytest.mark.parametrize("path", ["/token", "/revoke", "/authorize"])
async def test_other_endpoints_are_limited_per_address(gateway, path):
    answers = [(await gateway.http.post(path, data={"client_id": "x"})).status_code for _ in range(61)]
    assert 429 not in answers[:60] and answers[60] == 429
    preflight = await gateway.http.options(
        "/token", headers={"Origin": "https://x.test", "Access-Control-Request-Method": "POST"}
    )
    assert preflight.status_code == 200


def test_ipv6_addresses_count_by_network():
    assert address_key("2001:db8::1") == address_key("2001:db8::ffff:1") != address_key("2001:db8:0:1::1")
    assert address_key("::ffff:203.0.113.1") == address_key("203.0.113.1") == "203.0.113.1"
    assert (address_key("fe80::1%eth0"), address_key(None)) == ("fe80::/64", "unknown")


def test_the_limiter_window_can_be_longer():
    now = [0.0]
    limiter = RateLimiter(1, lambda: now[0], window=300)
    assert limiter.check("a") == 0
    now[0] = 299
    assert limiter.check("a") == 1
    now[0] = 300
    assert limiter.check("a") == 0


# Storage


async def test_the_database_holds_no_plain_secret(gateway):
    client = (await gateway.register(token_endpoint_auth_method="client_secret_post")).json()
    page = await gateway.login_page(client["client_id"])
    code = query((await gateway.submit(page.text)).headers["location"])["code"]
    tokens = (await gateway.redeem(code, client_secret=client["client_secret"])).json()
    [minted] = gateway.backend.access_tokens.values()
    stored = gateway.store.path.read_bytes()
    secrets_ = [code, tokens["access_token"], tokens["refresh_token"], minted["token"], client["client_secret"],
                hidden(page.text, "request"), gateway.password, gateway.email, *gateway.backend.sessions]
    assert all(secret and secret.encode() not in stored for secret in secrets_)
    assert client["client_id"].encode() in stored  # The check above looks at the right file.


async def test_connections_survive_a_restart_but_not_a_new_key(make):
    gateway = make()
    async with gateway.open():
        tokens = await gateway.connect()
    gateway.restart()
    async with gateway.open():
        assert (await gateway.mcp(tokens["access_token"])).status_code == 200
    gateway.restart(SECRET_KEY=secrets.token_hex(32))
    async with gateway.open():
        assert (await gateway.mcp(tokens["access_token"])).status_code == 401
        refresh = await gateway.refresh(tokens["refresh_token"])
        assert (refresh.status_code, refresh.json()["error"]) == (401, "invalid_client")


def rows(gateway, table):
    with gateway.store._connect() as db:
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


async def test_cleanup(gateway):
    await gateway.connect()
    await gateway.login_page()  # Never finished.
    await gateway.code()  # Never redeemed, so its backend token is left over.
    assert [rows(gateway, t) for t in ("clients", "requests", "grants", "tokens")] == [3, 1, 2, 4]
    gateway.offset = 601
    gateway.store.cleanup()
    assert [rows(gateway, t) for t in ("clients", "requests", "grants", "tokens")] == [3, 0, 1, 2]
    assert len(gateway.store.leftover_tokens("user-1")) == 1
    gateway.offset = 30 * DAY + 60
    gateway.store.cleanup()
    assert [rows(gateway, t) for t in ("clients", "requests", "grants", "tokens")] == [0, 0, 0, 0]
    gateway.offset = 400 * DAY
    gateway.store.cleanup()
    assert rows(gateway, "leftover_tokens") == 0


async def test_log_lines_hold_no_secret(gateway, caplog):
    caplog.set_level(logging.DEBUG)
    code = await gateway.code()
    tokens = (await gateway.redeem(code)).json()
    [minted] = [t["token"] for t in gateway.backend.access_tokens.values()]
    await gateway.mcp(tokens["access_token"], call_body("search", query="tea"))
    await gateway.refresh(tokens["refresh_token"])
    await gateway.refresh(tokens["refresh_token"])
    ours = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith(("flobrain_mcp", "mcp.server")))
    assert "oauth: connected" in ours and "oauth: connection ended" in ours
    for secret in (code, minted, tokens["access_token"], tokens["refresh_token"], gateway.password, gateway.email,
                   *gateway.backend.sessions):
        assert secret not in ours
