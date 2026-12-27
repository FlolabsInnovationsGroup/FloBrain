"""A live demo on this computer: the real backend, the real gateway, and a page that plays the assistant.

    .venv/Scripts/python.exe scripts/demo.py        (Linux and macOS: .venv/bin/python)

Starts the FloBrain backend on a throwaway database and the gateway with OAuth on, both on 127.0.0.1 only. It adds a
demo user with a few invented memories and serves a page at http://127.0.0.1:8780 that connects through the gateway's
own sign-in page and then calls the MCP tools, as ChatGPT or Claude would. The page shows the demo user's sign-in.

Needs both virtual environments, like e2e_live.py. Stop it with Ctrl+C (or --stop-file); the folder it made is then
deleted. The demo database uses the test embedding model, so search matches words, not meaning.
"""

import argparse
import asyncio
import base64
import hashlib
import json
import secrets
import shutil
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx

import e2e_live as e

CLIENT_NAME = "Demo Assistant"
MEMORIES = (
    ("Coffee order", "The user drinks dark roast coffee without sugar, and switches to green tea after 3 pm."),
    ("Project Atlas", "Project Atlas is the user's warehouse robot project. Its pilot launch is planned for 14 March."),
    ("Weekly routine", "The team standup is at 9:30 on weekdays. Friday afternoons are kept free for code review."),
    ("Tools", "The user writes mostly Python, uses VS Code, and prefers short answers with a code example first."),
    ("Travel", "The user is planning a trip to Istanbul in May and wants a hotel near the Galata Tower."),
)
TOOLS = ("search", "fetch", "list_memories", "import_memories")

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FloBrain memory gateway: live demo</title>
<style>
:root{color-scheme:light dark;--bg:#f5f4f7;--card:#fff;--text:#1f1a24;--muted:#625a6b;--line:#8b8394;
--accent:#6d28d9;--on-accent:#fff;--error:#a61b1b;--ok:#17663a;--code:#efecf3}
@media (prefers-color-scheme:dark){:root{--bg:#131016;--card:#1d1922;--text:#f1edf5;--muted:#b3aabd;--line:#7a7185;
--accent:#c4a7fb;--on-accent:#1f1a24;--error:#ff9d9d;--ok:#8fe0b0;--code:#15121a}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.5 system-ui,sans-serif}
main{max-width:1080px;margin:0 auto;padding:1.5rem 1rem 3rem}
h1{font-size:1.5rem;margin:0 0 .25rem}
h2{font-size:1.05rem;margin:0 0 .25rem}
p{margin:.25rem 0 .75rem}
.muted{color:var(--muted);font-size:.9rem}
.grid{display:grid;gap:1rem;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));align-items:start}
.card{background:var(--card);border-radius:12px;padding:1.25rem}
.wide{grid-column:1/-1}
label{display:block;font-weight:600;font-size:.9rem;margin:.5rem 0 .25rem}
input[type=text],textarea,select{width:100%;min-height:40px;font:inherit;color:inherit;background:transparent;
border:1px solid var(--line);border-radius:8px;padding:.45rem .65rem}
textarea{min-height:5.5rem;resize:vertical}
.row{display:flex;gap:.5rem;align-items:end}
.row>*{flex:1}
.row>button{flex:none}
button,a.button{display:inline-block;min-height:40px;padding:.45rem 1rem;font:inherit;font-weight:600;border-radius:8px;
cursor:pointer;border:1px solid var(--accent);background:var(--accent);color:var(--on-accent);text-decoration:none}
button.quiet{background:transparent;color:inherit;border-color:var(--line)}
button:disabled{opacity:.55;cursor:default}
code,pre{font:13px/1.45 ui-monospace,Consolas,monospace;background:var(--code);border-radius:6px}
code{padding:.1rem .35rem;overflow-wrap:anywhere}
pre{margin:.5rem 0 0;padding:.75rem;max-height:22rem;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}
ul.list{list-style:none;margin:.75rem 0 0;padding:0}
ul.list li{border-top:1px solid color-mix(in srgb,var(--line) 40%,transparent);padding:.55rem 0}
ul.list li button{min-height:32px;padding:.15rem .7rem;font-weight:500}
.title{font-weight:600}
.ok{color:var(--ok);font-weight:600}
.error{color:var(--error);font-weight:600}
table{width:100%;border-collapse:collapse;margin-top:.75rem;font-size:.92rem}
th,td{text-align:left;padding:.4rem .5rem .4rem 0;border-top:1px solid color-mix(in srgb,var(--line) 40%,transparent)}
th{border-top:0;color:var(--muted);font-weight:600}
dl{display:grid;grid-template-columns:max-content 1fr;gap:.25rem .9rem;margin:.5rem 0}
dt{color:var(--muted)}dd{margin:0;overflow-wrap:anywhere}
[hidden]{display:none!important}
</style></head><body><main>
<h1>FloBrain memory gateway: live demo</h1>
<p class="muted">This page plays the part of an AI assistant. Everything below goes through the real MCP server at
<code id="mcp-url"></code>, which reads and writes a throwaway FloBrain backend on this computer.</p>

<div class="grid">
<section class="card wide" id="signed-out" hidden>
<h2>1. Connect the assistant to FloBrain</h2>
<p>The button starts the same OAuth sign-in that ChatGPT and Claude use. Sign in with this demo account:</p>
<dl><dt>Email</dt><dd><code id="email"></code></dd><dt>Password</dt><dd><code id="password"></code></dd></dl>
<a class="button" href="/connect">Connect to FloBrain</a>
</section>

<section class="card wide" id="signed-in" hidden>
<h2>Connected</h2>
<p><span class="ok" id="signed">The assistant is signed in.</span> Granted: <code id="scope"></code>. Tools it was offered:
<code id="tools"></code></p>
<button class="quiet" id="disconnect">Disconnect the assistant</button>
<span id="disconnect-result" class="muted"></span>
</section>

<section class="card tool" hidden>
<h2>2. Ask FloBrain for memories</h2>
<p class="muted">Calls the <code>search</code> tool, then <code>fetch</code> for the one you open.</p>
<form id="search-form" class="row"><div><label for="q">Search for</label>
<input type="text" id="q" value="coffee" autocomplete="off"></div><button>Search</button></form>
<div id="search-status" class="muted"></div><ul class="list" id="hits"></ul>
<div id="memory" hidden><h2 id="memory-title" style="margin-top:1rem"></h2><p id="memory-text"></p>
<p class="muted" id="memory-meta"></p></div>
</section>

<section class="card tool" hidden>
<h2>3. Send a memory to FloBrain</h2>
<p class="muted">Calls the <code>import_memories</code> tool, as an assistant does when asked to share what it knows.</p>
<form id="import-form">
<label for="source">Coming from</label>
<select id="source"><option>chatgpt</option><option>claude</option><option>gemini</option></select>
<label for="title">Title</label><input type="text" id="title" value="Reading" autocomplete="off">
<label for="content">Memory</label>
<textarea id="content">The user is reading Dune and wants a reminder to finish it before the new year.</textarea>
<p style="margin-top:.75rem"><button>Send to FloBrain</button></p></form>
<div id="import-status"></div>
</section>

<section class="card wide tool" hidden>
<h2>4. Everything FloBrain holds for this user</h2>
<p class="muted">Calls the <code>list_memories</code> tool. A memory sent in step 3 appears here with its source.</p>
<button class="quiet" id="refresh">Refresh the list</button>
<table><thead><tr><th>Title</th><th>Source</th><th>Type</th><th>Saved</th></tr></thead><tbody id="rows"></tbody></table>
</section>

<section class="card wide">
<h2>The last MCP call, exactly as sent and answered</h2>
<pre id="log">Nothing yet.</pre>
</section>

<section class="card wide">
<h2>Try it with a real assistant on this computer</h2>
<p>While this demo runs, Claude Code can use the same server. Run this in a terminal, then type <code>/mcp</code> in
Claude Code and sign in with the demo account. No public address is needed for this.</p>
<pre id="claude-command"></pre>
</section>
</div></main>
<script>
const $ = id => document.getElementById(id);
const show = (selector, on) => document.querySelectorAll(selector).forEach(node => node.hidden = !on);

async function post(path, body) {
  const response = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json", "X-Demo": "1"},
                                      body: JSON.stringify(body || {})});
  return response.json();
}

async function tool(name, args) {
  const answer = await post("/api/tool", {tool: name, arguments: args});
  $("log").textContent = "tools/call " + JSON.stringify({name: name, arguments: args}, null, 1) + "\\n\\n-> " +
    JSON.stringify(answer.error ? {error: answer.error} : answer.result, null, 1);
  if (answer.error) throw new Error(answer.error);
  return answer.result;
}

async function refresh() {
  const body = $("rows");
  try {
    const page = await tool("list_memories", {limit: 50});
    body.replaceChildren(...page.memories.map(memory => {
      const row = document.createElement("tr");
      for (const text of [memory.title, memory.source || "", memory.type, memory.created_at.slice(0, 19).replace("T", " ")]) {
        row.appendChild(document.createElement("td")).textContent = text;
      }
      return row;
    }));
  } catch (error) {
    body.replaceChildren();
    const cell = body.appendChild(document.createElement("tr")).appendChild(document.createElement("td"));
    cell.colSpan = 4; cell.className = "error"; cell.textContent = error.message;
  }
}

$("search-form").addEventListener("submit", async event => {
  event.preventDefault();
  $("memory").hidden = true; $("hits").replaceChildren();
  $("search-status").className = "muted"; $("search-status").textContent = "Searching...";
  try {
    const found = await tool("search", {query: $("q").value});
    $("search-status").textContent = found.results.length + " result" + (found.results.length === 1 ? "" : "s");
    for (const hit of found.results) {
      const item = $("hits").appendChild(document.createElement("li"));
      const title = item.appendChild(document.createElement("span"));
      title.className = "title"; title.textContent = hit.title + " ";
      const open = item.appendChild(document.createElement("button"));
      open.className = "quiet"; open.textContent = "Open";
      open.addEventListener("click", async () => {
        const memory = await tool("fetch", {id: hit.id});
        $("memory-title").textContent = memory.title; $("memory-text").textContent = memory.text;
        $("memory-meta").textContent = "source: " + (memory.metadata.source || "none") + " | type: " +
          memory.metadata.type + " | id: " + memory.id;
        $("memory").hidden = false;
      });
    }
  } catch (error) { $("search-status").className = "error"; $("search-status").textContent = error.message; }
});

$("import-form").addEventListener("submit", async event => {
  event.preventDefault();
  const status = $("import-status");
  status.className = "muted"; status.textContent = "Sending...";
  try {
    const report = await tool("import_memories", {source: $("source").value,
      memories: [{title: $("title").value, content: $("content").value}]});
    status.className = report.created ? "ok" : "muted";
    status.textContent = "received " + report.received + ", created " + report.created + ", duplicates " +
      report.duplicates + ", rejected " + report.rejected.length;
    refresh();
  } catch (error) { status.className = "error"; status.textContent = error.message; }
});

$("refresh").addEventListener("click", refresh);

$("disconnect").addEventListener("click", async () => {
  const answer = await post("/api/disconnect");
  $("disconnect-result").textContent = " Revoke answered HTTP " + answer.revoke_status +
    "; the old token now gets HTTP " + answer.status_after + " from the MCP server.";
  $("disconnect").disabled = true;
  $("signed").className = "muted"; $("signed").textContent = "The assistant was disconnected.";
  show(".tool", false);
  setTimeout(load, 6000);
});

async function load() {
  const state = await (await fetch("/api/state")).json();
  $("mcp-url").textContent = state.mcp_url;
  $("email").textContent = state.email; $("password").textContent = state.password;
  $("claude-command").textContent = "claude mcp add --transport http flobrain-demo " + state.mcp_url;
  show("#signed-out", !state.connected); show("#signed-in", state.connected); show(".tool", state.connected);
  if (state.connected) {
    $("scope").textContent = state.scope; $("tools").textContent = state.tools.join(", ");
    $("disconnect").disabled = false; $("disconnect-result").textContent = "";
    $("signed").className = "ok"; $("signed").textContent = "The assistant is signed in.";
    refresh();
  }
  if (state.error) { $("log").textContent = state.error; }
}
load();
</script></body></html>
"""


class Demo:
    """The assistant's side: one OAuth client and, once connected, its tokens."""

    def __init__(self, world: e.World, user: e.User, port: int) -> None:
        self.world, self.user = world, user
        self.url = f"http://127.0.0.1:{port}"
        self.callback = f"{self.url}/callback"
        self.http = httpx.Client(base_url=world.gateway_url, timeout=60)
        self.client_id: str | None = None
        self.pending: dict[str, str] = {}  # state -> PKCE verifier
        self.tokens: dict[str, Any] | None = None
        self.tools: list[str] = []
        self.error: str | None = None

    def authorize_url(self) -> str:
        if self.client_id is None:
            body = {"redirect_uris": [self.callback], "client_name": CLIENT_NAME, "token_endpoint_auth_method": "none"}
            self.client_id = self.http.post("/register", json=body).raise_for_status().json()["client_id"]
        verifier, state = secrets.token_urlsafe(48), secrets.token_urlsafe(16)
        self.pending = {state: verifier}
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        return f"{self.world.gateway_url}/authorize?" + urlencode({
            "client_id": self.client_id, "response_type": "code", "redirect_uri": self.callback, "state": state,
            "code_challenge": challenge, "code_challenge_method": "S256", "resource": f"{self.world.gateway_url}/mcp",
            "scope": e.BOTH,
        })

    def finish(self, query: dict[str, str]) -> None:
        """Handle the redirect back from the sign-in page: swap the code for tokens and list the tools."""
        self.tokens, self.error = None, None
        verifier = self.pending.pop(query.get("state", ""), None)
        if verifier is None:
            self.error = "The sign-in answer did not belong to this page's request, so it was ignored."
        elif "code" not in query:
            self.error = f"FloBrain did not connect the assistant: {query.get('error', 'no code')}"
        else:
            answer = self.http.post("/token", data={
                "client_id": self.client_id, "grant_type": "authorization_code", "code": query["code"],
                "redirect_uri": self.callback, "code_verifier": verifier,
            })
            if answer.status_code != 200:
                self.error = f"The token request failed with HTTP {answer.status_code}."
                return
            self.tokens = answer.json()
            self.tools = asyncio.run(self._list_tools())

    async def _list_tools(self) -> list[str]:
        async with e.connect(self.world, self.tokens["access_token"]) as client:
            return sorted(tool.name for tool in (await client.list_tools()).tools)

    def call_tool(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if self.tokens is None:
            return {"error": "The assistant is not connected."}
        if tool not in TOOLS:
            return {"error": "This demo calls only the gateway's four tools."}

        async def run() -> dict[str, Any]:
            async with e.connect(self.world, self.tokens["access_token"]) as client:
                result = await client.call_tool(tool, arguments)
                if result.is_error:
                    return {"error": result.content[0].text if result.content else "The tool reported an error."}
                return {"result": result.structured_content}

        try:
            return asyncio.run(run())
        except Exception as error:  # Shown on the page: a refused token ends up here.
            return {"error": f"{type(error).__name__}: {error}"[:400]}

    def disconnect(self) -> dict[str, Any]:
        if self.tokens is None:
            return {"error": "The assistant is not connected."}
        token = self.tokens["access_token"]
        revoked = self.http.post("/revoke", data={"client_id": self.client_id, "token": token})
        after = e.mcp_status(self.world, token).status_code
        self.tokens, self.tools = None, []
        return {"revoke_status": revoked.status_code, "status_after": after}

    def state(self) -> dict[str, Any]:
        return {
            "connected": self.tokens is not None, "scope": (self.tokens or {}).get("scope"), "tools": self.tools,
            "mcp_url": f"{self.world.gateway_url}/mcp", "email": self.user.email, "password": self.user.password,
            "error": self.error,
        }


def handler_for(demo: Demo) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:  # The callback's address holds a code.
            pass

        def send(self, status: int, body: bytes, content_type: str, location: str | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            if location:
                self.send_header("Location", location)
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, value: Any, status: int = 200) -> None:
            self.send(status, json.dumps(value).encode(), "application/json")

        def do_GET(self) -> None:
            url = urlsplit(self.path)
            if url.path == "/":
                self.send(200, PAGE.encode(), "text/html; charset=utf-8")
            elif url.path == "/api/state":
                self.send_json(demo.state())
            elif url.path == "/connect":
                self.send(302, b"", "text/plain", demo.authorize_url())
            elif url.path == "/callback":
                demo.finish({name: values[0] for name, values in parse_qs(url.query).items()})
                self.send(302, b"", "text/plain", "/")
            else:
                self.send(404, b"Not found", "text/plain")

        def do_POST(self) -> None:
            # A custom header cannot be sent by another website's page, so only this page can call the tools.
            if self.headers.get("X-Demo") != "1":
                self.send_json({"error": "Only the demo page may call this."}, 403)
                return
            try:
                body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 200_000)) or b"{}")
            except ValueError:
                self.send_json({"error": "The request was not JSON."}, 400)
                return
            if self.path == "/api/tool":
                arguments = body.get("arguments")
                self.send_json(demo.call_tool(str(body.get("tool")), arguments if isinstance(arguments, dict) else {}))
            elif self.path == "/api/disconnect":
                self.send_json(demo.disconnect())
            else:
                self.send_json({"error": "Not found"}, 404)

    return Handler


def main() -> int:
    parser = argparse.ArgumentParser(description="Live demo of the backend and the memory gateway on this computer")
    parser.add_argument("--backend-python", type=Path, default=e.BACKEND_DIR / ".venv" / e.VENV_PYTHON)
    parser.add_argument("--port", type=int, default=8780, help="port of the demo page")
    parser.add_argument("--gateway-port", type=int, default=8765, help="port of the MCP server")
    parser.add_argument("--minutes", type=float, default=60, help="stop by itself after this long")
    parser.add_argument("--stop-file", type=Path, help="stop as soon as this file exists")
    args = parser.parse_args()
    if not args.backend_python.exists():
        parser.error(f"no Python at {args.backend_python}: create the backend's .venv or give --backend-python")
    for port in (args.port, args.gateway_port):
        if e.is_listening(port):
            parser.error(f"port {port} is in use: stop what uses it, or choose another with --port or --gateway-port")

    owner_database = e.digest(e.OWNER_DATABASE)
    folder = Path(tempfile.mkdtemp(prefix=e.DIR_PREFIX)).resolve()
    world = e.World(folder, args.backend_python.absolute())
    world.gateway_port, world.gateway_url = args.gateway_port, f"http://127.0.0.1:{args.gateway_port}"
    server = None
    try:
        print("Starting the backend and the gateway (about 20 seconds)...", flush=True)
        world.start_all()
        user = e.User(world, "demo")
        memories = [{"title": title, "content": content} for title, content in MEMORIES]
        user.call("POST", "gateway/import/", json={"source": "flobrain", "memories": memories}).raise_for_status()

        demo = Demo(world, user, args.port)
        server = ThreadingHTTPServer(("127.0.0.1", args.port), handler_for(demo))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print(f"READY  open {demo.url}  (MCP server: {world.gateway_url}/mcp)", flush=True)
        print("Press Ctrl+C to stop.", flush=True)

        deadline = time.monotonic() + args.minutes * 60
        while time.monotonic() < deadline and not (args.stop_file and args.stop_file.exists()):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        print("Stopping...", flush=True)
        if server is not None:
            server.shutdown()
        world.stop_all()
        for _ in range(20):  # Windows lets go of a stopped process's files a moment later.
            shutil.rmtree(folder, ignore_errors=True)
            if not folder.exists():
                break
            time.sleep(0.5)
        unchanged = e.digest(e.OWNER_DATABASE) == owner_database
        print(f"STOPPED  temporary folder deleted: {not folder.exists()}; local database unchanged: {unchanged}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
