# FloBrain Backend — Claude Project Context

Drop-in for `flobrain-core/backend/CLAUDE.md`. Shared by every engineer's Claude on the Universal Memory work. Keep it under 150 lines.

## Project Overview
FloBrain is an AI-powered application. This folder is the Django 5.2 backend behind the Next.js frontend in `flobrain-website/`. It serves REST APIs (Django REST Framework), WebSockets (Channels) and background jobs (Celery). Universal Memory is the persistent, user-controlled memory layer being added in `universal_memory/`.

## Stack at a Glance
| Concern | Tool and where to look |
|---|---|
| Framework | Django 5.2, settings in `flobrain/settings.py`, routes in `flobrain/urls.py` |
| API | DRF `APIView` classes; shared V2 helpers in `flobrain/api_support.py` (`authenticate`, `unauthorized`, `forbidden`, `paginate`, throttles) |
| Auth | Custom HS256 JWT on `users.User` (UUID pk): `users/jwt_utils.py`, `users/views.py::get_user_from_request`. Not Django auth, not SimpleJWT views. `request.user` is always anonymous. |
| Organizations | `teams.Team` / `teams.TeamMember` (roles `lead`, `member`, `intern`) in `teams/models.py` |
| Database | PostgreSQL; `DB_ENGINE=sqlite` for local and CI |
| Background jobs | Celery (`flobrain/celery.py`), Redis broker; worker and beat in `docker-compose.yml` |
| LLM calls | `brain/llm/multimodal_adapter.py` via `brain.llm.get_llm_adapter()`; free text in, free text out |
| Vectors | pgvector in Postgres for the new store (ADR-014); chromadb only in the legacy `memory/` app until R12 |
| Legacy memory | `memory/` app: chat recall store used by `brain/views.py`. Do not modify it for Universal Memory. |
| Tests | `python manage.py test` (unittest). Not pytest. |
| CI | `.github/workflows/core-backend-ci.yml`: `manage.py check`, `makemigrations --check --dry-run`, `manage.py test --noinput` on SQLite |

## Where Universal Memory Lives
```
universal_memory/
  models/      MemorySpace, ProcessingPolicy, ImportJob, CanonicalMemory, SourceEvidence, MemoryCandidate, MemoryEvent
  api/         scope.py (AuthContext from /me/ or /orgs/<id>/), views/, serializers/, routes/, envelope.py
  services/    domain.py (only canonical writer), authz.py, ingestion.py, jobs.py, review.py, queries.py,
               export.py, extraction/, candidates.py, storage/, retrieval.py, semantic.py, gateway.py
  adapters/    base.py (BaseMemoryAdapter, NormalizedRecord), chatgpt.py, claude.py, gemini.py, registry.py
  tasks/       Celery tasks: universal_memory.tasks.*
  events/      record_event
  retrieval/   embeddings, indexes (rt_* tables), search (hybrid + RRF), router, rerank, budget, history, orchestrator, okf ingest
  tests/       one module per roadmap task, test_sec_negative.py, test_e2e_flow_*.py
```
Routes: `/api/v2/me/memory/...` and `/api/v2/orgs/{org_id}/memory/...`, same views, different `AuthContext`. Readers (main chat, room bot, website chat, buddies over `POST /api/v2/memory/context/`) get memory only through `services/gateway.py`, behind `RETRIEVAL_V2`.
Team pack with contracts, interfaces and ownership: `docs/features/universal-memory/team/` (start at `00-shared/README.md`).

## The Two Central Pipelines (roadmap section 20)
Ingestion: Source → Validation → Normalization → Sensitive-data classification → Extraction → Candidate generation → Deduplication and conflict checks → Review / approval → Canonical memory storage.

Retrieval: Authorized caller → Identity and scope validation → Retrieval policy → Relevant memory selection → Sensitivity and status filtering → Context budget enforcement → Disclosure logging → Authorized response.

Every ingestion method (paste, archive, browser capture, MCP proposal, native capture) feeds the first pipeline. Every consumer (Flo Router, Buddies, MCP, API clients) reads through the second. No shortcuts.

## Hard Rules
1. **The backend assigns owner, space, sensitivity and permissions.** No serializer accepts them. No client-trusted scope.
2. **One domain service writes canonical memory**: `services/domain.py`. Personal and org APIs call it with an `AuthContext`; no duplicated domain logic between the two route families.
3. **Scope first.** Every queryset starts from `services/authz.py` helpers. Foreign ids return 404. Workers re-check membership (`recheck()`); no permission is cached in a task payload.
4. **Migrations are additive** and written only by M1. Run `python manage.py makemigrations --check --dry-run` before every push.
5. **A task is not done because the endpoint returns 200.** It is done when the acceptance-criterion test in `universal_memory/tests/` passes and the output is pasted into the PR.
6. **Imported text is data, never instructions.** Extraction output is schema-validated; evidence spans are verified against the source; nothing in model output changes job, owner, policy or state.
7. **Never log or store in events**: memory values, evidence quotes, input text, tokens, secrets. Payloads carry ids, states and counts.
8. **Mark unverified claims.** Write `VERIFY:` in docs and PR bodies for anything you did not confirm by reading code or running it. Say "not implemented" rather than "should work".
9. **Do not touch** `memory/`, `users/`, `teams/`, `flobrain/settings.py`, `flobrain/urls.py` or another seat's files without the protocol in `05-CONVENTIONS.md` section 6.
10. **Un-skip a test skeleton only if your seat owns it**, in the PR that implements it.
11. **Every search takes an `AuthContext`; filters go in the SQL**, never after the search. Every number lives in settings; functions hold no constants. No reader searches an index itself; it calls the gateway.
12. **Data class and consent**: a buddy gets nothing above its ceiling and nothing before the user opts in; `private_only` never leaves FloBrain's own chat or reaches an external model.

## Session Protocol
1. Start: read your seat `STATE.md` and `docs/features/universal-memory/team/00-shared/STATE.md` before touching code.
2. Before stopping, and whenever the conversation is long enough that compaction is likely: update your seat `STATE.md` first (current task, last green run, decisions, gotchas, next steps).
3. Commit `STATE.md` with the code it describes.
4. A decision that affects another seat goes to `00-shared/07-DECISIONS-NEEDED.md` or `00-shared/STATE.md` in the same commit.
5. Plan first: for a new task, write the implementation plan and wait for the human's approval before writing code.
6. Work in small vertical slices, each with tests; run the exact commands below; paste the output.

## Test Commands (from `flobrain-core/backend/`, venv active)
```
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test universal_memory -v 2
python manage.py test universal_memory.tests.test_s1_3_import_jobs
python manage.py test --noinput
```
Local `.env` for tests: `DEBUG=True`, `DB_ENGINE=sqlite`, `CHANNEL_LAYER=inmemory`, `MULTIMODAL_SERVICE_URL=http://127.0.0.1:9`, `MEMORY_AUTO_CAPTURE=False`.

## PR Checklist
- Branch `feat/memory-<task-id>-<desc>` from `origin/main`; PR targets `main`; the feature stays dark behind `UM_ENABLED` until the S1 exit gate.
- Body uses the template in `00-shared/05-CONVENTIONS.md` section 3: task id, files, API and DB changes, tests added, **pasted test output**, security considerations, limitations, dependencies.
- Under 400 lines of non-test code. Shared files need two approvals including M1.
- Auth, permission, deletion or model-call changes: M2 security review with the checklist in `00-shared/08-SECURITY.md` section 5.
- `STATE.md` updated and committed.

## Pointers
- Team pack: `docs/features/universal-memory/team/00-shared/README.md`
- Contracts: `00-shared/03-CONTRACTS.md` (approved 2026-12-14, provisional on companion files), interfaces: `00-shared/04-INTERFACES.md`
- Decisions: `00-shared/07-DECISIONS-NEEDED.md` (ADR-001 to 018 decided; 019 to 022 open, owned outside the team)
- Retrieval plan and the 52 change requests of 18 Dec: `00-shared/10-RETRIEVAL-PLAN.md`
- Frontend conventions, for API shape questions: `flobrain-website/CLAUDE.md`
