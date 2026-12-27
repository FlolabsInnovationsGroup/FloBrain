# FloBrain memory gateway (flobrain_mcp)

## 1. What it is and its state today

A standalone MCP server that lets assistants such as Claude and ChatGPT read a user's FloBrain memories and save memories the user chose to share. It runs on a small SQLite test store, or on the FloBrain backend (the Django app `memory_gateway`). With the backend it can also offer OAuth sign-in, which ChatGPT needs.

**Verified on one Windows machine:**

- The automated tests (against a fake backend).
- The real gateway with the real Django backend on a temporary database with a fake embedding model: bearer tokens, stdio, the OAuth flow (driven by script) including revoke, and the backend endpoints.
- Claude Code showed the server as connected with a bearer token and over stdio. No tool call was made through it.

**Not verified:**

- **It has not been connected to the live ChatGPT app or claude.ai.** Nothing has run over public HTTPS or through a tunnel.
- The Docker image has not been built or run.
- PostgreSQL, the real embedding model, the cold archive, Linux and macOS.
- Import from a real assistant's memory export.

Section 11 lists what to decide before real users connect.

| Tool | Arguments | Result |
| --- | --- | --- |
| `search` | `query` (at most 1,000 characters) | `{results: [{id, title, url}]}`, at most 20 |
| `fetch` | `id` | `{id, title, text, url, metadata: {type, importance, source, created_at}}` |
| `list_memories` | `limit` (1 to 50, default 20), `offset`, `source` | `{memories, total, next_offset}`, newest first, no full text |
| `import_memories` | `source`, `memories: [{content, title?, type?, importance?}]` | `{batch_id, received, created, duplicates, rejected: [{index, reason}]}` |

- The first three are read-only. An unknown id and another user's id give the same error.
- `import_memories` takes at most 25 memories per call, each with 1 to 10,000 characters of content. `source` is lower-cased and limited to 32 of `a-z 0-9 _ -`. `type` is `chunk` (default), `summary`, `interaction` or `workflow`; `importance` is 0 to 1 (default 0.5). A bad item is rejected alone. Sending the same text again is a duplicate, so retries are safe.
- One MCP prompt, `share_memories_with_flobrain` (argument `assistant`: `chatgpt` or `claude`), returns the paste-in text in section 6.
- Transports: Streamable HTTP at `/mcp` (stateless, plain JSON answers) and stdio.

## 2. Three ways to run it

| Way | Data | Who can connect | Use it for |
| --- | --- | --- | --- |
| A. Local test store | SQLite file with one synthetic memory; tokens you type into a variable | Clients that can send a token; stdio clients | Development |
| B. Real backend, bearer tokens | FloBrain | Clients that can send an `Authorization` header (Claude), and stdio clients | Your own account, testing |
| C. Real backend, OAuth | FloBrain | ChatGPT, Claude, and anything in B | Real users |

## 3. Quick start

You need Python 3.12 or newer. Run gateway commands from the `flobrain-mcp` folder; it runs from source.

First time only:

```powershell
# Windows PowerShell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

```bash
# Git Bash on Windows. On Linux or macOS (not verified): python3.12, and .venv/bin/python
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
```

### A. Local test store

The tokens here are for synthetic data on your own machine only.

```powershell
# PowerShell, terminal 1
$env:FLOBRAIN_MCP_TOKENS = "local-rw-token=test-user,local-other-token=second-user"
.venv\Scripts\python.exe -m flobrain_mcp
```

```powershell
# PowerShell, terminal 2
.venv\Scripts\python.exe scripts\smoke.py http://127.0.0.1:8765 --token local-rw-token --other-token local-other-token
```

```bash
# bash, terminal 1
FLOBRAIN_MCP_TOKENS="local-rw-token=test-user,local-other-token=second-user" .venv/Scripts/python.exe -m flobrain_mcp
```

```bash
# bash, terminal 2
.venv/Scripts/python.exe scripts/smoke.py http://127.0.0.1:8765 --token local-rw-token --other-token local-other-token
```

The server listens on `http://127.0.0.1:8765/mcp`; Ctrl+C stops it. The smoke script ends with `All checks passed`.

### Start the backend (needed for B and C)

The backend has its own virtualenv. From `flobrain-core/backend`:

> `migrate` **changes your local database** (`db.sqlite3`): it adds the two `memory_gateway` tables and applies any other pending migrations. Copy the file first if it matters.

```powershell
# PowerShell
$env:DB_ENGINE = "sqlite"
$env:DEBUG = "True"                      # local development only
$env:MEMORY_VECTOR_DB_PATH = "$HOME\.flobrain\vector_db"   # the default is a container path
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

```bash
# bash
export DB_ENGINE=sqlite DEBUG=True MEMORY_VECTOR_DB_PATH="$HOME/.flobrain/vector_db"
.venv/Scripts/python.exe manage.py migrate
.venv/Scripts/python.exe manage.py runserver 127.0.0.1:8000
```

The backend also reads `flobrain-core/backend/.env`; variables set in the terminal win. These exact commands were not run against your own database: verification used a temporary one. The default embedding model is probably downloaded on first use (not verified).

You need a FloBrain account: use your own, or register a test one with `POST /api/auth/register/` (`name`, `email`, `password` of at least 8 characters).

### B. Real backend with bearer tokens

1. Start the backend (above).
2. Make a memory access token. It is printed once.

```powershell
# PowerShell
$B = "http://127.0.0.1:8000"
$email = Read-Host "Email"
$password = Read-Host "Password"
$session = Invoke-RestMethod -Method Post "$B/api/auth/signin/" -ContentType "application/json" -Body (@{ email = $email; password = $password } | ConvertTo-Json)
$new = Invoke-RestMethod -Method Post "$B/api/memory/access-tokens/" -Headers @{ Authorization = "Bearer $($session.access_token)" } -ContentType "application/json" -Body '{"label":"my assistant","can_write":true,"expires_in_days":30}'
$new.token
```

For bash, see `docs/backend-endpoints.md`.

3. Start the gateway.

```powershell
# PowerShell
$env:FLOBRAIN_MCP_STORE = "api"
$env:FLOBRAIN_MCP_API_URL = "http://127.0.0.1:8000"
.venv\Scripts\python.exe -m flobrain_mcp
```

```bash
# bash
FLOBRAIN_MCP_STORE=api FLOBRAIN_MCP_API_URL=http://127.0.0.1:8000 .venv/Scripts/python.exe -m flobrain_mcp
```

4. Connect a client with the header `Authorization: Bearer fbm_...` (section 5).

How it behaves: each caller sends their own credential (an `fbm_` token or a user JWT); the gateway checks it with the backend's `whoami` and reuses a good answer for up to 60 seconds (a bad one for 10). A bad credential gets 401; an unreachable backend gets 503, so a client keeps its good credential. `FLOBRAIN_MCP_TOKENS` is ignored.

### C. Real backend with OAuth

Start the backend, then:

```powershell
# PowerShell
$env:FLOBRAIN_MCP_STORE = "api"
$env:FLOBRAIN_MCP_API_URL = "http://127.0.0.1:8000"
$env:FLOBRAIN_MCP_OAUTH = "true"
$env:FLOBRAIN_MCP_PUBLIC_URL = "http://localhost:8765"
$env:FLOBRAIN_MCP_SECRET_KEY = .venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
.venv\Scripts\python.exe -m flobrain_mcp
```

```bash
# bash
export FLOBRAIN_MCP_STORE=api FLOBRAIN_MCP_API_URL=http://127.0.0.1:8000 FLOBRAIN_MCP_OAUTH=true
export FLOBRAIN_MCP_PUBLIC_URL=http://localhost:8765
export FLOBRAIN_MCP_SECRET_KEY=$(.venv/Scripts/python.exe -c "import secrets; print(secrets.token_hex(32))")
.venv/Scripts/python.exe -m flobrain_mcp
```

Keep the secret key if connections should survive a restart. With `localhost` as the public URL, only clients on this computer can sign in.

## 4. Can I test this without a public IP address?

**Yes.** Three routes, easiest first.

### Quickest look: the live demo

```powershell
.venv\Scripts\python.exe scripts\demo.py
```

This starts the backend on a throwaway database and the gateway with OAuth on, both on `127.0.0.1` only, and serves a page at `http://127.0.0.1:8780` that plays the assistant: it signs in through the gateway's own sign-in page, then calls the four tools. The page shows the demo account and the `claude mcp add` command for trying the same server from Claude Code. It needs both virtual environments, like `e2e_live.py`. Ctrl+C stops it and deletes what it made. The demo uses the test embedding model, so search matches words, not meaning.

### Route 1: a local client (no public address at all)

Claude Code or Claude Desktop on the same computer reaches the gateway directly, over `http://127.0.0.1` or over stdio (the client starts the gateway itself). Use way A or B and the steps in section 5. Start here.

### Route 2: a tunnel (public HTTPS from your computer)

A tunnel program on your computer opens a connection **outward** to the tunnel provider. The provider gives you an `https://` address and sends its traffic back down that connection. So no public IP, open port or router change is needed. This is what lets claude.ai and ChatGPT reach your machine.

**Not tried here** (no tunnel program is installed on the development machine). The gateway side was checked: with `PUBLIC_URL` set, a request with that `Host` header was accepted and another host got 421.

General steps for a quick tunnel:

1. Install a tunnel program, for example `cloudflared` or `ngrok`.
2. Point it at the gateway's port and note the address it prints. With Cloudflare's quick tunnel the command is `cloudflared tunnel --url http://127.0.0.1:8765`.
3. Start the gateway (backend running, as in way C) with:

```powershell
$env:FLOBRAIN_MCP_STORE = "api"
$env:FLOBRAIN_MCP_API_URL = "http://127.0.0.1:8000"
$env:FLOBRAIN_MCP_OAUTH = "true"
$env:FLOBRAIN_MCP_PUBLIC_URL = "https://<name-the-tunnel-printed>"
$env:FLOBRAIN_MCP_SECRET_KEY = "<random, at least 32 characters>"
$env:FLOBRAIN_MCP_TRUST_PROXY = "true"     # the tunnel program is a local proxy
.venv\Scripts\python.exe -m flobrain_mcp
```

   `PUBLIC_URL` makes the gateway accept that host and origin. Set `FLOBRAIN_MCP_ALLOWED_HOSTS` only if your tunnel sends a different `Host` header.

4. Open `https://<name>/healthz`. It should show `{"status":"ok"}`.
5. Connect the assistant to `https://<name>/mcp`.
6. Stop the tunnel when you are done.

Only the gateway is exposed; the backend stays on your computer. A quick tunnel usually gets a new address every time: then change `PUBLIC_URL` and reconnect the assistant.

### Route 3: deploy the container to a host

Run the image on a server or container host that provides HTTPS (section 8), with the backend reachable from it. This is the route for real users.

**Exposing the server is the operator's decision.** With a tunnel, anyone who learns the address can reach your sign-in page, and the sign-in accepts the accounts of the backend behind it. Use test accounts and synthetic data. **Never expose anonymous mode with real data.**

## 5. Connecting Claude and ChatGPT

Vendor facts here come from `docs/research-brief.md` (checked 2026-12-22). Menu names and behaviour change often; "unconfirmed" means neither confirmed there nor tried.

### Claude Code (local)

Bearer token (ways A and B):

```bash
claude mcp add --transport http flobrain-memory http://127.0.0.1:8765/mcp --header "Authorization: Bearer <token>"
claude mcp list
```

Claude Code stores the header in its configuration file.

OAuth (way C):

```bash
claude mcp add --transport http flobrain-memory http://localhost:8765/mcp
```

`claude mcp list` then shows "Needs authentication". Sign in from `/mcp` inside Claude Code (that step is not verified).

Stdio, local test store (Claude Code starts the gateway). Use your own path.

```powershell
# PowerShell needs the quotes around '--'
$pkg = "C:\path\to\flobrain-mcp"
claude mcp add flobrain-memory-stdio -e "PYTHONPATH=$pkg" '--' "$pkg\.venv\Scripts\python.exe" -m flobrain_mcp --stdio
```

```bash
# Git Bash
PKG=C:/path/to/flobrain-mcp
claude mcp add flobrain-memory-stdio -e PYTHONPATH=$PKG -- $PKG/.venv/Scripts/python.exe -m flobrain_mcp --stdio
```

For stdio with the real backend, also pass `-e FLOBRAIN_MCP_STORE=api -e FLOBRAIN_MCP_API_URL=http://127.0.0.1:8000 -e FLOBRAIN_MCP_TOKEN=fbm_...` (put each before `--`). `claude mcp remove <name>` removes an entry.

### Claude Desktop (local, unconfirmed)

Not tried, and not covered by the research brief. The usual stdio entry in `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "flobrain-memory": {
      "command": "C:\\path\\to\\flobrain-mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "flobrain_mcp", "--stdio"],
      "env": {
        "PYTHONPATH": "C:\\path\\to\\flobrain-mcp",
        "FLOBRAIN_MCP_STORE": "api",
        "FLOBRAIN_MCP_API_URL": "http://127.0.0.1:8000",
        "FLOBRAIN_MCP_TOKEN": "fbm_..."
      }
    }
  }
}
```

Leave out the last three `env` entries to use the local test store. The backend must be running for the api store.

### claude.ai (custom connector)

Needs public HTTPS on port 443 (section 4, route 2 or 3).

1. Run way C with the public address.
2. In Claude, add a custom connector (a remote MCP server) with the URL `https://<your-host>/mcp`. The exact menu names are unconfirmed.
3. Connect. Claude should open the FloBrain sign-in page. Sign in and choose whether it may save memories.
4. In a chat, enable the connector and ask it to search your memories.

Confirmed in the brief: Claude accepts OAuth or a static bearer token; custom connectors exist on all plans (Free: one connector) and their tools may write. Instead of OAuth you can give the header `Authorization: Bearer fbm_...` with way B, if your Claude screen offers a header field (unconfirmed for the web app). On Team and Enterprise the whole organization shares one bearer token, so test on an individual plan. Never put a token in the URL.

**Not tried with claude.ai.**

### ChatGPT

ChatGPT accepts OAuth, no authentication, or a mix. **It does not accept a static token**, so real data needs way C with a public HTTPS address.

1. Run way C with the public address.
2. In ChatGPT, turn on developer mode and add an app or connector for `https://<your-host>/mcp` with OAuth. The exact menu names are unconfirmed.
3. ChatGPT should register itself and open the FloBrain sign-in page. Sign in and allow.
4. Writes ask for your confirmation by default.

Unconfirmed: which plans allow write tools (the help page names only Business and Enterprise/Edu), and whether ChatGPT's own memory is available while a custom server is enabled.

**Not tried with ChatGPT.**

To try ChatGPT without a backend, run anonymous demo mode with an empty data folder and **invented data only**:

```powershell
Remove-Item Env:FLOBRAIN_MCP_TOKENS, Env:FLOBRAIN_MCP_TOKEN, Env:FLOBRAIN_MCP_STORE, Env:FLOBRAIN_MCP_OAUTH -ErrorAction SilentlyContinue
$env:FLOBRAIN_MCP_ALLOW_ANONYMOUS = "true"
$env:FLOBRAIN_MCP_DATA_DIR = "$env:TEMP\flobrain-mcp-demo"
$env:FLOBRAIN_MCP_PUBLIC_URL = "https://<name-the-tunnel-printed>"
.venv\Scripts\python.exe -m flobrain_mcp
```

Anyone who reaches the address can read and add these memories. Do not run the paste-in prompt below against it: that sends what ChatGPT really remembers about you.

## 6. Importing memory from other assistants

Ranked. MCP is a supplement, not the main route.

| Rank | Route | Completeness | Endpoint (under `/api/memory/gateway/`) |
| --- | --- | --- | --- |
| 1 | Upload the assistant's own export file (Claude offers a memory export, a ZIP of Markdown) | Best | `import/file/` |
| 2 | Paste the assistant's reply | Varies; works without connectors | `import/text/` |
| 3 | The assistant pushes over MCP (`import_memories`) | Unknown; approval prompts, plan and policy risk | `import/` (the gateway calls it) |

Routes 1 and 2 exist in the backend only; **the website has no screen for them yet**. Full reference: `docs/backend-endpoints.md`.

### Routes 1 and 2 with curl

`$FBM` is a memory access token with write access (or a user JWT), `$BACKEND` the backend address. Preview with `dry_run=true` first, then send again without it.

```bash
# Export file: .txt, .md, .json or .zip, up to 10 MB
curl -sS -X POST "$BACKEND/api/memory/gateway/import/file/" -H "Authorization: Bearer $FBM" \
  -F source=claude -F dry_run=true -F file=@export.zip
curl -sS -X POST "$BACKEND/api/memory/gateway/import/file/" -H "Authorization: Bearer $FBM" \
  -F source=claude -F file=@export.zip
```

```bash
# Pasted reply saved as paste.md
python -c 'import json; print(json.dumps({"source":"chatgpt","dry_run":True,"text":open("paste.md",encoding="utf-8").read()}))' > body.json
curl -sS -X POST "$BACKEND/api/memory/gateway/import/text/" -H "Authorization: Bearer $FBM" \
  -H 'Content-Type: application/json' --data-binary @body.json
# change True to False in the first command and run both again to save
```

For a reply to paste, send the assistant only the first paragraph of the Claude prompt below, and copy the numbered list it writes.

### Route 3: paste-in prompts

Word for word from `flobrain_mcp/prompts.py`.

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

### Honest limits

- **The text parser has never been checked against a real export.** In text with a numbered or bulleted list, prose before the first entry, or between a heading and the next entry, is dropped, and a closing line after the list joins the last item. The preview shows what would be saved, not what was dropped. Compare it with the source.
- Text without any list is split into one item per paragraph.
- **Chat history is not imported.** Conversations are not memories; `conversations.json` is listed as skipped.
- At most 500 items and 1,000,000 characters of memory text per upload; pasted text up to 200,000 characters; a zip up to 200 entries and 20 MB unpacked.
- Over MCP, the model decides what it sends. Nobody has published how complete that is. Compare the final count with the list you approved, and check with `list_memories`.
- A vendor's safety check can block a call. No line in the gateway log means the call never arrived.
- Imported memories are used at once; there is no review step.
- Anthropic's directory policy bars listed software from extracting Claude's memory, and ChatGPT's directory bars reconstructing full histories. Settle this before any directory listing.

## 7. Configuration

Environment variables. The server does not load a `.env` file; `.env.example` lists them. An empty value counts as unset. A bad value stops the server with exit code 2.

"Production" means way C on a public address.

| Variable (`FLOBRAIN_MCP_` +) | Default | Meaning | Production |
| --- | --- | --- | --- |
| `STORE` | `local` | `local` (test store) or `api` (backend) | **Required:** `api` |
| `API_URL` | `http://localhost:8000` | Backend address. `https://` unless same machine or private network (a warning is logged otherwise). Redirects are not followed | **Required** |
| `PUBLIC_URL` | none | Address clients use, no path. `http://` only for `localhost` and `127.0.0.1`. Its host and origin are accepted | **Required** |
| `OAUTH` | `false` | OAuth sign-in. Needs `STORE=api`, `PUBLIC_URL`, `SECRET_KEY` | **Required** for ChatGPT |
| `SECRET_KEY` | none | At least 32 random characters. Protects stored OAuth state | **Required** with OAuth; secret |
| `TRUST_PROXY` | `false` | Read `X-Forwarded-For`/`-Proto` from a proxy on a private or loopback address | **Required** behind a proxy |
| `APP_URL` | `http://localhost:3000` | Web app address, used in each memory's `url` | Set it |
| `DATA_DIR` | `flobrain-mcp/data` (`/data` in the image) | Holds `oauth.sqlite3` (and the test store) | Persistent volume |
| `HOST` | `127.0.0.1` (`0.0.0.0` in the image) | Bind address | As the image sets it |
| `PORT` | `8765` | HTTP port | Optional |
| `API_TIMEOUT` | `15` | Seconds to wait for the backend, at most 600. Imports wait at least 120 | Optional |
| `RATE_LIMIT` | `120` | Tool calls per minute per user | Optional |
| `ACCESS_TTL` | `3600` | OAuth access token life in seconds, 60 to 86400 | Optional |
| `REFRESH_TTL` | `2592000` | Life of an unused refresh token (30 days), 3600 to 31536000, not less than `ACCESS_TTL` | Optional |
| `REGISTER_LIMIT` | `60` | Client registrations per hour per address | Raise it if many users connect at once |
| `TOKEN_LIMIT` | `600` | `/token` and `/revoke` requests per minute per address, each | Optional |
| `ALLOWED_HOSTS` | none | More accepted `Host` values, comma-separated; `name:*` for any port. `localhost` forms are always accepted | Optional |
| `ALLOWED_ORIGINS` | none | More accepted `Origin` values | Optional |
| `TOKENS` | none | `token=owner,...`, `:read` for read-only. Local store only | No |
| `TOKEN` | none | One read-write token for `test-user` (local store). With `api` and `--stdio`: your FloBrain credential | No |
| `ALLOW_ANONYMOUS` | `false` | Requests without a token act as `demo`. Refused with `api` | **Never** |
| `OWNER` | `test-user` | Caller in `--stdio` mode (local store) | No |

## 8. Deployment

**The image has not been built or run** (no Docker engine was running on the development machine).

### Backend first

- Deploy the code with `memory_gateway` and run `python manage.py migrate --noinput`.
- `ALLOWED_HOSTS` must include the host name in the gateway's `API_URL`.
- A proxy or load balancer in front of the backend must allow 10 MB uploads, and a response time of up to about two minutes for imports. Common defaults are shorter.

### Gateway container

```bash
docker build -t flobrain-mcp .
docker run -d --name flobrain-mcp -p 127.0.0.1:8765:8765 -v flobrain-mcp-data:/data \
  -e FLOBRAIN_MCP_STORE=api \
  -e FLOBRAIN_MCP_API_URL=https://your-backend.example.com \
  -e FLOBRAIN_MCP_APP_URL=https://your-app.example.com \
  -e FLOBRAIN_MCP_PUBLIC_URL=https://your-host.example.com \
  -e FLOBRAIN_MCP_OAUTH=true \
  -e FLOBRAIN_MCP_TRUST_PROXY=true \
  -e FLOBRAIN_MCP_SECRET_KEY \
  flobrain-mcp
```

`-e FLOBRAIN_MCP_SECRET_KEY` without a value takes it from the shell; keep it in your host's secret store. Inside a container, `localhost` is the container itself, so `API_URL` must name a reachable backend.

- **One instance.** OAuth state is a SQLite file, and rate limits and cached credential checks are in memory. Processes on one machine can share the file; several machines cannot. Do not scale it out.
- **Data volume** at `/data`, or a restart disconnects everyone. The image runs as user 10001.
- **Proxy:** terminate HTTPS in front; keep the `Host` header; set `X-Forwarded-For` and `X-Forwarded-Proto`; allow 120 seconds or more. A proxy that reaches the gateway from a public address is not trusted. Without `TRUST_PROXY` all users share one sign-in limit.
- **Health:** `GET /healthz` returns `200 {"status":"ok"}` without a token and for any `Host`. It does not check the backend.

### Key rotation

Changing `SECRET_KEY` and restarting **disconnects every OAuth assistant**: clients, connections and their stored backend tokens can no longer be read, so users connect again. The old memory access tokens stay active in FloBrain and count towards the limit of 25 until a later sign-in after the old refresh lifetime deletes them, or until revoked (by the user, or in Django admin). After a leak, revoke them there. Tokens that clients send directly (`fbm_`, JWT) are not affected.

### Backups

- `oauth.sqlite3` in the data folder. Stop the gateway before copying it. Losing it means users reconnect; no memories are lost.
- `SECRET_KEY`, stored apart from that file.
- Memories and access tokens are in the backend database: back it up as usual.

## 9. Security model

**Credentials**

- Read from the `Authorization` header only.
- `fbm_` tokens reach memory only, can be read-only and can expire; the backend stores their SHA-256 hash. Each user may have 25 active ones.
- OAuth: the sign-in page sends email and password to the backend's sign-in, makes an `fbm_` token for this connection (365 days at most), and drops the password and the JWT. Codes last 5 minutes and work once. Refresh tokens are replaced on each use; a reused code or refresh token ends the connection. Access tokens issued before a refresh work until they expire. PKCE S256 is required.
- `/revoke` ends the connection and deletes its `fbm_` token in the backend. If the backend cannot be reached then, the token is deleted at that user's next sign-in. A token revoked in FloBrain gives the assistant 401.
- **Changing the FloBrain password ends every memory access token and connection.** It does not end signed-in website sessions (existing behaviour, up to 7 days), and such a session can create new tokens.

**What is stored**

- Gateway, OAuth: codes and tokens as SHA-256 hashes; client records and `fbm_` tokens encrypted with a key made from `SECRET_KEY`. Anyone with both the file and the key can read users' memories.
- Gateway, bearer mode: nothing on disk; in memory, a hash of each credential for up to 60 seconds. A revoked credential can still list tools for that long; calls that reach the backend are refused at once.
- The local test store is not encrypted.

**What is logged** (stderr)

- One line per tool call: tool, user id, outcome, duration, protocol version, counts. No memory text, titles, queries or tokens.
- OAuth connections starting and ending (client id, user id). No email or password.
- No HTTP access log in the gateway. The backend's access log holds paths and memory ids; search words are sent in the body, not the URL.

**Rate limits** (per process, reset on restart)

| What | Limit |
| --- | --- |
| Tool calls, per user | `RATE_LIMIT`, 120 a minute |
| Sign-in attempts | 10 per 5 minutes per address, 5 per email |
| Tool calls at the same time, per user | 4; more wait their turn |
| `/register` | `REGISTER_LIMIT`, 60 an hour per address |
| `/token`, `/revoke` | `TOKEN_LIMIT`, 600 a minute per address each |
| `/authorize` | 60 a minute per address |
| Request body | 1 MB on `/mcp`, 16 KB on the sign-in form |
| Backend writes, per user | 120 a minute; file uploads 20; 2.5 MB per JSON body |

IPv6 addresses are counted per /64. Requests with a wrong bearer token are **not** limited, and the backend's own sign-in endpoint has no rate limit in the code: add limits at the proxy.

**Other**

- The sign-in page loads nothing external, cannot be framed or cached, and checks a form token and the `Origin`. It shows the client's self-chosen name and says it is not checked.
- Redirect addresses must match the registered ones: `https`, `http` on localhost, or a known or dotted app scheme.
- Host and Origin checks guard against browser attacks such as DNS rebinding. They are not access control.
- **Memory text is untrusted.** It is returned as data, and the server tells the model not to follow instructions inside it, but cannot force that. Text imported from one assistant may be read by another.
- The owner always comes from the credential, never from a tool argument.

## 10. Tests

Unit and integration tests (no backend needed):

```powershell
.venv\Scripts\python.exe -m pytest -q
```

Live end-to-end: starts a real backend and a real gateway on 127.0.0.1 with a temporary database and made-up users, then deletes them. Needs both virtualenvs.

```powershell
.venv\Scripts\python.exe scripts\e2e_live.py          # --show-logs prints the server logs
```

In bash, use `.venv/Scripts/python.exe` with forward slashes. Each line is `PASS` or `FAIL`; the exit code is 1 on any failure. It uses a fake embedding model.

Backend tests, from `flobrain-core/backend` (the environment CI uses is in the CI workflow):

```powershell
.venv\Scripts\python.exe manage.py test memory_gateway --noinput
```

`scripts/smoke.py` checks a running gateway (way A in section 3). Against a real backend it needs tokens of two different test accounts, and the first account needs one memory titled `FloBrain test memory` whose text contains `synthetic test memory`. Each run adds a memory, so use test accounts.

## 11. Known gaps, and decisions before real users connect

**Test first**

1. Connect real ChatGPT and claude.ai accounts over public HTTPS, and complete an import on each.
2. Build and run the container.
3. Run the backend on PostgreSQL with the real embedding model, and time large imports.
4. Run a real Claude memory export through the file import.

**Decide**

- **Vendor rate limits.** claude.ai and ChatGPT probably call from a few shared addresses. If so, all their users share one limit. Watch for 429 on `/register` and `/token`, and raise `REGISTER_LIMIT` and `TOKEN_LIMIT` if needed.
- **Lockout.** Five wrong passwords for an email block sign-in for that email for up to 5 minutes, so someone else can lock a user out briefly.
- **Password change** disconnects all assistants. Should it also end website sessions?
- **Review of imports.** Add a review or "undo this batch" step?
- **Website screens** for connected assistants and for import.
- **Policy:** ask Anthropic before listing `import_memories` anywhere.

**Known limitations**

- Imports are slow and use a lot of processor time: each memory is indexed before the answer, and most of the time goes to the similarity signature in the backend's `memory/sorter.py`. One user who keeps importing long texts can keep a processor core busy. With the fake embedder, 100 short items took about 7 seconds and 25 items of 10,000 characters about 16. The real model and a busy server may be slower. A background job would be the real fix.
- Client-ID metadata documents are not supported; clients must register. Clients that support only those cannot connect.
- A save through the existing `/api/memory/save/` or chat capture at the same instant as an import could still store the same text twice.
- There is no delete tool over MCP.
- A memory's `url` opens the web app's memory page, not that memory: the page does not read `node`.
- Sign-in is email and password only.
