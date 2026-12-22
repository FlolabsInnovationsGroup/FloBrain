# Memory gateway endpoints, for the website team

These are the new endpoints of the Django app `memory_gateway` (`flobrain-core/backend/memory_gateway/`). Existing endpoints are unchanged. `backend-contract.md` is the exact specification; this page is the short version with examples.

The website has no screens for these yet. The natural ones are: a list of connected assistants (access tokens) with a revoke button, and an import page (paste a reply or upload a file, preview, then save).

**Before first use:** run `python manage.py migrate` (creates `memory_access_tokens` and `memory_import_locks`).

The examples below were run on Windows against a local backend on a temporary SQLite database with a fake embedding model.

## Basics

- Send `Authorization: Bearer <credential>`.
- A credential is the user's normal access JWT (the website uses this), or a memory access token `fbm_...` (assistants use this; it reaches memory only and can be read-only).
- Errors are `{"detail": "..."}`, sometimes with `"code"`; a 400 has field errors such as `{"source": ["..."]}`.
- Responses carry `Cache-Control: no-store`.
- Writes are limited per user: `THROTTLE_V2_WRITE` (default 120/min) for token create and revoke, import and text import; `THROTTLE_V2_UPLOAD` (default 20/min) for file import. Expect 429. Reads, search included, are not limited.
- A JSON body over 2.5 MB (`DATA_UPLOAD_MAX_MEMORY_SIZE`) gets 413.

## Endpoints

| Method and path (under `/api/memory/`) | Credential | Result |
| --- | --- | --- |
| `POST access-tokens/` | JWT | 201 with the new token, shown this one time |
| `GET access-tokens/` | JWT | `{results: [...]}` of active tokens |
| `DELETE access-tokens/<id>/` | JWT | 204, revoked at once |
| `DELETE access-tokens/current/` | the `fbm_` token itself | 204, revokes that token |
| `GET gateway/whoami/` | either | `{user_id, can_write, token_id, auth}` |
| `POST gateway/search/` | either | `{results: [memory + score]}`, limit 1 to 50 (default 20) |
| `GET gateway/memories/?limit=&offset=&source=` | either | `{results, total, next_offset}`, limit 1 to 100 (default 20) |
| `GET gateway/memories/<id>/` | either | memory + `content`, `updated_at` |
| `POST gateway/import/` | either, write | import report |
| `POST gateway/import/text/` | either; write unless `dry_run` | preview or report |
| `POST gateway/import/file/` | either; write unless `dry_run` | preview or report |

A memory is `{id, title, type, importance, source, created_at}`. `type` is `chunk`, `summary`, `interaction` or `workflow`. `source` (such as `claude`) may be `null`. Excluded and superseded memories are never returned.

## Examples (bash, Git Bash on Windows)

```bash
BACKEND=http://127.0.0.1:8000
read -r -p "Email: " EMAIL
read -r -s -p "Password: " PASSWORD; echo

# The user's JWT, as the website already has it
JWT=$(curl -sS "$BACKEND/api/auth/signin/" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}" \
  | python -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')
```

This simple quoting breaks if the password contains `"` or `\`.

### Access tokens

```bash
# Create. "expires_in_days" is 1 to 365, or leave it out for no expiry. At most 25 active tokens (409 token_limit).
curl -sS -X POST "$BACKEND/api/memory/access-tokens/" -H "Authorization: Bearer $JWT" \
  -H 'Content-Type: application/json' -d '{"label":"my assistant","can_write":true,"expires_in_days":30}'
# 201 {"id":"...","label":"my assistant","can_write":true,"token_prefix":"fbm_abcdefgh",
#      "created_at":"...","expires_at":"...","last_used_at":null,"token":"fbm_..."}

curl -sS "$BACKEND/api/memory/access-tokens/" -H "Authorization: Bearer $JWT"

curl -sS -X DELETE "$BACKEND/api/memory/access-tokens/<id>/" -H "Authorization: Bearer $JWT"
```

Show `token` to the user once and do not store it. The list never returns it.

### Read

```bash
FBM=fbm_your_token   # or use $JWT

curl -sS "$BACKEND/api/memory/gateway/whoami/" -H "Authorization: Bearer $FBM"

# A POST, so that the search words are not written to access logs
curl -sS -X POST "$BACKEND/api/memory/gateway/search/" -H "Authorization: Bearer $FBM" \
  -H 'Content-Type: application/json' -d '{"q":"green tea","limit":5}'

curl -sS "$BACKEND/api/memory/gateway/memories/?limit=20&offset=0&source=claude" -H "Authorization: Bearer $FBM"

curl -sS "$BACKEND/api/memory/gateway/memories/<id>/" -H "Authorization: Bearer $FBM"
```

`fetch` can answer 503 with code `archive_unavailable` when a memory's text is only in the cold archive and the archive cannot be read.

### Import a list of items

```bash
curl -sS -X POST "$BACKEND/api/memory/gateway/import/" -H "Authorization: Bearer $FBM" \
  -H 'Content-Type: application/json' \
  -d '{"source":"claude","via":"api","memories":[{"content":"Synthetic example: prefers short replies.","title":"Reply style","type":"chunk","importance":0.6},{"content":""}]}'
# 200 {"batch_id":"...","received":2,"created":1,"duplicates":0,
#      "rejected":[{"index":1,"reason":"content: This field may not be blank."}]}
```

1 to 100 items; `content` up to 10,000 characters. `source` must be lower case. Sending the same text again changes nothing and counts as a duplicate, so retrying is safe.

### Import pasted text

Make a sample, then preview it with `dry_run` before saving. `body.json` avoids shell quoting problems.

```bash
printf '%s\n' 'Here are your memories:' '' '## Preferences' '1. Synthetic example: likes green tea.' \
  '2. Synthetic example: writes in British English.' '' 'Total: 2.' > paste.md

python -c 'import json; print(json.dumps({"source":"chatgpt","dry_run":True,"text":open("paste.md",encoding="utf-8").read()}))' > body.json

curl -sS -X POST "$BACKEND/api/memory/gateway/import/text/" -H "Authorization: Bearer $FBM" \
  -H 'Content-Type: application/json' --data-binary @body.json
# 200 {"items":[...],"count":2,"rejected":[],"truncated":false}
```

In that preview the second item is `"Synthetic example: writes in British English.\nTotal: 2."`: a closing line after a list joins the last item. **Show the preview to the user and let them fix the text.** To save, send the same body with `"dry_run": false`; the answer is the import report plus `parsed` and `truncated`.

Limits: 200,000 characters, 500 items.

### Import a file

```bash
curl -sS -X POST "$BACKEND/api/memory/gateway/import/file/" -H "Authorization: Bearer $FBM" \
  -F source=claude -F dry_run=true -F file=@paste.md

curl -sS -X POST "$BACKEND/api/memory/gateway/import/file/" -H "Authorization: Bearer $FBM" \
  -F source=claude -F file=@paste.md
```

- `.txt`, `.md`, `.json` or `.zip`, up to 10 MB (`MEMORY_IMPORT_MAX_BYTES`). In a zip: at most 200 entries and 20 MB unpacked. One upload brings at most 500 items and 1,000,000 characters of memory text; `truncated` says that there was more. A file with an absurd number of lines or JSON values is skipped, or refused if it is the whole upload.
- The answer also has `files` (`[{name, items}]`) and `skipped` (`[{name, reason}]`). Show both. Chat history (`conversations.json`) is skipped on purpose.
- In a browser, send `FormData` and do not set `Content-Type` yourself.
- A proxy in front of the backend must allow request bodies of 10 MB.

### PowerShell (Windows)

```powershell
$BACKEND = "http://127.0.0.1:8000"
$email = Read-Host "Email"
$password = Read-Host "Password"
$session = Invoke-RestMethod -Method Post "$BACKEND/api/auth/signin/" -ContentType "application/json" `
  -Body (@{ email = $email; password = $password } | ConvertTo-Json)
$auth = @{ Authorization = "Bearer $($session.access_token)" }

$new = Invoke-RestMethod -Method Post "$BACKEND/api/memory/access-tokens/" -Headers $auth `
  -ContentType "application/json" -Body (@{ label = "my assistant"; can_write = $true; expires_in_days = 30 } | ConvertTo-Json)
$new.token   # shown once

# Preview a text file (use a full path with ReadAllText)
$body = @{ source = "claude"; dry_run = $true; text = [IO.File]::ReadAllText("$PWD\paste.md") } | ConvertTo-Json
Invoke-RestMethod -Method Post "$BACKEND/api/memory/gateway/import/text/" -Headers $auth `
  -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($body))

# Upload a file: curl.exe, not the curl alias
curl.exe -sS "$BACKEND/api/memory/gateway/import/file/" -H "Authorization: Bearer $($new.token)" -F source=claude -F dry_run=true -F "file=@paste.md"

Invoke-RestMethod -Method Delete "$BACKEND/api/memory/access-tokens/$($new.id)/" -Headers $auth
```

`Read-Host` shows the password as you type it.

## Things the UI should know

- Imported memories are live at once. There is no review state and no "undo this batch" endpoint. Each one records `imported_via` and `import_batch` in its metadata.
- Changing the password ends every access token, so all assistants must be connected again. Say so on the password form. Signed-in website sessions are not ended by it (existing behaviour): an old session can still create new tokens for up to 7 days.
- Imports can take several seconds: each memory is indexed before the answer. Use a long timeout and show progress.
- Django admin lists access tokens and can revoke them (set `revoked_at`).
