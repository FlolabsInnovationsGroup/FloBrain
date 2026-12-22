"""End-to-end test: a real Django backend and the real gateway, driven over HTTP.

    .venv/Scripts/python.exe scripts/e2e_live.py        (Linux and macOS: .venv/bin/python)

Needs both virtual environments: this one and flobrain-core/backend/.venv (or --backend-python). Everything lives in
a temporary folder that is deleted at the end, and both servers listen on 127.0.0.1 only. Users, passwords and tokens
are made up on each run. Prints one PASS or FAIL line per check; the exit code is 1 if any check failed.
"""

import argparse
import asyncio
import base64
import contextlib
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile
from collections.abc import Iterator
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx
from mcp import Client
from mcp.client.oauth import BearerAuth

SCRIPTS = Path(__file__).resolve().parent
GATEWAY_DIR = SCRIPTS.parent
BACKEND_DIR = GATEWAY_DIR.parent / "flobrain-core" / "backend"
OWNER_DATABASE = BACKEND_DIR / "db.sqlite3"
DIR_PREFIX = "flobrain-e2e-"  # The same as in e2e_settings.py.
VENV_PYTHON = Path("Scripts/python.exe" if os.name == "nt" else "bin/python")
# Only these are passed on, so that settings and keys in the caller's environment cannot reach the servers.
SYSTEM_VARIABLES = (
    "PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR", "HOME",
    "USERPROFILE", "APPDATA", "LOCALAPPDATA", "LANG", "LC_ALL", "LD_LIBRARY_PATH",
)
CALLBACK = "http://127.0.0.1:9/callback"  # Never opened: the test reads the redirect itself.
BOTH = "memories:read memories:write"
TOOLS = {"search", "fetch", "list_memories", "import_memories"}

passed = failed = 0


def check(name: str, ok: object, detail: object = "") -> None:
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail != "" else ""), flush=True)


@contextlib.contextmanager
def section(name: str) -> Iterator[None]:
    """A crash fails this section; the others still run."""
    print(f"\n{name}", flush=True)
    try:
        yield
    except Exception as error:
        while isinstance(error, ExceptionGroup):
            error = error.exceptions[0]
        check(f"{name}: ran to the end", False, f"{type(error).__name__}: {str(error)[:300]}")


# Servers


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def is_listening(port: int) -> bool:
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", port)) == 0


class World:
    """The temporary folder, the two servers in it, and every secret they were given."""

    def __init__(self, folder: Path, backend_python: Path) -> None:
        self.folder, self.backend_python = folder, backend_python
        self.database = folder / "backend.sqlite3"
        self.backend_port, self.gateway_port = free_port(), free_port()
        self.backend_url = f"http://127.0.0.1:{self.backend_port}"
        self.gateway_url = f"http://127.0.0.1:{self.gateway_port}"
        self.processes: list[tuple[str, subprocess.Popen[bytes], int]] = []
        self.secrets: set[str] = set()
        self.private_words: set[str] = set()
        self.system = {name: os.environ[name] for name in SYSTEM_VARIABLES if name in os.environ}

    def secret(self, value: str) -> str:
        self.secrets.add(value)
        return value

    def word(self) -> str:
        """A made-up word, for memory text that must be findable and must not reach a log."""
        word = "zq" + "".join(secrets.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(12))
        self.private_words.add(word)
        return word

    def backend_environment(self) -> dict[str, str]:
        return self.system | {
            "E2E_DIR": str(self.folder), "DJANGO_SETTINGS_MODULE": "e2e_settings",
            "PYTHONPATH": str(SCRIPTS), "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1",
            "DB_ENGINE": "sqlite", "DEBUG": "False", "SECRET_KEY": self.secret(secrets.token_urlsafe(48)),
            "MONGO_HOST": "10.255.255.1", "MULTIMODAL_SERVICE_URL": "http://10.255.255.1:9",
            "MEMORY_AUTO_CAPTURE": "False", "MEMORY_TOKENIZER": "estimate", "ANONYMIZED_TELEMETRY": "False",
            "CHANNEL_LAYER": "inmemory",
        }

    def gateway_environment(self) -> dict[str, str]:
        settings = {
            "STORE": "api", "API_URL": self.backend_url, "HOST": "127.0.0.1", "PORT": str(self.gateway_port),
            "OAUTH": "true", "PUBLIC_URL": self.gateway_url, "DATA_DIR": str(self.folder / "gateway"),
            "SECRET_KEY": self.secret(secrets.token_urlsafe(48)),
        }
        return self.system | {"PYTHONUNBUFFERED": "1"} | {f"FLOBRAIN_MCP_{k}": v for k, v in settings.items()}

    def prepare_database(self, environment: dict[str, str]) -> None:
        """Ask Django itself which database it would use, and only then create the tables."""

        def django(*arguments: str) -> str:
            done = subprocess.run(
                [str(self.backend_python), *arguments], cwd=BACKEND_DIR, env=environment, capture_output=True, text=True
            )
            if done.returncode:
                raise RuntimeError(f"Django failed:\n{done.stdout[-2000:]}\n{done.stderr[-3000:]}")
            return done.stdout

        code = "import django; django.setup(); from django.db import connection as c; print(c.settings_dict['NAME'])"
        database = Path(django("-c", code).strip().splitlines()[-1]).resolve()
        if not database.is_relative_to(self.folder) or database == OWNER_DATABASE.resolve():
            raise SystemExit("Refusing to run: the backend database is not in this test's temporary folder")
        django("manage.py", "migrate", "--noinput", "-v", "0")

    def start(self, name: str, command: list[str], cwd: Path, environment: dict[str, str], port: int) -> None:
        with open(self.folder / f"{name}.log", "wb") as log:
            process = subprocess.Popen(
                command, cwd=cwd, env=environment, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT
            )
        self.processes.append((name, process, port))
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline and process.poll() is None:
            with contextlib.suppress(httpx.HTTPError):
                if httpx.get(f"http://127.0.0.1:{port}/healthz{'/' if name == 'backend' else ''}").status_code == 200:
                    return
            time.sleep(0.3)
        raise RuntimeError(f"the {name} did not start:\n{self.log(name)[-3000:]}")

    def log(self, name: str) -> str:
        return (self.folder / f"{name}.log").read_text("utf-8", "replace")

    def start_all(self) -> None:
        environment = self.backend_environment()
        self.prepare_database(environment)
        # The production server and arguments (see the backend's Dockerfile), but on loopback.
        daphne = ["-m", "daphne", "--bind", "127.0.0.1", "--port", str(self.backend_port), "--proxy-headers"]
        self.start(
            "backend", [str(self.backend_python), *daphne, "flobrain.asgi:application"], BACKEND_DIR, environment,
            self.backend_port,
        )
        self.start(
            "gateway", [sys.executable, "-m", "flobrain_mcp"], GATEWAY_DIR, self.gateway_environment(), self.gateway_port
        )

    def stop_all(self) -> None:
        for _, process, _ in reversed(self.processes):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(15)

    def exclude(self, memory_id: str) -> None:
        """Mark a memory excluded in the database: the HTTP endpoint also writes to MongoDB, which is not running."""
        with contextlib.closing(sqlite3.connect(self.database, timeout=30)) as db, db:
            changed = db.execute("UPDATE memory_nodes SET is_excluded = 1 WHERE id = ?", (memory_id,)).rowcount
        if changed != 1:
            raise RuntimeError("the memory to exclude was not found")


# Backend


class User:
    def __init__(self, world: World, name: str) -> None:
        self.world = world
        self.email = f"{name}-{secrets.token_hex(6)}@example.test"
        self.password = world.secret(secrets.token_urlsafe(18))
        world.private_words.add(self.email)
        self.http = httpx.Client(base_url=world.backend_url, timeout=120)
        body = {"name": name, "email": self.email, "password": self.password}
        self.registered = self.http.post("/api/auth/register/", json=body)
        data = self.registered.json()
        self.id = data["userId"]
        self.jwt = world.secret(data["access_token"])
        world.secret(data["refresh_token"])

    def call(self, method: str, path: str, token: str | None = None, **options: Any) -> httpx.Response:
        """Call the backend's memory API with a token, or with the user's own JWT."""
        headers = {"Authorization": f"Bearer {token or self.jwt}"}
        return self.http.request(method, f"/api/memory/{path}", headers=headers, **options)

    def mint(self, **body: Any) -> dict[str, Any]:
        response = self.call("POST", "access-tokens/", json={"label": "Test", **body})
        if response.status_code != 201:
            raise RuntimeError(f"no access token: HTTP {response.status_code}")
        self.world.secret(response.json()["token"])
        return response.json()

    def tokens(self) -> list[dict[str, Any]]:
        return self.call("GET", "access-tokens/").json()["results"]

    def save(self, *contents: str, source: str = "claude") -> dict[str, Any]:
        body = {"source": source, "memories": [{"content": c, "title": f"Note {i}"} for i, c in enumerate(contents)]}
        return self.call("POST", "gateway/import/", json=body).json()

    def find(self, word: str, token: str | None = None) -> list[dict[str, Any]]:
        return self.call("POST", "gateway/search/", token, json={"q": word}).json()["results"]

    def holds(self, word: str) -> bool:
        """Whether the best match for a word is a memory of this user with the word in its text."""
        # Other matches may follow: the fake embedding has few dimensions, so unrelated words can look alike.
        hits = self.find(word)
        return bool(hits) and word in self.call("GET", f"gateway/memories/{hits[0]['id']}/").json()["content"]


def counts(report: dict[str, Any]) -> tuple[int, int, int, int]:
    return report["received"], report["created"], report["duplicates"], len(report["rejected"])


def test_backend(world: World, ann: User, ben: User) -> None:
    with section("BACKEND: access tokens"):
        check("two users register", [ann.registered.status_code, ben.registered.status_code] == [201, 201])
        token = ann.mint(label="Laptop", expires_in_days=30)
        reader = ann.mint(label="Reader", can_write=False)
        check("create: the token is fbm_ and shown once", token["token"].startswith("fbm_") and token["expires_at"])
        listed = ann.call("GET", "access-tokens/")
        check("list: newest first", [t["label"] for t in listed.json()["results"]] == ["Reader", "Laptop"])
        check("list: never the token itself", token["token"] not in listed.text and '"token"' not in listed.text)
        check("the second user's list is empty", ben.tokens() == [])
        who = ann.call("GET", "gateway/whoami/", reader["token"]).json()
        expected = {"user_id": ann.id, "can_write": False, "token_id": reader["id"], "auth": "access_token"}
        check("whoami with an access token", who == expected)
        who = ann.call("GET", "gateway/whoami/").json()
        check("whoami with the user's JWT", (who["user_id"], who["auth"], who["can_write"]) == (ann.id, "session", True))
        check("an access token cannot manage tokens", ann.call("GET", "access-tokens/", token["token"]).status_code == 401)
        foreign = ben.call("DELETE", f"access-tokens/{token['id']}/").status_code
        check("another user's token cannot be revoked", foreign == 404, f"HTTP {foreign}")

    with section("BACKEND: import, search, list and fetch"):
        write = token["token"]
        word = world.word()
        items = [
            {"content": f"The fictional user keeps a {word} on the desk.", "title": "Desk", "importance": 0.8},
            {"content": f"The  fictional user keeps a {word} on the desk. "},
            {"content": "x" * 10_001},
            {"content": "The fictional user drinks green tea.", "type": "summary"},
        ]
        body = {"source": "chatgpt", "memories": items}
        report = ann.call("POST", "gateway/import/", write, json=body).json()
        check("import: received 4, created 2, duplicates 1, rejected 1", counts(report) == (4, 2, 1, 1), counts(report))
        check("import: the bad item is named by position only", [r["index"] for r in report["rejected"]] == [2])
        report = ann.call("POST", "gateway/import/", write, json=body).json()
        check("importing the same again creates nothing", counts(report) == (4, 0, 3, 1), counts(report))
        found = ann.find(word, write)
        check("search finds a word that is only in the text", found and found[0]["title"] == "Desk")
        check("search needs a query", ann.call("POST", "gateway/search/", write, json={}).status_code == 400)
        memory = ann.call("GET", f"gateway/memories/{found[0]['id']}/", write).json()
        check("fetch returns the full text and details", (memory["content"], memory["source"], memory["importance"])
              == (items[0]["content"], "chatgpt", 0.8))
        check("fetch of an unknown id is 404", ann.call("GET", "gateway/memories/nope/", write).status_code == 404)

        ann.save("The fictional user cycles.", "The fictional user paints.", "The fictional user naps.")
        pages, offset = [], 0
        while offset is not None and len(pages) < 5:
            query = {"source": "claude", "limit": 2, "offset": offset}
            page = ann.call("GET", "gateway/memories/", write, params=query).json()
            pages.append(page)
            offset = page["next_offset"]
        rows = [row for page in pages for row in page["results"]]
        check("list: source filter and paging", [len(p["results"]) for p in pages] == [2, 1]
              and {p["total"] for p in pages} == {3} and len({r["id"] for r in rows}) == 3
              and {r["source"] for r in rows} == {"claude"})
        total = ann.call("GET", "gateway/memories/", write).json()["total"]
        check("list without a filter counts everything", total == 5, total)
        check("list never carries the text", all("content" not in row for row in rows))
        others = (ben.find(word), ben.call("GET", f"gateway/memories/{found[0]['id']}/").status_code,
                  ben.call("GET", "gateway/memories/").json()["total"])
        check("the second user sees none of it", others == ([], 404, 0))

    with section("BACKEND: import from text and files"):
        words = [world.word() for _ in range(7)]
        text = f"# About me\n\n1. Collects {words[0]} stamps\n2. **Plays {words[1]} music**\n- ok\n"
        preview = ann.call("POST", "gateway/import/text/", reader["token"],
                           json={"source": "chatgpt", "text": text, "dry_run": True}).json()
        contents = [item["content"] for item in preview["items"]]
        check("text dry run shows the items, also to a read-only token",
              contents == [f"Collects {words[0]} stamps", f"Plays {words[1]} music"], preview["count"])
        check("text dry run saves nothing", ann.call("GET", "gateway/memories/").json()["total"] == total)
        report = ann.call("POST", "gateway/import/text/", write, json={"source": "chatgpt", "text": text}).json()
        check("text import saves them", (report["parsed"], report["created"]) == (2, 2) and ann.holds(words[0]))

        def upload(name: str, data: bytes, token: str = write, **fields: str) -> httpx.Response:
            return ann.call("POST", "gateway/import/file/", token, files={"file": (name, data)},
                            data={"source": "claude", **fields})

        report = upload("memory.md", f"- Grows {words[2]} roses\n- Reads {words[3]} novels\n".encode()).json()
        check(".md file", report["created"] == 2 and report["files"] == [{"name": "memory.md", "items": 2}])
        data = {"memories": [{"content": f"Speaks {words[4]} fluently", "title": "Language"}]}
        report = upload("memory.json", json.dumps(data).encode()).json()
        check(".json file", report["created"] == 1 and ann.find(words[4])[0]["title"] == "Language")
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("a/notes.txt", f"Lives near {words[5]} lake")
            archive.writestr("memories.json", json.dumps([f"Owns a {words[6]} boat"]))
            archive.writestr("conversations.json", json.dumps([{"title": "Chat", "mapping": {}}]))
            archive.writestr("photo.png", b"not a picture")
        report = upload("export.zip", buffer.getvalue()).json()
        check(".zip file: memories saved, chat history and pictures skipped", report["created"] == 2
              and {s["name"].rpartition("/")[2] for s in report["skipped"]} == {"conversations.json", "photo.png"},
              f"created {report['created']}, skipped {len(report['skipped'])}")
        check("every file item can be found by its text", all(ann.holds(w) for w in words[2:]))
        check("a damaged zip is refused", upload("bad.zip", b"PK nothing").status_code == 400)
        check("another file type is refused", upload("run.exe", b"MZ").status_code == 400)

    with section("BACKEND: read-only and revoked tokens"):
        writes = {
            "import": lambda t: ann.call("POST", "gateway/import/", t, json=body),
            "text": lambda t: ann.call("POST", "gateway/import/text/", t, json={"source": "claude", "text": "Hello you"}),
            "file": lambda t: upload("a.txt", b"Hello you", t),
        }
        reads = {
            "whoami": lambda t: ann.call("GET", "gateway/whoami/", t),
            "search": lambda t: ann.call("POST", "gateway/search/", t, json={"q": "tea"}),
            "list": lambda t: ann.call("GET", "gateway/memories/", t),
            "fetch": lambda t: ann.call("GET", f"gateway/memories/{memory['id']}/", t),
        }
        answers = {name: call(reader["token"]) for name, call in writes.items()}
        check("a read-only token is refused on every write", all(
            r.status_code == 403 and r.json()["code"] == "read_only_token" for r in answers.values()
        ), {name: r.status_code for name, r in answers.items()})
        answers = {name: call(reader["token"]).status_code for name, call in reads.items()}
        check("a read-only token can read", set(answers.values()) == {200}, answers)
        check("revoke answers 204", ann.call("DELETE", f"access-tokens/{token['id']}/").status_code == 204)
        answers = {name: call(write).status_code for name, call in (reads | writes).items()}
        check("a revoked token is refused everywhere", set(answers.values()) == {401}, answers)
        own = [ann.call("DELETE", "access-tokens/current/", reader["token"]).status_code for _ in range(2)]
        check("a token can revoke itself, once", own == [204, 401], own)
        check("the user's JWT cannot use that endpoint", ann.call("DELETE", "access-tokens/current/").status_code == 401)
        check("no active token is left", ann.tokens() == [])


# Gateway with a memory access token


async def call(client: Client, tool: str, **arguments: Any) -> dict[str, Any]:
    result = await client.call_tool(tool, arguments)
    if result.is_error:
        raise RuntimeError(f"{tool} failed: {result.content[0].text}")
    return result.structured_content


def connect(world: World, token: str) -> Client:
    return Client(f"{world.gateway_url}/mcp", auth=BearerAuth(token))


def mcp_status(world: World, token: str | None) -> httpx.Response:
    """A plain request, because the SDK client hides the HTTP status."""
    headers = {"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    return httpx.post(f"{world.gateway_url}/mcp", json=body, headers=headers, timeout=60)


async def test_gateway(world: World, ann: User, ben: User) -> None:
    ann_token, ben_token = ann.mint(label="Gateway"), ben.mint(label="Gateway")
    word = world.word()

    with section("GATEWAY: tools with a memory access token"):
        health = httpx.get(f"{world.gateway_url}/healthz")
        check("healthz", (health.status_code, health.json()) == (200, {"status": "ok"}))
        async with connect(world, ann_token["token"]) as client:
            check("the four tools are listed", {t.name for t in (await client.list_tools()).tools} == TOOLS)
            prompt = await client.get_prompt("share_memories_with_flobrain", {"assistant": "chatgpt"})
            check("the prompt has its text", "import_memories" in prompt.messages[0].content.text)
            text = f"The fictional user repairs {word} clocks."
            memories = [{"content": text, "title": "Hobby"}, {"content": text}, {"content": ""}]
            report = await call(client, "import_memories", source="Gemini", memories=memories)
            check("import: received 3, created 1, duplicates 1, rejected 1", counts(report) == (3, 1, 1, 1), counts(report))
            hits = (await call(client, "search", query=word))["results"]
            check("search finds it by its text", hits and hits[0]["title"] == "Hobby")
            memory = await call(client, "fetch", id=hits[0]["id"])
            check("fetch returns the text", (memory["text"], memory["metadata"]["source"]) == (text, "gemini"))
            page = await call(client, "list_memories", source="gemini")
            check("list by source", (page["total"], page["memories"][0]["id"]) == (1, memory["id"]))
            page = await call(client, "list_memories", limit=2)
            check("list pages through everything", page["next_offset"] == 2 and page["total"] > 2, page["total"])
            row = ann.call("GET", f"gateway/memories/{memory['id']}/").json()
            check("the backend has the same memory", row["content"] == text)

    with section("GATEWAY: a full batch"):
        async with connect(world, ann_token["token"]) as client:
            # Different words in every memory, because the cost of saving grows with the text.
            batch = [{"content": " ".join(secrets.token_hex(4) for _ in range(1100))[:9_900]} for _ in range(25)]
            started = time.monotonic()
            report = await call(client, "import_memories", source="bulk", memories=batch)
            check("25 memories of 9,900 characters in one call", counts(report) == (25, 25, 0, 0),
                  f"{time.monotonic() - started:.1f} s")

    with section("GATEWAY: what must stay hidden"):
        hidden_word = world.word()
        ann.save(f"The fictional user hid a {hidden_word}.", source="hidden")
        hidden = ann.find(hidden_word)[0]
        async with connect(world, ann_token["token"]) as client:
            before = await call(client, "search", query=hidden_word)
            world.exclude(hidden["id"])
            after = await call(client, "search", query=hidden_word)
            listed = [hidden["id"] in [hit["id"] for hit in answer["results"]] for answer in (before, after)]
            check("an excluded memory leaves search", listed == [True, False])
            check("... and the list", (await call(client, "list_memories", source="hidden"))["total"] == 0)
            gone = await client.call_tool("fetch", {"id": hidden["id"]})
            unknown = await client.call_tool("fetch", {"id": "does-not-exist"})
            check("... and fetch, which answers as for an unknown id", gone.is_error and gone.content == unknown.content)
        async with connect(world, ben_token["token"]) as client:
            check("the second user finds nothing", (await call(client, "search", query=word))["results"] == [])
            check("the second user lists nothing", (await call(client, "list_memories"))["total"] == 0)
            foreign = await client.call_tool("fetch", {"id": memory["id"]})
            check("the second user cannot fetch it", foreign.is_error and foreign.content == unknown.content)

    with section("GATEWAY: read-only, revoked and wrong tokens"):
        reader = ann.mint(can_write=False)
        async with connect(world, reader["token"]) as client:
            hits = (await call(client, "search", query=word))["results"]
            check("a read-only token can search", memory["id"] in [hit["id"] for hit in hits])
            result = await client.call_tool("import_memories", {"source": "claude", "memories": [{"content": "No."}]})
            check("a read-only token cannot import", result.is_error and "read" in result.content[0].text.lower())
            ann.call("DELETE", f"access-tokens/{reader['id']}/")
            result = await client.call_tool("search", {"query": word})
            check("a token revoked during a session gets no more data", result.is_error)
        check("... and then HTTP 401", mcp_status(world, reader["token"]).status_code == 401)
        for name, bad in (("no token", None), ("a made-up token", "fbm_" + secrets.token_urlsafe(32))):
            answer = mcp_status(world, bad)
            challenge = answer.headers.get("www-authenticate", "")
            check(f"{name} gets HTTP 401 that points to the sign-in",
                  answer.status_code == 401 and "resource_metadata=" in challenge, answer.status_code)

    for user, token in ((ann, ann_token), (ben, ben_token)):
        user.call("DELETE", f"access-tokens/{token['id']}/")


# Gateway OAuth


def query(url: str) -> dict[str, str]:
    return {name: values[0] for name, values in parse_qs(urlsplit(url).query).items()}


class Assistant:
    """An OAuth client, plus the browser in which the user signs in."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.http = httpx.Client(base_url=world.gateway_url, timeout=60)
        body = {"redirect_uris": [CALLBACK], "client_name": "E2E Assistant", "token_endpoint_auth_method": "none"}
        self.registration = self.http.post("/register", json=body)
        self.client_id = self.registration.json()["client_id"]

    def open_page(self) -> httpx.Response:
        self.verifier, self.state = self.world.secret(secrets.token_urlsafe(48)), secrets.token_urlsafe(16)
        digest = hashlib.sha256(self.verifier.encode()).digest()
        self.redirect = self.http.get("/authorize", params={
            "client_id": self.client_id, "response_type": "code", "redirect_uri": CALLBACK, "state": self.state,
            "code_challenge": base64.urlsafe_b64encode(digest).decode().rstrip("="), "code_challenge_method": "S256",
            "resource": f"{self.world.gateway_url}/mcp", "scope": BOTH,
        })
        self.page = self.http.get(self.redirect.headers["location"])
        return self.page

    def submit(self, email: str, password: str, write: bool = True, action: str = "allow") -> httpx.Response:
        def hidden(name: str) -> str:
            return unescape(re.search(rf'name="{name}" value="([^"]*)"', self.page.text)[1])

        form = {"request": hidden("request"), "csrf": hidden("csrf"), "email": email, "password": password}
        form |= {"action": action} | ({"allow_write": "yes"} if write else {})
        return self.http.post("/oauth/login", data=form, headers={"Origin": self.world.gateway_url})

    def token(self, **fields: str) -> httpx.Response:
        response = self.http.post("/token", data={"client_id": self.client_id, **fields})
        if response.status_code == 200:
            for name in ("access_token", "refresh_token"):
                self.world.secret(response.json()[name])
        return response

    def redeem(self, answer: httpx.Response, verifier: str | None = None) -> httpx.Response:
        code = self.world.secret(query(answer.headers["location"])["code"])
        return self.token(grant_type="authorization_code", code=code, redirect_uri=CALLBACK,
                          code_verifier=verifier or self.verifier)

    def refresh(self, refresh_token: str) -> httpx.Response:
        return self.token(grant_type="refresh_token", refresh_token=refresh_token)

    def connect(self, user: User, write: bool = True) -> dict[str, Any]:
        self.open_page()
        return self.redeem(self.submit(user.email, user.password, write)).json()


async def test_oauth(world: World, ann: User, ben: User) -> None:
    base = world.gateway_url
    word = world.word()

    with section("OAUTH: discovery and registration"):
        challenge = mcp_status(world, None).headers["www-authenticate"]
        resource = httpx.get(re.search(r'resource_metadata="([^"]+)"', challenge)[1]).json()
        check("protected resource metadata", resource["resource"] == f"{base}/mcp"
              and [s.rstrip("/") for s in resource["authorization_servers"]] == [base])
        server = httpx.get(f"{base}/.well-known/oauth-authorization-server").json()
        endpoints = {name: server[f"{name}_endpoint"] for name in ("authorization", "token", "registration", "revocation")}
        check("authorization server metadata", server["issuer"].rstrip("/") == base
              and server["code_challenge_methods_supported"] == ["S256"]
              and all(url.startswith(f"{base}/") for url in endpoints.values()))
        assistant = Assistant(world)
        check("dynamic registration", assistant.registration.status_code == 201)

    with section("OAUTH: sign-in and code exchange"):
        page = assistant.open_page()
        check("authorize leads to the sign-in page", assistant.redirect.status_code == 302 and page.status_code == 200
              and "E2E Assistant" in page.text and "frame-ancestors 'none'" in page.headers["content-security-policy"])
        wrong = assistant.submit(ann.email, world.secret(secrets.token_urlsafe(18)))
        check("a wrong password is refused", wrong.status_code == 400 and "location" not in wrong.headers)
        check("... and creates no access token", ann.tokens() == [])
        right = assistant.submit(ann.email, ann.password)
        back = right.headers.get("location", "")
        check("the right password goes back to the client with code and state", right.status_code == 303
              and back.startswith(f"{CALLBACK}?") and query(back).get("state") == assistant.state)
        bad = assistant.redeem(right, verifier=secrets.token_urlsafe(48))
        check("a wrong PKCE verifier is refused", bad.status_code == 400 and bad.json()["error"] == "invalid_grant")
        answer = assistant.redeem(right)
        first = answer.json()
        check("the code and the PKCE verifier give tokens", answer.status_code == 200 and first["scope"] == BOTH)
        listed = ann.tokens()
        check("the connection is in the user's token list", [t["label"] for t in listed] == ["E2E Assistant"])

    with section("OAUTH: using, refreshing and ending a connection"):
        async with connect(world, first["access_token"]) as client:
            memories = [{"content": f"The fictional user sails to {word}."}]
            report = await call(client, "import_memories", source="chatgpt", memories=memories)
            hits = (await call(client, "search", query=word))["results"]
            check("MCP tools work with the access token", report["created"] == 1 and word in (await call(client, "fetch", id=hits[0]["id"]))["text"])
        check("the memory belongs to the user who signed in", ann.holds(word) and ben.find(word) == [])

        answer = assistant.refresh(first["refresh_token"])
        second = answer.json()
        check("refresh gives new tokens", answer.status_code == 200
              and second["refresh_token"] != first["refresh_token"] and second["access_token"] != first["access_token"])
        check("the new access token works", mcp_status(world, second["access_token"]).status_code == 200)
        reused = assistant.refresh(first["refresh_token"])
        check("the old refresh token is refused", (reused.status_code, reused.json()["error"]) == (400, "invalid_grant"))
        after = [mcp_status(world, second["access_token"]).status_code, assistant.refresh(second["refresh_token"]).status_code]
        check("... and its reuse ended the whole connection", after == [401, 400], after)
        check("... and deleted its FloBrain token", ann.tokens() == [])

        third = assistant.connect(ann)
        check("a new connection is listed", len(ann.tokens()) == 1)
        revoked = assistant.http.post("/revoke", data={"client_id": assistant.client_id, "token": third["refresh_token"]})
        after = [mcp_status(world, third["access_token"]).status_code, assistant.refresh(third["refresh_token"]).status_code]
        check("revoke ends it", revoked.status_code == 200 and after == [401, 400], after)
        check("... and its FloBrain token is gone from the list", ann.tokens() == [])

    with section("OAUTH: the user stays in control"):
        limited = assistant.connect(ben, write=False)
        [entry] = ben.tokens()
        check("without consent to write, both tokens are read-only",
              limited["scope"] == "memories:read" and entry["can_write"] is False)
        async with connect(world, limited["access_token"]) as client:
            result = await client.call_tool("import_memories", {"source": "claude", "memories": [{"content": "No."}]})
            check("... and import is refused", result.is_error)
            ben.call("DELETE", f"access-tokens/{entry['id']}/")
            result = await client.call_tool("search", {"query": word})
            check("removing it in FloBrain stops the data at once", result.is_error)
        after = [mcp_status(world, limited["access_token"]).status_code, assistant.refresh(limited["refresh_token"]).status_code]
        check("... and ends the connection", after == [401, 400], after)
        direct, kept = ben.mint()["token"], assistant.connect(ben)
        new = world.secret(secrets.token_urlsafe(18))
        changed = ben.http.post("/api/profile/change-password/", headers={"Authorization": f"Bearer {ben.jwt}"},
                                json={"current_password": ben.password, "new_password": new})
        ben.password = new
        check("a password change ends access tokens", changed.status_code == 200 and ben.tokens() == []
              and ben.call("GET", "gateway/whoami/", direct).status_code == 401)
        headers = {"Authorization": f"Bearer {kept['access_token']}", "Accept": "application/json, text/event-stream"}
        body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "list_memories", "arguments": {}}}
        used = httpx.post(f"{base}/mcp", json=body, headers=headers).json()
        after = [mcp_status(world, kept["access_token"]).status_code, assistant.refresh(kept["refresh_token"]).status_code]
        check("... and connections", bool(used.get("error") or used["result"].get("isError")) and after == [401, 400], after)
        assistant.open_page()
        cancelled = assistant.submit("", "", action="cancel")
        check("cancel tells the client access_denied", query(cancelled.headers["location"])["error"] == "access_denied")


def test_logs(world: World) -> None:
    with section("LOGS"):
        gateway, backend = world.log("gateway"), world.log("backend")
        check("the gateway logged its tool calls", "tool=import_memories" in gateway)
        leaks = sum(value in gateway for value in world.secrets | world.private_words)
        check("the gateway log holds no password, token, email, memory or search text", leaks == 0, f"{leaks} found")
        leaks = sum(value in backend for value in world.secrets | world.private_words)
        check("the backend log holds none either", leaks == 0, f"{leaks} found")
        errors = [name for name, log in (("gateway", gateway), ("backend", backend)) if "Traceback" in log]
        check("no server logged a traceback", not errors, ", ".join(errors))


def digest(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def main() -> int:
    parser = argparse.ArgumentParser(description="End-to-end test of the backend and the memory gateway")
    parser.add_argument("--backend-python", type=Path, default=BACKEND_DIR / ".venv" / VENV_PYTHON)
    parser.add_argument("--show-logs", action="store_true", help="print the end of both server logs")
    args = parser.parse_args()
    if not args.backend_python.exists():
        parser.error(f"no Python at {args.backend_python}: create the backend's .venv or give --backend-python")

    started, owner_database = time.monotonic(), digest(OWNER_DATABASE)
    folder = Path(tempfile.mkdtemp(prefix=DIR_PREFIX)).resolve()
    world = World(folder, args.backend_python.absolute())
    try:
        with section("SERVERS"):
            world.start_all()
            check("backend and gateway are up", True, f"{time.monotonic() - started:.0f} s")
            ann, ben = User(world, "ann"), User(world, "ben")
            test_backend(world, ann, ben)
            asyncio.run(test_gateway(world, ann, ben))
            asyncio.run(test_oauth(world, ann, ben))
            test_logs(world)
        if args.show_logs:
            for name, _, _ in world.processes:
                print(f"\n--- {name} log ---\n{world.log(name)[-6000:]}")
    finally:
        print("\nCLEANUP")
        world.stop_all()
        for _ in range(20):  # Windows lets go of a stopped process's files a moment later.
            shutil.rmtree(folder, ignore_errors=True)
            if not folder.exists():
                break
            time.sleep(0.5)
        ports = [port for _, _, port in world.processes]
        check("both servers are stopped", not any(is_listening(port) for port in ports))
        check("the temporary folder is deleted", not folder.exists(), "" if not folder.exists() else folder)
        check("the local development database is unchanged", digest(OWNER_DATABASE) == owner_database)
    print(f"\n{passed} passed, {failed} failed in {time.monotonic() - started:.0f} s")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
