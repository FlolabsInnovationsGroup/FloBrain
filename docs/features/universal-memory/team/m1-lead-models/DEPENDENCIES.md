# M1 dependencies

## I need

| I need | From seat | By milestone | Until then I use (stub) |
|---|---|---|---|
| `AuthContext` dataclass shape to type `MemoryDomainService` methods | M2 | M1 (scaffold) | the dataclass definition in `04-INTERFACES.md` section 3, copied verbatim into `services/authz.py` by M2's first PR; until then import a local `Protocol` with `user_id`, `space_id`, `scopes` |
| `tests/factories.py` (`user()`, `team()`, `space()`, `candidate()`) | M4 | M2 (models merged) | inline `objects.create` in `test_s1_1_models.py`; M4 adopts them into the factory |
| `tests/fakes.py::make_ctx` | M2 or M4 | M2 | build `AuthContext(...)` by hand in your tests |
| Quarantine storage location in production (local disk vs S3) for S2.1 | NEEDS DEVOPS (V5) | before S2.1 PR 2 | `services/storage/quarantine.py` writes under `tempfile.mkdtemp(prefix="um-quarantine-")` with a `QuarantineBackend` protocol; `LocalQuarantine` only |
| chroma deployment topology for S4.1 ranking inputs | NEEDS DEVOPS (V6) | start of S4 | retrieval ranks on SQL text match only; semantic inputs come from M2's `SemanticIndex` when available |
| One real adapter to formalize S3.1 against | M2 (S2.2) | M6 | `BaseMemoryAdapter` DRAFT pinned in scaffold PR; `tests/fakes.py::InMemoryAdapter` |

## I provide

| I provide | To seat | By milestone | Interface reference |
|---|---|---|---|
| Scaffold: app registered, `api/v2/` include, `UM_*` settings, `CLAUDE.md`, CI branch trigger | M2, M3, M4 | M1 (2026-12-16) | `BRIEF.md` first PR |
| `adapters/base.py` dataclasses and `BaseMemoryAdapter` | M2, M3, M4 | M1 | `04-INTERFACES.md` section 6 |
| Models and migration 0001 | M2, M3, M4 | M2 (2026-12-18) | `03-CONTRACTS.md` section 3 |
| `MemoryDomainService` (approve_candidate, create_manual, update_memory, revoke_memory, supersede) | M3 (review, manual), M2 (edit, revoke) | M2 | `04-INTERFACES.md` section 2 |
| `events/emit.py::record_event` | all | M2 | `04-INTERFACES.md` section 2 |
| `api/envelope.py::error(...)` | M2, M3 | M1 | `03-CONTRACTS.md` section 1.1 |
| `policies/defaults.py` default `ProcessingPolicy` values | M3 (job policy snapshot), M4 (`ExtractionPolicy`) | M2 | `03-CONTRACTS.md` section 3.2 |
| Same-day review of migrations and shared files | all | continuous | `05-CONVENTIONS.md` section 6 |
| `services/storage/` quarantine and safe archive extraction producing `ArchiveManifest` | M2 (adapters), M3 (batches) | M6 | `04-INTERFACES.md` section 6 |
| `adapters/registry.py` and `GET /api/v2/memory/providers/` | frontend, M2, M4 | M7 | `03-CONTRACTS.md` section 2.7 |
| `services/retrieval.py::RetrievalService` | M2 (S4.2 inputs), M3 (S4.3 gateway) | M8 | `04-INTERFACES.md` section 8 |

## Stubbing rule for my consumers

Until my models merge, every consumer codes against the dataclasses and signatures in `04-INTERFACES.md` and tests with in-memory fakes. I do not accept PRs that invent a different shape "temporarily"; a shape change goes through `07-DECISIONS-NEEDED.md` and an update to `03-CONTRACTS.md`/`04-INTERFACES.md` in the same PR.

## Added 2026-12-23 (retrieval tasks)

### I need

| I need | From | By milestone | Until then I use (stub) |
|---|---|---|---|
| DevOps: `pgvector/pgvector:pg15` in dev compose, the `vector` extension on staging and production, a Postgres service in CI | NEEDS DEVOPS | before R3 PR 2 | local docker image swap; tests skip on SQLite with a visible reason |
| ADR-020 (OKF repo and content owner) | platform owner | before R10 | design against a `knowledge/` folder in this repo with synthetic files |
| Platform owner countersignature (R0) | platform owner | M5 | proceed on the lead's decisions |

### I provide

| I provide | To | By milestone | Interface reference |
|---|---|---|---|
| `embed(texts)` and the `rt_*` tables | M2 (R4, R5), M3 (R6), M4 (R8) | M6 | `04-INTERFACES.md` section 8 |
| `um_import_legacy` | M3/M4 (R9 switch) | M6 | ADR-015 |
| `okf_ingest` and `KnowledgeChunk` rows | M3 (R6 router), M2 (R5 search over knowledge) | M8 | `03-CONTRACTS.md` 9.2, 9.5 |
