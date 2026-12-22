# FloBrain memory gateway (flobrain_mcp)

This is a standalone MCP server that lets assistants such as Claude and ChatGPT read a user's FloBrain memories (`search`, `fetch`, `list_memories`) and save memories the user chose to share (`import_memories`). It is a first test build that runs on a local SQLite test store seeded with one synthetic memory. A second adapter for the FloBrain REST API is written and unit-tested against a fake HTTP transport, but has not been run against a live backend. The server has been exercised with protocol clients on one Windows machine and has **not** yet been connected to live ChatGPT or claude.ai.

## Quick start

You need Python 3.12 or newer. Run every command from the `flobrain-mcp` folder; the package is run from source and is not installed into the venv.

The tokens below (`local-rw-token`, `local-other-token`) are for testing on your own machine with synthetic data only. For anything else, generate random ones (see "Connecting an assistant").

### Windows PowerShell

```powershell
# Skip this line if .venv already exists
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

# Terminal 1: set two tokens (two owners) and start the server
$env:FLOBRAIN_MCP_TOKENS = "local-rw-token=test-user,local-other-token=second-user"
.venv\Scripts\python.exe -m flobrain_mcp
```

```powershell
# Terminal 2, same folder: run the end-to-end check
.venv\Scripts\python.exe scripts\smoke.py http://127.0.0.1:8765 --token local-rw-token --other-token local-other-token
```

### bash

On Git Bash for Windows:

```bash
# Skip this line if .venv already exists
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-dev.txt

# Terminal 1
FLOBRAIN_MCP_TOKENS="local-rw-token=test-user,local-other-token=second-user" .venv/Scripts/python.exe -m flobrain_mcp
```

```bash
# Terminal 2
.venv/Scripts/python.exe scripts/smoke.py http://127.0.0.1:8765 --token local-rw-token --other-token local-other-token
```

On Linux or macOS (not verified), create the venv with `python3.12 -m venv .venv` and use `.venv/bin/python` in place of `.venv/Scripts/python.exe`.

The server listens on `http://127.0.0.1:8765/mcp`. Stop it with Ctrl+C. The smoke script prints one `PASS` or `FAIL` line per check, ends with `All checks passed`, and exits non-zero on any failure.

### Local clients over stdio

```powershell
.venv\Scripts\python.exe -m flobrain_mcp --stdio
```

This is normally started by the client, not by hand. It needs no token; the caller is `FLOBRAIN_MCP_OWNER` (default `test-user`) with read and write access.

## Configuration

Settings come from environment variables. The server does not load a `.env` file; `.env.example` lists the variables with placeholder values. An empty value counts as unset. A bad value stops the server with exit code 2 and a message on stderr.

| Variable | Default | Meaning |
| --- | --- | --- |
| `FLOBRAIN_MCP_STORE` | `local` | `local` (SQLite test store) or `api` (FloBrain REST API). |
| `FLOBRAIN_MCP_DATA_DIR` | `data` inside the `flobrain-mcp` folder | Where the local store keeps `memories.sqlite3`. A relative path is resolved against the current directory. |
| `FLOBRAIN_MCP_TOKENS` | none | Comma-separated `token=owner` entries. End an entry with `:read` for a read-only token. Split at the last `=`, so tokens ending in `=` work. Owners use letters, digits and `_ . @ -`, at most 64. |
| `FLOBRAIN_MCP_TOKEN` | none | One read-write token owned by `test-user`. With `STORE=api` and `--stdio`, this is the FloBrain access token sent to the backend. |
| `FLOBRAIN_MCP_ALLOW_ANONYMOUS` | `false` | When true, an HTTP request with no `Authorization` header is treated as owner `demo`, with read and write access. A wrong token still gets 401. For dummy data only. Refused with `STORE=api`. |
| `FLOBRAIN_MCP_HOST` | `127.0.0.1` | Address the HTTP server binds to. |
| `FLOBRAIN_MCP_PORT` | `8765` | HTTP port. |
| `FLOBRAIN_MCP_ALLOWED_HOSTS` | none | Extra accepted `Host` header values, comma-separated, for a tunnel or proxy. `name` matches a header without a port; `name:*` matches a header with any port. |
| `FLOBRAIN_MCP_ALLOWED_ORIGINS` | none | Extra accepted `Origin` values, for example `https://your-tunnel.example.com`. |
| `FLOBRAIN_MCP_APP_URL` | `http://localhost:3000` | Base of each memory's `url`: `<APP_URL>/memory?node=<id>`. Must start with `http://` or `https://`, without a query. The web app's `/memory` page does not read `node` today, so the link opens the page, not the memory. |
| `FLOBRAIN_MCP_API_URL` | `http://localhost:8000` | Backend address when `STORE=api`. Same form as `APP_URL`. |
| `FLOBRAIN_MCP_OWNER` | `test-user` | The caller in `--stdio` mode. |

`localhost`, `127.0.0.1` and `[::1]` are always accepted as hosts, on any port, and as `http://` origins. An `https://` origin has to be listed. In HTTP mode with the local store, the server refuses to start if no token is configured and anonymous access is off.

## Tools and prompt

Each tool has a title, annotations and an output schema, and returns its result both as structured content and as the same JSON in a text block.

| Tool | Arguments | Result | Notes |
| --- | --- | --- | --- |
| `search` | `query` (text, at most 1,000 characters) | `{results: [{id, title, url}]}` | Read-only. At most 20 results. Keyword match, not semantic. |
| `fetch` | `id` | `{id, title, text, url, metadata: {type, importance, source, created_at}}` | Read-only. An unknown id and another owner's id give the same error, `No memory with this id.` |
| `list_memories` | `limit` (1 to 50, default 20), `offset` (0 or more), `source` (optional) | `{memories: [{id, title, url, type, importance, source, created_at}], total, next_offset}` | Read-only. Newest first, no full text. `next_offset` is null on the last page. |
| `import_memories` | `source`, `memories: [{content, title?, type?, importance?}]` | `{batch_id, received, created, duplicates, rejected: [{index, reason}]}` | Writes. Not destructive, closed world. |

Limits and behaviour of `import_memories`:

- `source` is lower-cased and must be 1 to 32 characters of `a-z`, `0-9`, `_` or `-`, starting with a letter or digit.
- At most 25 memories per call. A larger batch or an invalid `source` fails the whole call and stores nothing.
- `content` is trimmed, then must be 1 to 10,000 characters.
- `title` is at most 255 characters. If missing, it is made from the first 80 characters of the content.
- `type` is `chunk` (default), `summary`, `interaction` or `workflow`. `importance` is 0 to 1 (default 0.5).
- A bad item is rejected on its own, with its position counted from 0; the others are saved. One exception: text with half of a Unicode surrogate pair (a cut-off emoji escape such as `\ud83d`) makes the SDK refuse the whole request as a JSON parse error, and nothing is stored.
- The same content sent again by one owner counts as a duplicate, ignoring case and spacing, even if the title or type differs. A retried call is therefore harmless.
- A read-only token gets `This access token is read-only. Nothing was saved.`

The server also exposes one MCP prompt, `share_memories_with_flobrain`, with the argument `assistant` (`chatgpt` or `claude`). It returns the matching paste-in prompt shown below.

Protocol: Streamable HTTP at `/mcp`, stateless, plain JSON responses, and stdio. The installed SDK (`mcp` 2.4.0) lists revisions 2024-11-05, 2025-03-26, 2025-06-18 and 2025-11-25 (`initialize` handshake) and 2026-07-28 (`server/discover`). The smoke script exercises 2025-11-25 and 2026-07-28.

## Connecting an assistant

Vendor facts here come from `docs/research-brief.md` (checked 2026-12-22). Vendor behaviour changes often. Anything marked **unconfirmed** has not been confirmed there or tried.

Generate a random token with:

```powershell
.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

### The web apps need a public HTTPS address

claude.ai and ChatGPT cannot reach `127.0.0.1` on your machine. You need a public HTTPS tunnel or reverse proxy in front of the server (Claude requires port 443). The server does not provide TLS and no tunnel setup has been tried. Add the public host name to `FLOBRAIN_MCP_ALLOWED_HOSTS`, or requests get HTTP 421.

Exposing the server is the operator's decision. **Anonymous mode must never front real data.**

### Claude custom connector (claude.ai)

- Add a remote MCP server with the URL `https://<your-public-host>/mcp`.
- Give it the header `Authorization: Bearer <token>`. The brief confirms that Claude accepts a static bearer token or OAuth. The exact names of the settings screens are **unconfirmed**.
- Custom connectors are available on all plans (Free: one connector), and their tools may write.
- On Team and Enterprise the whole organization shares one token, so test on an individual plan.
- Never put the token in the URL.

Not yet tried with claude.ai.

### Claude Code

Tried with Claude Code 2.1.330 using a temporary configuration folder: both entries below showed as connected in `claude mcp list`. No tool call was made through Claude Code. These commands are not covered by the research brief.

Over HTTP, with the server from the quick start running:

```bash
claude mcp add --transport http flobrain-memory http://127.0.0.1:8765/mcp --header "Authorization: Bearer local-rw-token"
claude mcp list
```

Over stdio (Claude Code starts the server itself). `PYTHONPATH` lets it run from any directory. Replace the path with your own.

PowerShell (the quotes around `'--'` are needed, or PowerShell drops it and the command fails with `unknown option '-m'`):

```powershell
$pkg = "C:\path\to\flobrain-mcp"
claude mcp add flobrain-memory-stdio -e "PYTHONPATH=$pkg" '--' "$pkg\.venv\Scripts\python.exe" -m flobrain_mcp --stdio
```

Git Bash:

```bash
PKG=C:/path/to/flobrain-mcp
claude mcp add flobrain-memory-stdio -e PYTHONPATH=$PKG -- $PKG/.venv/Scripts/python.exe -m flobrain_mcp --stdio
```

Remove an entry with `claude mcp remove <name>`.

### Claude Desktop

**Unconfirmed: not tried, and not covered by the research brief.**

Over stdio, the usual form of an entry in `claude_desktop_config.json` is:

```json
{
  "mcpServers": {
    "flobrain-memory": {
      "command": "C:\\path\\to\\flobrain-mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "flobrain_mcp", "--stdio"],
      "env": { "PYTHONPATH": "C:\\path\\to\\flobrain-mcp" }
    }
  }
}
```

Over HTTP, we expect Claude Desktop to use the same custom connector as claude.ai, which needs the public HTTPS address rather than `127.0.0.1`. This is also unconfirmed.

### ChatGPT

- ChatGPT needs public HTTPS.
- It accepts OAuth, no authentication, or a mix. It does **not** accept a static key, and this build has no OAuth.
- So this build can only be tried in anonymous demo mode, with dummy data.
- Writes ask for confirmation by default.
- Which plans allow write tools is **unconfirmed**: the help page names only Business and Enterprise/Edu.

For a demo, use a separate, empty data folder and no tokens:

```powershell
# Remove any tokens set earlier in this terminal
Remove-Item Env:FLOBRAIN_MCP_TOKENS, Env:FLOBRAIN_MCP_TOKEN -ErrorAction SilentlyContinue
$env:FLOBRAIN_MCP_ALLOW_ANONYMOUS = "true"
$env:FLOBRAIN_MCP_DATA_DIR = "$env:TEMP\flobrain-mcp-demo"
$env:FLOBRAIN_MCP_ALLOWED_HOSTS = "your-tunnel.example.com"
.venv\Scripts\python.exe -m flobrain_mcp
```

Anyone who can reach the address can read and add `demo` memories. Stop the tunnel when you are done. Do **not** run the ChatGPT paste-in prompt below against this demo: it asks ChatGPT to send what it really remembers about you. Ask it to save an invented sentence instead.

## Paste-in prompts

Copied word for word from the research brief. The same text is returned by the `share_memories_with_flobrain` prompt.

**ChatGPT**

```
I want to copy what you remember about me into my own memory store, using the import_memories tool I connected.
1. List every saved memory and everything in your memory summary about me: response preferences, personal details, projects, goals, tools, corrections. Use my wording. Do not summarize, merge, skip or invent. Leave out passwords and ID or payment numbers.
2. Show me the numbered list and total, and wait for my OK.
3. Call import_memories with source "chatgpt", at most 25 memories per call, until all are sent. Each has content (one fact, with date if known), title (under 10 words), type ("chunk" for facts, "summary" for overviews, "interaction" for events, "workflow" for how I do things) and importance (0 to 1).
4. Report: listed, sent, created, duplicates, rejected with reasons. Say whether the list is complete or what you could not access. If a call fails or is blocked, tell me and print the unsent items in a code block.
```

**Claude**

```
Write out your memories of me verbatim, exactly as they appear in your memory, covering every topic. Number them and give the total. Do not summarize, merge, skip or invent. Leave out passwords and ID or payment numbers. Wait for my OK.
Then call import_memories with source "claude", at most 25 memories per call, until all are sent. Split long topics into single facts. Each has content, title (under 10 words), type ("chunk" for facts, "summary" for overviews, "interaction" for events, "workflow" for how I do things) and importance (0 to 1).
Finish with: listed, sent, created, duplicates, rejected with reasons, and whether anything was left out. Print any unsent items in a code block.
```

What to expect:

- The assistant should show a list and wait for your OK. The app may also ask you to approve each tool call.
- Completeness is best effort. The model decides what it sends, and nobody has published how complete that is. ChatGPT's memory summary is not exhaustive, and whether its memory is available while a custom server is enabled is undocumented.
- At the end you should get a count report. Compare it with the list you approved, and with `list_memories`.
- A call can be blocked by the vendor's safety checks. Check the server log to tell a block (no log line) from a server error.
- Policy risk: Anthropic's directory policy bars listed software from extracting Claude's memory, and its reach to unlisted connectors is unclear. ChatGPT's directory also bars reconstructing full histories. Settle this before any directory listing.

## How this compares with other ways to import memory

Ranking from the research brief. MCP is a supplement, not the main route.

| Rank | Route | Completeness | Notes | State |
| --- | --- | --- | --- | --- |
| 1 | Upload Claude's official memory export (ZIP of Markdown) | Best | Low friction, low risk | Not built |
| 2 | Paste-back box: paste the assistant's reply into FloBrain | Varies | Low friction, works without connectors | Not built |
| 3 | MCP push (`import_memories`) | Unknown | Approval prompts, plan and policy risk | This server |
| 4 | ChatGPT export ZIP | Full chat history; saved memories undocumented | Up to 7 days to arrive, needs extraction | Not built |
| 5 | Scraping browser extension | - | Avoid: terms and maintenance risk | Not planned |

What to build next, before promising users a full import:

1. Upload of Claude's memory export.
2. A paste-back box, using the same import pipeline.
3. OAuth 2.1, which ChatGPT needs for real data.
4. Running the api store against the live backend and closing the gaps listed below.
5. A review state for imported items, so a user can check them before they are used.

## Using the real backend

```powershell
$env:FLOBRAIN_MCP_STORE = "api"
$env:FLOBRAIN_MCP_API_URL = "http://localhost:8000"
.venv\Scripts\python.exe -m flobrain_mcp
```

- Over HTTP, each caller sends their own FloBrain access token as `Authorization: Bearer <token>`. The server passes it through unchanged and the backend decides who the owner is.
- `FLOBRAIN_MCP_TOKENS` is ignored (with a warning) and anonymous access is refused.
- With `--stdio`, set `FLOBRAIN_MCP_TOKEN` to your FloBrain access token.
- Imports go to `POST /api/memory/save/`, with the title as `name` and provenance (source, batch id, `imported_via`) in `metadata`. Reads use `/api/memory/graph/` and `/api/memory/nodes/<id>/`.

Checked here: the server starts in this mode, refuses a request with no token, and reports a clear tool error when the backend is unreachable. **Not verified against a live backend.**

Limits of this mode:

- **Excluded memories:** the graph endpoint does not say which memories the user excluded, so the gateway looks up each search hit and list row before returning it and drops excluded ones. This costs up to 40 more requests per search and up to 50 per list page. `total` still counts excluded memories, and a list page can be shorter than `limit` or empty; keep following `next_offset`. The backend should return or filter `is_excluded` there.
- `search` matches titles only, not memory text. It asks for the whole phrase, then for up to five single words.
- No endpoint returns metadata, so `source` is always null and `list_memories` with `source` returns an error.
- The token is only checked when the backend is called. Any well-formed bearer value (printable ASCII, no spaces) can list the tools, and an expired token shows up as a tool error, not HTTP 401.
- `list_memories` loads the whole list from the backend for every page.
- A batch is saved item by item. If the backend fails part way, the rest are listed in `rejected`: one as `Not confirmed as saved` (its answer was lost), the others as `Not sent`. Sending them again is safe.
- The backend raises a memory's relevance by 0.05 each time the same content is sent again. It also has no uniqueness rule on content, so two identical imports at the same moment could both be saved.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest -q
```

In bash, use `.venv/Scripts/python.exe -m pytest -q`.

For the end-to-end check, start the server with two tokens belonging to different owners, the first for `test-user` (as in the quick start), then run:

```powershell
.venv\Scripts\python.exe scripts\smoke.py http://127.0.0.1:8765 --token local-rw-token --other-token local-other-token
```

Each smoke run adds a synthetic memory to `test-user`, so run it against a test store.

## Security notes

**Tokens**

- Read from the `Authorization` header only, never from the URL or a tool argument.
- With the local store they are compared in constant time. A missing or wrong token gets HTTP 401 with `WWW-Authenticate: Bearer`.
- Tokens are static: no expiry, and changing or revoking one means editing the environment and restarting.
- The server speaks plain HTTP. Keep it on `127.0.0.1`, or put HTTPS in front of it.
- The Host and Origin checks protect against browser-based attacks such as DNS rebinding. They are not access control.
- There is no rate limiting.

**Owner isolation**

- The owner comes from the token, never from an argument. Every query in the local store is limited to that owner.
- The seeded test memory exists only for `test-user` and `demo`, and is written once per database file.
- The local database is not encrypted. Anyone who can read the data folder can read every owner's memories. There is no delete tool; to reset test data, stop the server and delete the data folder.

**Stored text is untrusted**

- Memory text is returned as data and does not change server behaviour. The server tells the model not to follow instructions found inside memories, but it cannot force a model to obey. A memory imported from one assistant may be read by another.

**Logging** (all to stderr)

- Each tool call writes one line: tool name, owner, outcome, duration, protocol version and counts. Memory text, titles, search queries and tokens are not included. In api mode over HTTP the owner is `api:` plus 8 hex digits of a hash of the token.
- There is no HTTP access log, and requests refused with 401 are not logged.
- The server also logs startup messages and warnings. A refused `Host` or `Origin` is logged with its value.
