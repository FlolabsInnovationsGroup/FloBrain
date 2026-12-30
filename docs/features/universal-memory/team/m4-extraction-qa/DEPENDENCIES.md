# M4 dependencies

## I need

| I need | From seat | By milestone | Until then I use (stub) |
|---|---|---|---|
| Scaffold merged (`adapters/base.py` with `NormalizedRecord`, `UM_*` settings) | M1 | M1 (2026-12-16) | define `NormalizedRecord` locally in `tests/fakes.py` only if the scaffold slips by more than a day, then delete it when `adapters/base.py` lands |
| `ImportJob`, `MemoryCandidate` models | M1 | M2 (2026-12-18) | PR 1 has no persistence; `ExtractionService.extract` returns `CandidateDraft`s and tests assert on them |
| `services/jobs.py::transition`, `InvalidTransition` | M3 | M1 + 1 day | copy the `ALLOWED` table from `03-CONTRACTS.md` section 4 into a test fake; replace with the import when M3 merges |
| `normalize_paste` producing one `NormalizedRecord` from job input | M3 | M3 (2026-12-22) | build `NormalizedRecord` directly in tests |
| `process_import_job` reaching `parsing -> extracting` and enqueueing my task | M3 | M3 | call `extract_import_job` directly in tests with a job row at `extracting` |
| `AuthContext`, `recheck()` for the worker | M2 | M2 | `tests/fakes.py::make_ctx`; `recheck` patched to identity |
| V1 (worker returns strict JSON?) | me | before PR 2 | `FakeExtractionClient` in every test; `MultimodalExtractionClient` behind the protocol, exercised manually against the worker only when `MULTIMODAL_SERVICE_URL` is explicitly set by me |
| `ChatGPTAdapter` and `services/batches.py` for S2.4 | M2, M3 | M6 | `InMemoryAdapter` over hand-built `NormalizedRecord`s |
| `ContextGateway.request_context` for S4.4 | M3 (S4.3) | M8 | `FakeContextGateway` returning a fixed package |
| Approved candidates and list/export endpoints to make Flow A pass | M3 (S1.5), M2 (S1.6) | M4, M5 | Flow A stays skipped until both merge; then I un-skip it |

## I provide

| I provide | To seat | By milestone | Interface reference |
|---|---|---|---|
| `tests/fakes.py` (`FakeExtractionClient`, `InMemoryAdapter`; others add `FakeDomainService`, `make_ctx`, `FakeSpaceRepository`, `StaticScopeMixin`, `FakeQuarantine`) | all | M1 + 1 day | `04-INTERFACES.md` section 9 |
| `tests/factories.py` (`user`, `team`, `space`, `job`, `candidate`, `memory`, `evidence`) | all | M2 + 1 day | section 9 |
| `ExtractionPolicy`, `CandidateDraft`, `EvidenceDraft`, `ExtractionOutcome` types | M3 (policy snapshot keys), M1 (domain reads candidates) | M1 + 1 day | section 4 |
| `ExtractionService.extract(records, policy) -> ExtractionOutcome` | M3 (pipeline), M2 (S2.2 can assert its records extract) | M3 | section 4 |
| `extract_import_job` Celery task, name and payload | M3 | M3 | section 4 |
| `persist_candidates(job, drafts, chunk_id) -> PersistReport` | M3 (review reads the rows) | M4 (2026-12-30) | section 5 |
| Golden extraction set and false-promotion metric in PR bodies | lead, M3 | M4 | roadmap S1.4 acceptance |
| `services/pipeline.py` for archives (S2.4) | M3, M2 | M6 | section 6 consumers |
| `GeminiAdapter` and fixtures | M1 (registry) | M7 | section 6 |
| Flow A, B, C E2E modules and the Postgres exit-gate run | all, lead | M5, M6, M8 | `09-TEST-PLAN.md` section 4 |
| CI branch trigger change review | M1 | M1 | ADR-001 |

## Stubbing rule for my consumers

M3 treats `ExtractionService` as a black box: it enqueues `extract_import_job` with the pinned payload and asserts the job ends in `reconciling`, `partially_completed` or `failed`. It never inspects drafts. If M3 needs candidates in a test before my PR 2, it uses `factories.candidate`.

## Added 2026-12-23 (retrieval tasks)

### I need

| I need | From | By milestone | Until then I use (stub) |
|---|---|---|---|
| Model service fixes: errors as errors, reply limit parameter, token usage, `rerank` and `summarise` capabilities | NEEDS MODEL SERVICE OWNER (R1) | M6 | `FakeRerankClient`, `FakeExtractionClient`; identity reranker fallback |
| `embed()` and `rt_history_chunks`, `rt_document_chunks` | M1 (R3) | M6 | `FakeEmbed`; tests skip on SQLite |
| `router.plan` (`needs_history`) | M3 (R6) | M7 | fixed `Plan` in tests |
| `ContextGateway` | M3 (R9) | M6 | `FakeGateway` for the brain hook tests |
| `um_import_legacy` run before the flag goes on | M1 (R4) | M6 | switch tests seed the new store directly |
| File storage for images and old chats (C12) | NEEDS DEVOPS | after M8 | database pointers only; move deferred |

### I provide

| I provide | To | By milestone | Interface reference |
|---|---|---|---|
| `rerank.order` | M3 (orchestrator) | M7 | `04-INTERFACES.md` section 8 |
| `history.assemble` and the summary worker | M3 (orchestrator) | M7 | section 8 |
| Question set, runner and the comparison table | M1 (R12 PR), lead | M6 baseline, M7 gates | `03-CONTRACTS.md` 9.4 |
| `FakeEmbed`, `FakePlanClient`, `FakeRerankClient`, `FakeGateway` | M1, M2, M3 | M6 | `tests/fakes.py` |
| Readers switched behind `RETRIEVAL_V2` | buddies, product | M6 (main chat), M7 (room, website) | ADR-015 |
