# M3 dependencies

## I need

| I need | From seat | By milestone | Until then I use (stub) |
|---|---|---|---|
| Scaffold merged (`api/envelope.py`, `UM_ENABLED`, `adapters/base.py` with `NormalizedRecord`) | M1 | M1 (2026-12-16) | pure-function state machine and serializer tests that import nothing from models |
| `ImportJob`, `MemoryCandidate`, `MemorySpace` models | M1 | M2 (2026-12-18) | in-memory `dict` job store in `services/ingestion.py` behind a `JobRepository` protocol (PR 1 only); real ORM in PR 2 |
| `AuthContext`, `UMContextMixin`, `jobs_qs`, `candidates_qs` | M2 | M1 + 1 day | `tests/fakes.py::make_ctx`, `StaticScopeMixin` (M2 writes them; if not yet there, write `make_ctx` yourself and M2 adopts it) |
| `MemoryDomainService.approve_candidate`, `create_manual` | M1 | M2 | `tests/fakes.py::FakeDomainService` returning `CommitResult` |
| `record_event` | M1 | M2 | no-op fake |
| `extract_import_job` task name and payload | M4 | M2 | patch `universal_memory.tasks.imports.enqueue_extraction` to a recorder; assert payload shape from `04-INTERFACES.md` section 4 |
| `persist_candidates` producing `MemoryCandidate` rows for review | M4 (S1.4) | M4 (2026-12-30) | `tests/factories.py::candidate(job, ...)` rows created directly |
| `ExtractionPolicy` field names for `policy_snapshot` | M4 | M2 | copy the dataclass fields from `04-INTERFACES.md` section 4 |
| `ArchiveManifest` and safe extraction for S2.3 | M1 (S2.1) | M6 | `tests/fakes.py::InMemoryAdapter` over a list of `NormalizedRecord` |
| `ChatGPTAdapter.enumerate_records` with checkpoints | M2 (S2.2) | M6 | same `InMemoryAdapter` |
| `RetrievalService.retrieve` for S4.3 | M1 (S4.1) | M8 | `FakeRetrievalService` returning a fixed `RetrievalResult` |

## I provide

| I provide | To seat | By milestone | Interface reference |
|---|---|---|---|
| `services/jobs.py::transition`, `InvalidTransition`, `TERMINAL` | M4 (extraction task), M1 (uploads) | M1 + 1 day | `03-CONTRACTS.md` section 4 |
| `POST/GET {p}/imports/...`, retry, cancel | frontend, M4 (Flow A), M1 (S2.1 upload attaches to a `created` job) | M3 (2026-12-22) | `03-CONTRACTS.md` section 2.1 |
| `process_import_job` Celery task that validates, parses and enqueues extraction | M4 | M3 | `04-INTERFACES.md` section 4 |
| `services/ingestion.py::normalize_paste` | M4 | M3 | `03-CONTRACTS.md` section 6 |
| Candidate review API and `services/review.py` with per-candidate outcomes and the six counts | frontend, M4 (Flow A) | M4 (2026-12-30) | `03-CONTRACTS.md` section 2.2 |
| `POST {p}/memories/` manual creation | M2 (same view module), frontend | M5 | `03-CONTRACTS.md` 2.3, ADR-012 |
| `services/batches.py` and `process_batch` task with checkpoints | M4 (pipeline), M1 (uploads) | M6 | `04-INTERFACES.md` section 6 (`Checkpoint`) |
| `services/gateway.py::ContextGateway.request_context(...) -> ContextPackage` | M4 (S4.4), Flo Router owner | M8 | roadmap S4.3 package fields; signature pinned at S4 start |

## Stubbing rule for my consumers

M4's extraction task imports `transition` from `services/jobs.py` and nothing else from my modules. If `jobs.py` is not merged when M4 needs it, M4 copies the `ALLOWED` table into a test fake and I replace it in my PR; the table in `03-CONTRACTS.md` section 4 is the contract, not my code.

## Added 2026-12-23 (retrieval tasks)

### I need

| I need | From | By milestone | Until then I use (stub) |
|---|---|---|---|
| Model service `plan` capability with a reply limit parameter and real errors | NEEDS MODEL SERVICE OWNER (R1); backend client M4 | M7 | `tests/fakes.py::FakePlanClient`; rules-only fallback is the default path in tests |
| `search.run`, `rrf` and the `AuthContext` extension | M2 (R5, R9) | M6 | `tests/fakes.py` lists of `Hit` |
| `rerank.order` | M4 (R7) | M7 | identity reranker fake |
| `history.assemble` | M4 (R8) | M7 | fake returning fixed turns |
| `AIModel.context_window` | M1 (R3) | M6 | `ModelInfo` built from settings in tests |
| Buddy call tokens | NEEDS BUDDY PLATFORM OWNER | M6 | `X-Buddy-Id` header when `DEBUG` is true |

### I provide

| I provide | To | By milestone | Interface reference |
|---|---|---|---|
| `router.plan`, `allowed_indexes` | M4 (history needs `needs_history`) | M7 | `04-INTERFACES.md` section 8 |
| `build_context`, `budget.ceiling` | M4 readers | M7 | section 8 |
| `ContextGateway` and `POST /api/v2/memory/context/` | M4 (brain, chat, webchat readers), buddy teams | M6 (core), M7 (full) | `10-RETRIEVAL-PLAN.md` section 7 |
| Proposals endpoint | buddy teams | M8 | `03-CONTRACTS.md` 9.3 |
