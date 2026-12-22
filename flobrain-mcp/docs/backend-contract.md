# Backend contract for the memory gateway

The MCP gateway (`flobrain-mcp/`) reaches FloBrain memory only through the endpoints below. They live in the Django app
`memory_gateway` (`flobrain-core/backend/memory_gateway/`). Both sides are built against this file: if one side needs a
change, change this file in the same commit.

A JSON body over `DATA_UPLOAD_MAX_MEMORY_SIZE` (2.5 MB) gets `413 {"detail": "..."}`.

Error bodies follow `flobrain/api_errors.py`: `{"detail": "..."}` (optionally with `"code"`) for non-field errors, and the
serializer's field errors as-is for a 400.

## Credentials

Every endpoint reads `Authorization: Bearer <credential>`. A credential is one of:

| Credential | Who has it | Access |
|---|---|---|
| User access JWT (existing, 1 hour) | The signed-in website user | Read and write, and may manage access tokens |
| Memory access token `fbm_...` (new) | An assistant connection | Memory only, read or read and write, revocable, optional expiry |

A missing, malformed, unknown, revoked or expired credential gets `401` with the standard authentication detail.
A memory access token is `fbm_` followed by `secrets.token_urlsafe(32)`. Only its SHA-256 hash is stored. The plain
token is returned once, when it is created, and is never logged.

A memory access token also stops working when its user changes their password: the backend keeps a hash of the stored
password hash with each token and compares it on every use. Such a token is no longer listed or counted.

## Access token management (user JWT only)

A memory access token cannot call these; it gets `401`. The one exception is `DELETE .../current/`.

### `POST /api/memory/access-tokens/`

Body: `{"label": string 1..100, "can_write": boolean (default true), "expires_in_days": integer 1..365 or null (default null)}`

`201`: `{"id": uuid, "label", "can_write", "token": "fbm_...", "token_prefix": first 12 characters, "created_at", "expires_at": iso or null, "last_used_at": null}`

A user may hold at most 25 tokens that are neither revoked nor expired. One more gets
`409 {"detail": "...", "code": "token_limit"}`.

### `GET /api/memory/access-tokens/`

`200`: `{"results": [{"id", "label", "can_write", "token_prefix", "created_at", "expires_at", "last_used_at"}]}`.
Tokens that are not revoked and not expired, newest first. Never the token or its hash.

### `DELETE /api/memory/access-tokens/<uuid>/`

`204`. Revokes the token at once. Unknown id, or another user's token: `404`.

### `DELETE /api/memory/access-tokens/current/` (memory access token only)

`204`. Revokes the memory access token that is sent as the bearer. A credential that is not an active memory access
token, a user JWT included: `401`. The gateway needs this because it does not keep the user's JWT, so it cannot use
the endpoint above when an assistant disconnects. If this request fails, the gateway deletes the token with the user's
JWT the next time that user signs in through the gateway.

## Sign-in (existing endpoint, used by the gateway's OAuth page)

`POST /api/auth/signin/` with `{"email", "password"}`. `200`: `{"access_token", "refresh_token", "userId"}`. Wrong
credentials: `401`. Malformed email or an empty field: `400`. The gateway uses the access JWT for the token requests
above and then drops both tokens.

## Gateway endpoints (user JWT or memory access token)

"Eligible" means: owned by the caller, `is_excluded` false, and not superseded. Nothing else is ever returned, and an
id that is not eligible answers exactly like an unknown id.

`source` is the short name of where a memory came from (`chatgpt`, `claude`, ...): lower case, `[a-z0-9][a-z0-9_-]{0,31}`.
It is stored in `metadata["source"]` and is `null` for memories that have none.

A memory in a response is:

`{"id": string, "title": string, "type": "chunk"|"summary"|"interaction"|"workflow", "importance": number, "source": string or null, "created_at": iso}`

### `GET /api/memory/gateway/whoami/`

`200`: `{"user_id": string, "can_write": boolean, "token_id": uuid or null, "auth": "access_token" | "session"}`.
The gateway calls this to check a credential before it serves an MCP request.

### `POST /api/memory/gateway/search/`

A POST, so that the search words stay out of URLs and access logs. It changes nothing, a read-only token may use it, and
it does not count towards the write limit.

Body: `{"q": string 1..1000 after trimming, "limit": integer 1..50 (default 20)}`

`200`: `{"results": [memory + {"score": number 0..1}]}`, best first. Searches memory text, not only titles: hybrid
recall (`memory.tier_2.retrieve_memories`) first, then eligible memories whose title or text contains the whole query,
until `limit` is reached. Missing or blank `q`: `400 {"q": [...]}`.

### `GET /api/memory/gateway/memories/?limit=&offset=&source=`

`limit`: 1..100, default 20. `offset`: 0 or more, default 0. `source`: optional filter.

`200`: `{"results": [memory], "total": integer, "next_offset": integer or null}`, newest first. `total` counts eligible
memories that match the filter. No memory text.

### `GET /api/memory/gateway/memories/<id>/`

`200`: memory + `{"content": string, "updated_at": iso}`. `content` is the full text, also for a memory whose text was
moved to the cold archive. Not eligible or unknown: `404`. If the text is only in the archive and the archive can't be
read now: `503 {"detail": "...", "code": "archive_unavailable"}`.

### `POST /api/memory/gateway/import/`

Needs write access. A read-only token gets `403 {"detail": "This access token is read-only.", "code": "read_only_token"}`.

Body: `{"source": source, "via": "mcp"|"paste"|"file"|"api" (default "api"), "memories": [item] (1..100)}`

item: `{"content": string 1..10000, "title": string up to 255 (optional), "type": one of the four types (default "chunk"), "importance": number 0..1 (default 0.5)}`

`200`: `{"batch_id": string, "received": integer, "created": integer, "duplicates": integer, "rejected": [{"index": integer, "reason": string}]}`

- A bad `source`, a `memories` value that is not a list, an empty list or more than 100 items: `400` with field errors,
  and nothing is saved.
- A bad item is reported in `rejected` with a reason that does not repeat its text. The other items are still saved.
- A duplicate is an item whose normalised text (`memory.sorter.content_hash_for`) the caller already has in a memory
  that is not superseded, or that appeared earlier in the same request. Duplicates are counted and left untouched:
  importing the same text again must not change the stored memory in any way.
- Each created memory is saved through `memory.services.save_memory` and carries
  `metadata = {"source", "imported_via", "import_batch", "imported_at"}`.

### `POST /api/memory/gateway/import/text/`

Needs write access unless `dry_run` is true.

Body: `{"source": source, "text": string 1..200000, "dry_run": boolean (default false)}`

The text is split into items (rules below), at most 500 per request.

- `dry_run` true: `200 {"items": [item], "count": integer, "rejected": [{"index", "reason"}], "truncated": boolean}`.
  Nothing is saved. `items` holds only what an import would accept (`title` is `null` if the text gives none), and
  `count` is its length. Duplicates are not marked.
- otherwise: the import report above plus `{"parsed": integer, "truncated": boolean}`. `parsed` is the number of items
  read, at most 500; `truncated` says that there were more.

In both, `index` in `rejected` counts from 0 over all items read.

### `POST /api/memory/gateway/import/file/`

Needs write access unless `dry_run` is true. `multipart/form-data` with `file`, `source` and optional `dry_run`.

Accepted: `.txt`, `.md`, `.json`, `.zip`, up to 10 MB (`MEMORY_IMPORT_MAX_BYTES`). Anything else, or a file that can't be
read (damaged zip, invalid JSON, text that is not UTF-8 or UTF-16 with a byte order mark): `400 {"file": [...]}`. Inside
a zip, a file that can't be read is listed in `skipped` instead. The limit of 500 items covers the whole upload, and so
does a limit of 1,000,000 characters of memory text: what comes after is left out and `truncated` is true. A file is not
read if it takes the upload past 500,000 lines or JSON values (counted roughly).

A zip is read in memory and never extracted to disk: at most 200 entries and 20 MB uncompressed in total; only `.txt`,
`.md` and `.json` entries are read; nested archives are skipped. Chat history (a JSON array of conversations, as in an
account data export) is not imported, because conversations are not memories: it is reported, not saved.

Response: as for text, plus `{"files": [{"name", "items": integer}], "skipped": [{"name", "reason"}]}`. A readable JSON
file that holds no memories is listed in `skipped`.

## How text becomes items

Used for pasted text and for `.txt` / `.md` files. A file exported by an assistant is Markdown or plain text, so the
rules are format-tolerant on purpose, and they must be re-checked against a real export before a "full import" is
promised to users.

1. A fenced code block is unwrapped and its lines are read like any other lines.
2. A line that starts a numbered entry (`1.`, `1)`) or a bullet (`-`, `*`, `•`) starts a new item. Following lines that
   are indented or not blank and not a new entry continue that item. When the text has list entries, text that stands
   before the first entry, or between a heading and the next entry, is not an item and is not imported.
3. If the text has no list entries at all, each paragraph (text separated by blank lines) is one item.
4. A Markdown heading is not an item. It is remembered and stored as `metadata["section"]` on the items below it.
5. Markdown emphasis markers around an item are removed. Items under 3 characters are dropped. An item over 10000
   characters is rejected with a reason, not cut.
6. `.json`: an array of strings, an array of objects with `content` (or `text` or `memory`) and optional `title`,
   `type`, `importance`, or an object with such an array under `memories`.
