# 05 Conventions

Where the roadmap and the repository disagree, the repository wins and the conflict is recorded in `07-DECISIONS-NEEDED.md`.

## 1. Branches

| Rule | Value | Why |
|---|---|---|
| Integration target | `main`, trunk-based; every task branch is cut from `origin/main` (ADR-001, decided 2026-12-14); the feature is dark behind `UM_ENABLED=False` | The repo merges to `main` (15 of 15 recent PRs, `01-REPO-MAP.md` section 8). `CONTRIBUTING.md:21` says `development`, which is 579 commits behind. ADR-001. |
| Task branch | `feat/memory-<task-id>-<short-desc>`, lower case, task id with dashes | Repo history uses `feat/<scope>-<desc>` (`git log --merges`); the roadmap's `feature/memory-...` examples (section 17.1) are adapted to the repo prefix. |
| Examples | `feat/memory-s1-1-core-models`, `feat/memory-s1-2-authz`, `feat/memory-s1-3-import-jobs`, `feat/memory-s1-4-extraction` | |
| Fixes inside the feature | `fix/memory-<task-id>-<desc>` | `CONTRIBUTING.md:12` |
| Base of a task branch | always `origin/main`, never another seat's branch | keeps PR diffs to one task |

## 2. Commits

Semantic prefixes as in `CONTRIBUTING.md:29` and recent history (`feat(chat): ...`, `fix(chat): ...`): `feat(memory): S1.3 import job state machine`, `test(memory): S1.2 cross-org denial`, `docs(memory): update M3 STATE`. One task id per commit message. `STATE.md` changes are committed with the code they describe.

## 3. Pull requests

| Rule | Value |
|---|---|
| Target | `main` |
| Size | under 400 changed lines of code excluding tests, fixtures and generated migrations. Larger: split by vertical slice. |
| Approvals | one approval from another seat; two approvals including M1 for the shared files in section 6 |
| CI | `Core Backend CI` green (section 7) |
| Body | the template below, which merges `.github/pull_request_template.md` with roadmap 17.3 |
| Security review | mandatory for PRs touching authentication, permissions, deletion, external model calls or browser capture (roadmap 15.4): M2 is the reviewer, using the checklist in `08-SECURITY.md` section 5 |
| Un-skipping tests | a PR may remove `self.skipTest(...)` only from skeletons its seat owns (`09-TEST-PLAN.md` rule) |
| Done claims | a PR body without pasted test output is not reviewed |

PR body template (every seat's `KICKOFF-PROMPT.md` repeats it):

```markdown
## Task
<roadmap task ID and title, e.g. S1.3 Import API and job lifecycle>

## Description
<what this PR implements, in plain words>

## Motivation and Context
<why now; which milestone in 02-TEAM-PLAN.md it serves>

## Files changed
<list, grouped: models/migrations, services, api, tasks, tests, docs>

## API changes
<routes added or changed, request/response deltas, or "none">

## Database changes
<migration names and what they add, or "none". Additive only.>

## Tests added
<test modules and functions; skeletons un-skipped>

## Test execution results
<paste the exact command and the summary lines, e.g.
  python manage.py test universal_memory
  Ran 41 tests in 3.2s  OK (skipped=28)>

## Security considerations
<auth/scope checks touched, data that could leak, or "none". Tick the 08-SECURITY checklist if applicable.>

## Known limitations
<what is stubbed, what is not done>

## Dependencies on other tasks
<task IDs and interfaces from 04-INTERFACES.md this relies on>

## Types of changes
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Checklist
- [ ] My code follows the code style of this project.
- [ ] I have updated the documentation accordingly (seat STATE.md, shared STATE.md if an interface landed).
- [ ] I have added tests to cover my changes.
- [ ] All new and existing tests passed.
- [ ] No claim of completeness beyond what the tests prove (roadmap 17.3).
```

## 4. Migrations (roadmap 17.2 applied to this repo)

1. Additive only in S1 to S4: `CreateModel`, `AddField` with a default or null, `AddIndex`, `AddConstraint`. No `RemoveField`, `AlterField` that narrows, or renames without an ADR.
2. One migration per PR where possible; squash before merge if a PR grew several.
3. Only M1 creates or edits files in `universal_memory/migrations/`. Other seats describe the field they need in their PR or in `07-DECISIONS-NEEDED.md`; M1 ships it in a small PR within a day.
4. Any migration touching `users/`, `teams/` or the existing `memory/` app is out of scope for this cycle and needs an ADR.
5. Before pushing: `python manage.py makemigrations --check --dry-run` must print "No changes detected" (CI runs the same, `.github/workflows/core-backend-ci.yml:67-68`).
6. Migration PRs include a "Migration verification report" (S1.1 deliverable): applied forward on SQLite and on the docker Postgres, `migrate universal_memory zero` tested on SQLite, and a `MigrationExecutor` test in the style of `memory/tests.py:394-434` when data is moved.
7. Never run a migration against a shared or production database from a laptop.

## 5. Exact local commands

All from `flobrain-core/backend/` with the virtualenv active. Windows users substitute `python` for `python3` as needed; see `06-ENV-SETUP.md`.

| Purpose | Command |
|---|---|
| System check (CI step 1) | `python manage.py check` |
| Migrations up to date (CI step 2) | `python manage.py makemigrations --check --dry-run` |
| All tests (CI step 3) | `python manage.py test --noinput` |
| One app | `python manage.py test universal_memory` |
| One module | `python manage.py test universal_memory.tests.test_s1_3_import_jobs` |
| One test | `python manage.py test universal_memory.tests.test_s1_3_import_jobs.ImportJobStateMachineTests.test_invalid_transition_rejected` |
| Verbose with skips listed | `python manage.py test universal_memory -v 2` |
| Fast local DB | `DB_ENGINE=sqlite` in `.env` (settings.py:134) |
| Channels without Redis | `CHANNEL_LAYER=inmemory` in `.env` (settings.py:395) |
| Run server | `python manage.py runserver 0.0.0.0:8000` |
| Start Postgres, Redis, Mongo | `docker compose up -d db redis mongodb` |
| Full stack in Docker | `docker compose up --build` (web, celery, celery-beat included) |
| Celery worker on the host | `celery -A flobrain worker --loglevel=info` (needs `REDIS_URL` reachable; `CELERY_BROKER_URL` defaults to it, settings.py:420) |
| Celery beat | `celery -A flobrain beat --loglevel=info` |
| Lint | none configured for this backend (only `flobrain-cloud/` has black/ruff/mypy). Do not add a linter in this cycle without an ADR. `mypy.ini` exists; `mypy universal_memory` is optional and advisory. |
| Type check | `mypy universal_memory` (advisory) |
| Memory app reconcile (existing) | `python manage.py memory_reconcile --dry-run` |

Test runner: Django's `manage.py test` (unittest). Not pytest. Evidence: `.github/workflows/core-backend-ci.yml:71`, no `pytest.ini`/`conftest.py` under `flobrain-core/backend/`. Test modules must match `test*.py` and classes must subclass `django.test.TestCase`, `TransactionTestCase` or `SimpleTestCase`.

## 6. Files that require two approvals (one must be M1)

| File | Reason |
|---|---|
| `flobrain/settings.py` | every app shares it |
| `flobrain/urls.py` | every app shares it |
| anything under `users/` (models, views, jwt_utils, permissions) | authentication |
| anything under `teams/` | organization source of truth |
| anything under `memory/` (existing app) | live chat recall and account deletion depend on it |
| `universal_memory/models/*` and `universal_memory/migrations/*` | shared schema |
| `universal_memory/services/domain.py` | the single canonical writer |
| `universal_memory/adapters/base.py` | adapter contract |
| `universal_memory/urls.py` | route registration |
| `requirements.txt`, `Dockerfile`, `docker-compose.yml` | dependencies and infrastructure (also `NEEDS DEVOPS` awareness) |
| `.github/workflows/*` | CI gates |

Protocol for shared files: the requesting seat opens a PR limited to that change (or asks M1 in `07-DECISIONS-NEEDED.md`), M1 reviews the same day, the PR is merged before the dependent PR is opened.

## 7. CI gates a PR must pass

`Core Backend CI` (`.github/workflows/core-backend-ci.yml`), triggered on PRs to `main` and `development` touching `flobrain-core/backend/**`:

1. `python manage.py check`
2. `python manage.py makemigrations --check --dry-run`
3. `python manage.py test --noinput`

Environment in CI: Python 3.11, `DB_ENGINE=sqlite`, `DEBUG=False`, a Redis service, `MONGO_HOST` and `MULTIMODAL_SERVICE_URL` pointed at unroutable addresses (`core-backend-ci.yml:37-47`). Consequences: tests must not need Mongo, S3 or the LLM worker; they must pass on SQLite; anything Postgres-only (for example `JSONField` lookups that SQLite lacks) needs a guard or a Postgres-only test that skips on SQLite.

PRs target `main`, which is already in the workflow's `pull_request.branches` list, so `Core Backend CI` runs on every PR with no workflow change.

`Backend CI` (`.github/workflows/backend-ci.yml`) runs black, ruff, mypy and pytest for `flobrain-cloud/` only. It does not apply to this work.

## 7b. Added 2026-12-23

- Two flags, both default off until R12: `UM_ENABLED` (routes) and `RETRIEVAL_V2` (readers use the gateway and the pgvector store).
- CI gains a Postgres service using `pgvector/pgvector:pg15` (M4 with M1 approval, `NEEDS DEVOPS` for the image in staging and production). Search and access tests run on Postgres; on SQLite they skip with a visible reason, never pass silently.
- `docker-compose.yml` `db` image changes from `postgres:15` to `pgvector/pgvector:pg15` in R3 (two approvals).
- Every number is a setting (`RETRIEVAL_*`); a PR that adds a constant inside a function is sent back.
- Every search function takes an `AuthContext`; a PR with a search that does not is sent back.

## 8. Code style in this backend (observed, not enforced by tooling)

- Double quotes, 4 spaces, type hints on service functions, docstrings that say what a function guarantees (`memory/services.py:19-30`).
- Views are `APIView` classes or `@api_view` functions; auth via `api_support.authenticate`; no DRF permission classes except `users.permissions.HasRole`.
- Services are plain modules with functions or small classes; no Django signals for business logic (signals are used only by `activity`).
- Settings read from `os.environ` in `settings.py` with documented defaults, mirrored in `.env.example`.
- Logging through `logging.getLogger(__name__)`; never log request bodies or memory values.
