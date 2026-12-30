# 01 Repo map (roadmap task S0.1)

Repository: `FlolabsInnovationsGroup/FloBrain`, local checkout on `main` at `49d92b0c` (2026-12-13). Backend under inspection: `flobrain-core/backend/`. Every statement below names the file that proves it.

## 1. Stack, confirmed from files

| Claim | Evidence |
|---|---|
| Django 5.2, DRF, SimpleJWT installed, drf-spectacular, Celery, Redis, Channels, PostgreSQL, pymongo, chromadb, boto3, pypdf, python-docx | `flobrain-core/backend/requirements.txt` lines 1 to 32 |
| Python 3.11 in CI and Docker | `.github/workflows/core-backend-ci.yml` line 54, `flobrain-core/backend/Dockerfile` line 2 |
| SQLite shortcut: `DB_ENGINE=sqlite` switches `DATABASES` to `db.sqlite3` | `flobrain/settings.py` lines 134 to 152 |
| Channels can run in memory: `CHANNEL_LAYER=inmemory` | `flobrain/settings.py` lines 395 to 412 |
| Celery app autodiscovers tasks; broker from `CELERY_BROKER_URL` or `REDIS_URL` | `flobrain/celery.py`, `flobrain/settings.py` lines 419 to 433 |
| Authentication is a custom HS256 JWT on a custom `users.User` (UUID pk), not Django auth and not SimpleJWT views | `users/jwt_utils.py` lines 1 to 52, `users/models.py` lines 23 to 45, `users/views.py` lines 198 to 215 (`get_user_from_request`) |
| DRF `DEFAULT_AUTHENTICATION_CLASSES` are configured but unused by views; `request.user` is anonymous | `flobrain/api_support.py` lines 1 to 8, `users/permissions.py` lines 4 to 13 |
| V2 helpers: `authenticate()`, `unauthorized()`, `forbidden()`, per-user throttles (`v2_write`, `v2_upload`, `v2_admin`), `paginate()` | `flobrain/api_support.py` lines 16 to 124, rates in `flobrain/settings.py` lines 298 to 303 |
| LLM path: one adapter calling the multimodal worker at `MULTIMODAL_SERVICE_URL` (`/process` legacy, `/invoke` when `USE_CREDENTIALED_LLM`) | `brain/llm/multimodal_adapter.py` lines 81 to 140, `brain/llm/__init__.py`, `flobrain/settings.py` lines 323 to 336 |
| Mongo client is created at import time, database `flobrain` | `memory/mongo_client.py` |
| Local services: Postgres 15, Mongo, Redis 7, web, celery worker, celery beat, optional Kimai | `flobrain-core/backend/docker-compose.yml`; a standalone Mongo in `flobrain-core/workflow-db/docker-compose.yml` |

## 2. Every backend app

Installed apps come from `flobrain/settings.py` lines 58 to 95. "UM touches" says whether Universal Memory reads, writes or depends on the app.

| App | What it does (evidence) | UM touches |
|---|---|---|
| `users` | Custom `User`, `Role`, `UserRole`, sessions, refresh tokens, `Group`/`UserGroup`, billing, preferences, `UserProfile` (`users/models.py`). JWT helpers (`users/jwt_utils.py`), `get_user_from_request` (`users/views.py:198`), `HasRole`/`IsAdmin` permission classes (`users/permissions.py`). Account deletion calls `memory.services.purge_owner_memories` (`users/views.py:16, 314`). | Yes: identity for every request; account deletion must also purge UM data (S7.4, later). Read only in S1 to S4. |
| `teams` | `Team` (int pk, `created_by`, `notion_team_id`) and `TeamMember` (role `lead`/`member`/`intern`, unique per team+user) (`teams/models.py`). Membership checks done inline in views (`teams/views.py:76-86, 114-120`). | Yes: the only organization-like membership model. Candidate source of truth for `/orgs/{org_id}/` (ADR-004). Read only. |
| `brain` | Chat with the LLM. `SendMessageView` builds messages, injects recalled memory via `memory.context_assembler.LosslessContextAssembler` (`brain/views.py:162-217`), auto-captures user text as `interaction` memories (`brain/views.py:220-262`), calls `get_llm_adapter().generate()` (`brain/views.py:641`). `brain/llm/base.py` defines `LLMResult`. | Yes in S4.4 (Flo Router integration point is `_build_memory_message`). Reused in S1.4 as the only model-call path. |
| `model_registry` | `AIModel` catalogue: provider name, type, input types, capabilities (`model_registry/models.py`). CRUD at `/api/model-registry/` (`model_registry/urls.py`). No routing or invocation logic. | Read only, maybe, for provider metadata. It does not route calls (ADR-003). |
| `chat` | Flo-Chat rooms, WebSocket consumers, attachments with signature checks, a Celery task that calls the LLM adapter (`chat/tasks.py:36-120`). | No. Pattern reference for Celery tasks with retries. |
| `webchat` | Public widget endpoint `/api/v2/public/chat/<site_key>/messages` with `AllowAny` (`webchat/urls.py`, `webchat/views.py:63`). The only `api/v2` prefix in the repo today. | No. |
| `vault` | FloVault: versioned team files, `FileField` to `MEDIA_ROOT`, random storage names (`vault/models.py:12-15`), extension and magic-byte validation (`vault/views.py:229-261`, allowlist from `tasks/collab_views.py:41`), team-based `Access` object (`vault/views.py:85-124`). No S3. | Pattern reference for S2.1 upload validation and for the per-request `Access` object. |
| `usage` | `UserPlanQuota`, `TokenUsageRecord` (provider, model, request_type incl. `embedding`), `UserUsageSummary` (`usage/models.py`). | Yes, later (S6.4 usage accounting). Not in S1 to S4. |
| `docs` | `Document`, `DocumentAttachment` with `extracted_text`; Celery task extracts PDF/DOCX/TXT with pypdf and python-docx (`docs/models.py`, `docs/tasks.py:82-181`). | Pattern reference for text extraction from uploads. |
| `activity` | `ActivityLog` written by signals, task-centric event types (`activity/models.py`, `activity/signals.py`). Middleware attributes changes to the JWT user (`activity/context.py`, `settings.py:107`). | No. UM keeps its own `MemoryEvent` (S1.1) because event types and payload rules differ. |
| `leadership` | Team lead dashboards built on `TeamMember` (`leadership/views.py:27, 96-160`). No models. | No. |
| `projects` | `Project`, `ProjectGoal`, `ProjectMilestone` (`projects/models.py`). | Maybe later: "project-specific memory space where supported by the approved contract" (S1.1). Not in S1. |
| `tasks` | Kanban tasks, assignments, reviews, uploads (`tasks/models.py`, `tasks/collab_views.py`). | No. Source of the shared upload allowlist. |
| `time_tracking` | Flo-Timer, Kimai sync, Celery sweep (`time_tracking/tasks.py`). | No. |
| `calendar_app` | Events, Zoom meetings, ICS (`calendar_app/`). | No. |
| `notion_sync` | Notion data-source sync with Celery beat (`notion_sync/tasks.py`, `settings.py:471-483`). | No. |
| `masterclasses`, `scorecards`, `contact`, `dashboard` | Training content, PDF scorecards, contact form, dashboard aggregates. | No. |
| `keys` | Encrypted provider credentials (`ProviderCredential`, `CredentialVersion`), ES256 request tokens, replay guard (`keys/models.py`, `keys/token_service.py`). Used by the credentialed LLM path. | Indirectly through the LLM adapter. Do not touch. |
| `memory` | Existing memory app. Inventoried in section 3. | Yes: see ADR-002. |

## 3. The existing `memory` app, file by file

Read in full on 2026-12-14. This is the evidence for ADR-002 (extend vs new app).

| File | What it is | Live? |
|---|---|---|
| `memory/models.py` | `TokenDictionary` (uint16 token ids), `MemoryNode` (char pk, `owner_id` CharField not FK, tiers 1 to 3, `memory_type` chunk/summary/interaction/workflow, `content`, `content_hash`, `is_excluded`, `superseded_by`, `source_chat_id`/`source_message_id`, `index_status`), `MemoryLink` (weighted edges) | Yes |
| `memory/migrations/0001_initial.py`, `0002_memory_lifecycle_fields.py` | Two migrations; 0002 adds content fields and a partial unique constraint, with a data backfill | Yes |
| `memory/urls.py`, `memory/views.py` | `GET /api/memory/graph/`, `GET/PATCH/DELETE /api/memory/nodes/<pk>/`, `POST /api/memory/save/`. Manual Bearer check per view. Legacy error envelope `{"error": ..., "details": ...}`. Audit via `_log_memory_event` into Mongo `workflow_events` with ids only, never values (`views.py:40-54`) | Yes |
| `memory/serializers.py` | `MemorySaveSerializer`; owner, id and embedding are never accepted from the client | Yes |
| `memory/services.py` | `save_memory` (dedup by content hash, tier routing, index, cold archive), `purge_owner_memories` (account deletion), `reconcile_memory` (derived-store repair) | Yes |
| `memory/sorter.py` | `distribute_to_tiers`: server-generated ids, exact dedup per owner, MinHash signature, heuristic or pickled ML tier router | Yes |
| `memory/tier_1.py` | Redis/Django-cache "active buffer" with an rANS codec | Yes |
| `memory/tier_2.py` | chromadb `PersistentClient` at `MEMORY_VECTOR_DB_PATH`, collection `MEMORY_VECTOR_COLLECTION`, server-side embedding function from `MEMORY_EMBEDDING_FUNCTION`, metadata `{o_id, memory_type}`, owner-scoped hybrid recall `retrieve_memories` (0.6 vector + 0.4 lexical, re-joined to SQL) | Yes |
| `memory/tier_3.py` | S3 cold archive: zstd + AES-GCM, opt-in via `MEMORY_COLD_STORAGE_ENABLED`, key `AES_MASTER_KEY` | Yes |
| `memory/context_assembler.py` | `count_tokens` (estimate or tiktoken), `LosslessContextAssembler.assemble_context` producing a `<user_memories>` block within a token budget | Yes, used by `brain/views.py:194` |
| `memory/tasks.py`, `memory/reclassification.py` | Celery tasks `flobrain.memory.task_apply_hebbian_learning`, `task_gc_deep_freeze`, `task_gc_purge_stale_tokens`; none scheduled in `CELERY_BEAT_SCHEDULE` (`settings.py:458-469`) | Defined, not scheduled |
| `memory/compression.py` | uint16 token packing against `TokenDictionary` | Yes (tier 1) |
| `memory/embedding_service.py` | FAISS + `sentence_transformers` index over Mongo `messages` | Dead: neither package is in `requirements.txt`; no module imports it (grep on 2026-12-14) |
| `memory/hybrid_retrieval_service.py`, `memory/knowledge_graph_service.py`, `memory/workflow_service.py` | Mongo-backed workflow/edge helpers using `bson` and the FAISS index | Dead: no importers outside `memory/scripts/` demos |
| `memory/management/commands/memory_reconcile.py`, `warmup.py` | Operator commands | Yes |
| `memory/testing.py` | `FakeEmbeddingFunction`, `FailingEmbeddingFunction`, `FakeS3Client`, `IsolatedVectorStoreMixin` | Yes, reusable |
| `memory/tests.py` | 60 KB single module, Django `TestCase`/`TransactionTestCase`, Mongo patched with `unittest.mock`, migration test via `MigrationExecutor` (`tests.py:394-434`). Line 24 to 29 asserts the app directory contains only `testing.py` and `tests.py` as `test*.py` | Yes |

Settings for this app: `flobrain/settings.py` lines 347 to 375 (`MEMORY_*`); env reference `.env.example` lines 89 to 104.

### What this tells us

- The existing app is an associative chat-recall store keyed by a string `owner_id`. It has no spaces, no evidence, no candidates, no jobs, no versions, no org scope.
- It is live: `brain/views.py` recalls from it on every chat message and `users/views.py` purges it on account deletion. Breaking it breaks chat.
- Its test module is a single file guarded by an assertion that forbids new `test*.py` files in the app directory, and a `memory/tests/` package would collide with `memory/tests.py`. Four seats cannot share that file.
- Four of its modules are dead code that imports packages not in `requirements.txt`.

Decision: Universal Memory lives beside it in a new Django app `universal_memory/`, reusing `tier_2`'s chroma pattern, `testing.py`'s fakes, `context_assembler.count_tokens`, and the `_log_memory_event` payload rule. Alternatives and reasoning are in `07-DECISIONS-NEEDED.md`, ADR-002.

## 4. Reusable-service questions (roadmap S0.1, step 4)

| Capability | Status | Evidence | What UM does |
|---|---|---|---|
| File uploads | Partially implemented | `vault/views.py:229-261` validates extension, size, magic bytes; `vault/models.py:12-15` random storage names; files land in `MEDIA_ROOT` (`settings.py:207-208`). No quarantine, no archive inspection, no S3 for uploads. | S2.1 builds quarantine and archive limits in `universal_memory/services/storage/`, copying the validation pattern. Object storage: NEEDS DEVOPS. |
| Asynchronous tasks | Implemented | Celery app `flobrain/celery.py`; tasks in `chat/tasks.py:36-42` (bind, max_retries), `docs/tasks.py:174`; worker and beat in `docker-compose.yml:87-145` | Reuse. Task names `universal_memory.tasks.*`. |
| Model calls | Partially implemented | `brain/llm/multimodal_adapter.py` returns free text (`LLMResult.generated_response`), prompt is flattened to one `text_input` (`_format_messages_as_prompt`). No JSON mode, no schema enforcement. | S1.4 wraps it behind `ExtractionModelClient`; the backend parses and validates JSON. ADR-003. VERIFY: whether the worker can be instructed to return strict JSON. |
| Event logging | Partially implemented | `activity.ActivityLog` is task-centric with fixed `TYPE_CHOICES` (`activity/models.py:11-39`); memory app logs to Mongo `workflow_events` (`memory/views.py:40-54`) | UM adds `MemoryEvent` in Postgres (S1.1). Mongo stays untouched. |
| Search | Partially implemented | Lexical and vector owner-scoped recall for `MemoryNode` only (`memory/tier_2.py:190-242`); `vault` has `search_text` filtering (`vault/models.py:75`) | S1.6 builds field search on UM models; S4.2 adds a UM chroma collection. |
| Data export | Missing | No export endpoint found in any app (grep "export" limited to `scorecards/pdf.py`) | S1.6 builds `services/export.py`. |
| Auth | Implemented | Custom JWT, `get_user_from_request`, `api_support.authenticate` | Reuse as is. Never add a parallel mechanism (`users/permissions.py:4-13` says the same). |
| Org membership | Partially implemented | `teams.TeamMember` with roles lead/member/intern; checks are inline per view (`teams/views.py:114-120`, `vault/views.py:77-83`) | S1.2 centralizes checks in `services/authz.py`. ADR-004: Team is the org. |
| Permissions | Partially implemented | `HasRole`/`IsAdmin` role checks only (`users/permissions.py`); no object-level grants anywhere | S1.2 adds scope resolution and object-level checks for UM. |
| Embeddings | Implemented | chroma server-side embedding function, configurable (`memory/tier_2.py:20-37`, `settings.py:353-355`) | Reuse the function; separate collection. |
| Vector store | Implemented | chromadb `PersistentClient` on local disk path (`settings.py:348`) | Reuse with a UM collection (ADR-005). Shared-disk path is single-node: NEEDS DEVOPS for multi-worker. |
| Knowledge base ingestion | Partially implemented | `docs/tasks.py` extracts text from PDF/DOCX/TXT asynchronously | Pattern only. UM ingestion is new (S1.3). |

## 5. One request traced end to end: `POST /api/memory/save/`

| Step | File and symbol |
|---|---|
| Project URL include | `flobrain/urls.py:35` `path("", include("memory.urls"))` |
| App URL pattern | `memory/urls.py:7` `path("api/memory/save/", MemorySaveView.as_view())` |
| View, auth | `memory/views.py:312-347` `MemorySaveView.post` calls `get_user_from_request` (`users/views.py:198`); 401 as `{"error": "Auth required"}` |
| Serializer | `memory/serializers.py:12-27` `MemorySaveSerializer` (content, name, memory_type, importance, metadata, supersedes); owner never accepted |
| Service | `memory/services.py:19-63` `save_memory(owner_id, data)` |
| Domain logic | `memory/sorter.py:157-237` `distribute_to_tiers`: dedup on `content_hash`, tier decision, `MemoryNode.objects.create` in `transaction.atomic()` |
| Model, database | `memory/models.py:19-108` `MemoryNode`, table `memory_nodes` (Postgres or SQLite per `DB_ENGINE`) |
| Derived stores | `memory/tier_2.py:45-65` `index_node` upserts into chroma; `memory/tier_3.py:264-272` optional S3 archive; `memory/tier_1.py:298-312` cache buffer |
| Audit | Not on this path. `PATCH`/`DELETE` paths log via `memory/views.py:40` into Mongo |
| Background task | None on this path. The three memory Celery tasks are standalone (`memory/tasks.py`, `memory/reclassification.py`) |
| Response | `memory/views.py:337-344` `{"status": "saved", "index_status", "deduplicated", "binary_index", "tier", "node_id"}` |

A V2-style request for comparison: `GET /api/activity/` in `activity/views.py:130-137` uses `api_support.paginate` and returns `{"results": [...], "pagination": {...}}`. UM follows the V2 style.

## 6. Gap analysis, one row per S1 to S4 task

| Task | Roadmap requirement | Current state | Gap |
|---|---|---|---|
| S1.1 Models | MemorySpace, CanonicalMemory, SourceEvidence, MemoryCandidate, ImportJob, MemoryEvent with UUIDs, indexes, constraints, version history | Only `MemoryNode`/`MemoryLink`/`TokenDictionary` exist (`memory/models.py`) | All six models missing. New app. |
| S1.2 Authorization | `/api/v2/me/memory/` and `/api/v2/orgs/{org_id}/memory/`, shared domain service, scope-aware querysets | Per-view inline checks; no `/api/v2/me` or `/orgs` routes (grep `api/v2` finds only `webchat`) | All missing. Org model must be decided (ADR-004). |
| S1.3 Import API and jobs | Paste/text/manual intake, job states, idempotency, retry, cancel, Celery dispatch | No import jobs anywhere; no idempotency mechanism in repo (grep "idempot") | All missing. Celery is ready. |
| S1.4 Extraction | Chunking, structured candidates, schema validation, evidence check, candidate persistence | One free-text LLM adapter (`brain/llm/multimodal_adapter.py`); no JSON mode | All missing. Adapter wrapping needed (ADR-003). |
| S1.5 Candidate review | List, approve, edit, reject, skip, defer, batch with per-item outcomes, transactional commit | Nothing | All missing. |
| S1.6 Retrieval and export | List, filter by kind/status/tags, text search, pagination, evidence, JSON export | `paginate()` exists (`api_support.py:94`); no export | Listing pattern exists; export missing. |
| S2.1 Secure upload | Size, type, signature, quarantine, archive limits, traversal protection | `vault` validates type/size/magic (`vault/views.py:229`); no quarantine, no zip inspection | Quarantine and archive limits missing. Storage location NEEDS DEVOPS. |
| S2.2 ChatGPT adapter | Versioned parser of `conversations.json`, normalized records | Nothing | Missing. Needs real fixtures. |
| S2.3 Batch processing | Checkpoints, resume, dedup, progress | Nothing | Missing. |
| S2.4 Pipeline connection | Filtering, classification hook, chunking, evidence | Nothing | Missing; depends on S1.4. |
| S3.1 Adapter interface | `BaseMemoryAdapter`, registry, versions | Nothing | Pinned as DRAFT in `04-INTERFACES.md` so S2.2 can start. |
| S3.2 Claude adapter | Fixtures, parser | Nothing | Missing. |
| S3.3 Gemini adapter | Takeout parser | Nothing | Missing. |
| S3.4 Capability registry | Server-side registry and API | `model_registry.AIModel` catalogues models, not import capabilities | Missing; `AIModel` is not a fit. |
| S4.1 Retrieval service | Principal, scope, filters, budget, disclosure logging | `retrieve_memories` is owner-string scoped for `MemoryNode` only | Missing for UM. Pattern reusable. |
| S4.2 Semantic search | Embeddings, index sync, eval set | chroma + embedding function exist (`memory/tier_2.py`) | Reuse infrastructure; UM collection and indexing missing. |
| S4.3 Context gateway | Request id, scope, selected memories, omissions, token estimate, disclosure id | `LosslessContextAssembler` does budgeted blocks for `MemoryNode` | Missing for UM; `count_tokens` reusable. |
| S4.4 Flo Router integration | Hook into model request preparation | `brain/views.py:162-217` `_build_memory_message` is the hook | Integration missing; hook identified. |

## 7. Files most likely to be modified (collision watch)

Shared files that more than one seat would want. Protocol for each is in `05-CONVENTIONS.md`.

| File | Why | Owner of edits |
|---|---|---|
| `flobrain/settings.py` | add `"universal_memory"` to `INSTALLED_APPS`; `UM_*` settings | M1 only, two approvals |
| `flobrain/urls.py` | one include: `path("api/v2/", include("universal_memory.urls"))` | M1 only |
| `universal_memory/urls.py` | route includes per API module | M1 owns; others add one include line via PR |
| `universal_memory/models/*.py` and `migrations/` | all six models | M1 only; others request fields |
| `universal_memory/admin.py` | registrations | M1 |
| `flobrain-core/backend/requirements.txt` | new dependencies (none expected in S1) | ask before adding, two approvals |
| `.env.example` | new `UM_*` variables | the seat that adds the setting, M1 reviews |
| `brain/views.py` | S4.4 hook | M4, with M1 review, S4 only |
| `users/views.py` | account deletion purge of UM data | S7.4, not this cycle |
| `.github/workflows/core-backend-ci.yml` | no change needed; `manage.py test` discovers the new app | M4 if anything |
| `memory/*` | not modified in S1 to S4 | nobody |

Files that will exist but are single-owner are listed per seat in each `FILES-I-OWN.md`.

## 8. Process facts that differ from the docs

| Doc says | Repo shows | Where |
|---|---|---|
| PRs target `development` (`CONTRIBUTING.md:21`, `docs/ENGINEERING_HANDBOOK.md:30`) | The last 15 merged PRs (386 down to 364) all have base `main`; `origin/development` is 579 commits behind `origin/main` and last moved 2026-10-30 | `gh pr list --state merged` on 2026-12-14; `git rev-list --count origin/development..origin/main` |
| Active backend is `flobrain-cloud/` FastAPI (`docs/ENGINEERING_HANDBOOK.md:10`) | Recent backend PRs land in `flobrain-core/backend/` (Django); CI for it is `core-backend-ci.yml` | `git log --merges -20`, `.github/workflows/core-backend-ci.yml` |
| Backend CI runs black, ruff, mypy, pytest (`docs/ENGINEERING_HANDBOOK.md:51-56`) | That is `backend-ci.yml` for `flobrain-cloud/`. The Django backend CI runs `manage.py check`, `makemigrations --check --dry-run`, `manage.py test --noinput` on SQLite with a Redis service | `.github/workflows/core-backend-ci.yml:64-71` |
| Product named CAIPO (`docs/onboarding/GETTING_STARTED.md`, `docs/architecture/CLOUD_VS_BRAIN.md`) | Stale; not used as a source in this pack | file names only; contents not relied upon |
| CODEOWNERS: `/flobrain-core/` to `@flomad-labs/backend-team`, `/docs/` to `@flomad-labs/docs-team` | PRs that touch this pack request docs-team review | `.github/CODEOWNERS:9, 20` |
