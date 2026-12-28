# 06 Environment setup: clone to green tests

Target: under one hour on a fresh machine. Two paths: fast (SQLite, no Docker) for unit and API tests, and full (Docker Postgres, Redis, Mongo, Celery) for the S1 exit gate and anything with a worker.

Facts this relies on: `DB_ENGINE=sqlite` switches the database (`flobrain/settings.py:134-140`); `CHANNEL_LAYER=inmemory` removes the Redis requirement for Channels (`settings.py:395-398`); `SECRET_KEY` has an insecure fallback only when `DEBUG=True` (`settings.py:31-44`); CI runs Python 3.11 (`.github/workflows/core-backend-ci.yml:54`).

## 1. Prerequisites

| Tool | Version | Note |
|---|---|---|
| Git | any recent | |
| Python | 3.11.x | matches CI and `Dockerfile`. 3.12 works for local runs but is not what CI uses (`setup_venv.sh:9-12` says the same). |
| Docker Desktop | current | only for the full path |
| GitHub access | member of `FlolabsInnovationsGroup` with push to the repo | |

## 2. Clone and branch

```powershell
git clone https://github.com/FlolabsInnovationsGroup/FloBrain.git
```

```powershell
cd FloBrain
```

```powershell
git fetch origin
```

```powershell
git checkout -b feat/memory-<task-id>-<desc> origin/main
```

Then extract your handoff bundle at the repository root (`FloBrain/`), so `docs/features/universal-memory/` and `flobrain-core/backend/universal_memory/` exist in your working copy. They are untracked until the first PR carrying them merges to `main`; commit them with your first PR. If they are already on `main`, your extracted copies are identical and `git status` stays clean for them.

## 3. Virtual environment

Windows (PowerShell), from the repo root:

```powershell
cd flobrain-core\backend
```

```powershell
py -3.11 -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

```powershell
python -m pip install --upgrade pip
```

```powershell
pip install -r requirements.txt
```

If `Activate.ps1` is blocked: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then retry.

macOS/Linux, from `flobrain-core/backend/`:

```bash
bash setup_venv.sh
source .venv/bin/activate
```

`.venv/` is ignored by `flobrain-core/backend/.gitignore` (`*venv/`).

Installation pulls chromadb, opencv-headless, numpy and boto3; expect 5 to 10 minutes and about 1.5 GB. The chroma default embedding model (`all-MiniLM-L6-v2` ONNX) downloads on first use only when a test or the server embeds something; the memory app's tests use `memory.testing.FakeEmbeddingFunction` to avoid that, and Universal Memory tests do the same.

## 4. `.env` for the fast path

Copy the reference file and edit:

```powershell
Copy-Item .env.example .env
```

```bash
cp .env.example .env
```

Set these values in `.env` (everything else can stay as in the example):

```
DEBUG=True
SECRET_KEY=local-dev-only-change-me
DB_ENGINE=sqlite
CHANNEL_LAYER=inmemory
MEMORY_AUTO_CAPTURE=False
MEMORY_TOKENIZER=estimate
MULTIMODAL_SERVICE_URL=http://127.0.0.1:9
MONGO_HOST=127.0.0.1
REDIS_URL=redis://127.0.0.1:6379/0
UM_ENABLED=True
```

Notes:

- `MULTIMODAL_SERVICE_URL` is pointed at an unroutable port so nothing reaches a real LLM worker by accident. The repository default in `settings.py:325` is a public IP; do not use it from a laptop without the lead's say-so.
- `REDIS_URL` is only used when something touches Celery or the cache; with `CHANNEL_LAYER=inmemory` and no `CACHE_URL`, tests do not need Redis running.
- `UM_ENABLED` is a PROPOSED flag (ADR-010); it has no effect until M1's scaffold PR lands.

## 5. Smoke test (fast path)

Run from `flobrain-core/backend/` with the venv active. All three must succeed before you write code.

```powershell
python manage.py check
```

Expected: `System check identified no issues (0 silenced).`

```powershell
python manage.py makemigrations --check --dry-run
```

Expected: `No changes detected`.

```powershell
python manage.py test universal_memory -v 2
```

Expected on day one: every test reports `skipped 'Sx.y not implemented'` and the summary ends with `OK (skipped=N)`. If the module is not found, your branch predates the test skeletons; rebase on `origin/main`.

Then the whole suite once, to know your machine's baseline (several minutes; the memory app's tests create a temporary chroma store):

```powershell
python manage.py test --noinput
```

Expected: `OK` possibly with skips. If the `memory` app tests fail on your machine but pass in CI, note it in your `STATE.md` under "Gotchas" and move on; do not fix another app's tests in a memory PR.

## 6. Full path (Docker services and Celery)

Needed for: the S1 exit gate run against Postgres, anything that exercises `universal_memory.tasks.*` end to end, S2 uploads.

From `flobrain-core/backend/`:

```powershell
docker compose up -d db redis mongodb
```

The `db` image is `pgvector/pgvector:pg15` since R3; `docker compose up -d` replaces the old `postgres:15` container and keeps its data.

Then in `.env` switch to Postgres and Redis:

```
DB_ENGINE=postgresql
DB_HOST=localhost
DB_PORT=5432
DB_NAME=flobrain_db
DB_USER=flo_user
DB_PASS=flo_password
CHANNEL_LAYER=redis
REDIS_URL=redis://localhost:6379/0
CACHE_URL=redis://localhost:6379/2
MONGO_HOST=localhost
```

(`flo_password` is the compose default in `docker-compose.yml:12`; local only.)

```powershell
python manage.py migrate
```

```powershell
python manage.py runserver 0.0.0.0:8000
```

In a second terminal, same venv:

```powershell
celery -A flobrain worker --loglevel=info --pool=solo
```

`--pool=solo` is for Windows; omit it on macOS/Linux. Alternative: run everything in containers with `docker compose up --build` (web, celery, celery-beat are defined in `docker-compose.yml:21-145`); then run management commands with `docker compose exec web python manage.py <cmd>`.

Swagger for manual checks: `http://localhost:8000/api/swagger/` (`flobrain/urls.py:52-66`). Get a token with `POST /api/auth/signin/` (`users/urls.py`), then call `GET /api/v2/me/memory/imports/` with `Authorization: Bearer <token>`.

## 7. Claude Code

1. Open Claude Code at the repository root (`FloBrain/`), not inside `flobrain-core/backend/`, so it can see `docs/features/universal-memory/team/`.
2. `flobrain-core/backend/CLAUDE.md` is loaded automatically once M1's scaffold PR lands. Until then, paste your seat's `KICKOFF-PROMPT.md`; it tells Claude to read `00-shared/CLAUDE.md` directly.
3. Keep the terminal in `flobrain-core/backend/` with the venv active so the test commands in `05-CONVENTIONS.md` work as written.

## 8. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `ImproperlyConfigured: SECRET_KEY environment variable is required when DEBUG=False` | `.env` not loaded or `DEBUG` not `True`; `settings.py:33-44` |
| `psycopg2.OperationalError` on tests | `DB_ENGINE` is not `sqlite` and Postgres is not running |
| Channels tries to reach `redis:6379` | `CHANNEL_LAYER` not `inmemory`, or `REDIS_URL` points at the Docker hostname; use `localhost` outside Docker |
| chroma downloads a model during tests | a test uses the default embedding function; use `memory.testing.IsolatedVectorStoreMixin` or set `MEMORY_EMBEDDING_FUNCTION=memory.testing.FakeEmbeddingFunction` for the run |
| `pymongo` connection warnings | harmless unless a test actually writes to Mongo; Universal Memory never does |
| `makemigrations --check` reports changes you did not make | another seat's model change is on the integration branch without its migration, or your branch is behind; rebase first, then tell M1 |
| Tests pass locally, CI fails on `test_*` discovery | module name does not match `test*.py` or package lacks `__init__.py` |
