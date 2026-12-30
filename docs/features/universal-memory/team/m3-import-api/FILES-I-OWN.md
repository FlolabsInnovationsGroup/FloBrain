# M3 files

Paths relative to `flobrain-core/backend/` unless they start with `docs/`.

## May create or edit

| Path | Notes |
|---|---|
| `universal_memory/services/ingestion.py` | create job, fingerprint, paste normalization, dispatch |
| `universal_memory/services/jobs.py` | state machine, `transition`, locking |
| `universal_memory/services/review.py` | approve/reject/skip/defer/batch, calls `MemoryDomainService` |
| `universal_memory/services/batches.py` | S2.3 checkpoints |
| `universal_memory/services/gateway.py` | S4.3 |
| `universal_memory/api/views/imports.py`, `api/views/candidates.py` | |
| `universal_memory/api/serializers/imports.py`, `api/serializers/candidates.py` | |
| `universal_memory/api/routes/imports.py`, `api/routes/candidates.py` | each exports `urlpatterns` |
| `universal_memory/tasks/imports.py`, `tasks/batches.py` | `universal_memory.tasks.process_import_job`, `process_batch` |
| `universal_memory/tests/test_s1_3_import_jobs.py`, `test_s1_5_candidate_review.py`, `test_s2_3_batch_processing.py`, `test_s4_3_context_gateway.py`, `test_e2e_flow_e_external_integration.py` | |
| `universal_memory/tests/test_sec_negative.py` functions 3 and 14 only | |
| `universal_memory/tests/fakes.py`: `FakeDomainService` | M4 owns the file; add in a PR M4 reviews within a day |
| `universal_memory/api/views/memories.py`: the `post` (manual creation) method only, by agreement with M2 | ADR-012; coordinate in the PR, M2 approves |
| `docs/features/universal-memory/team/m3-import-api/*` | |

## Must not touch without the owner's review

| Path | Owner | How to request a change |
|---|---|---|
| `universal_memory/models/*`, `migrations/*`, `services/domain.py`, `adapters/base.py`, `adapters/registry.py`, `api/envelope.py`, `events/emit.py`, `policies/defaults.py`, `services/storage/`, `services/retrieval.py`, `urls.py`, `apps.py`, `admin.py` | M1 | describe what you need in your PR or `07-DECISIONS-NEEDED.md`; M1 ships within a day. Exception: you may add the `include(...)` lines for `api/routes/imports.py` and `api/routes/candidates.py` to `universal_memory/urls.py` in your own PR. |
| `universal_memory/services/authz.py`, `api/scope.py`, `api/permissions.py`, `services/queries.py`, `services/export.py`, `services/semantic.py`, `api/views/search.py`, `api/views/export.py`, `api/serializers/memories.py`, `api/serializers/export.py`, `api/routes/memories.py`, `tasks/indexing.py`, `adapters/chatgpt.py`, `adapters/claude.py` and their fixtures | M2 | comment on M2's PR |
| `universal_memory/services/extraction/`, `services/candidates.py`, `services/pipeline.py`, `tasks/extraction.py`, `adapters/gemini.py`, `tests/factories.py`, `tests/test_e2e_flow_a/b/c/d_*.py` | M4 | comment on M4's PR; for candidate rows in your tests use `tests/factories.py::candidate` |
| `flobrain/settings.py`, `flobrain/urls.py`, `requirements.txt`, `.github/workflows/*` | M1 (two approvals) | ask M1 |
| `users/`, `teams/`, `memory/`, `brain/` | existing owners | ADR |

## Protocol reminders

- Only `services/jobs.py::transition` changes `ImportJob.state`. M4's extraction task calls it; it never sets `state` directly. If you see `job.state = ...` outside `jobs.py` in review, request changes.
- Only `services/domain.py` (M1) creates `CanonicalMemory`. Your `services/review.py` calls `approve_candidate`; it never does `CanonicalMemory.objects.create`.

## Added 2026-12-23 (retrieval tasks)

| Path | Notes |
|---|---|
| `universal_memory/retrieval/router.py`, `retrieval/orchestrator.py`, `retrieval/budget.py` | R6, R8 |
| `universal_memory/services/gateway.py`, `api/views/context.py`, `api/routes/context.py` | R9 |
| `universal_memory/api/views/proposals.py`, `api/serializers/proposals.py`, `api/routes/proposals.py` | R11 |
| `RetrievalLog` writes (model owned by M1 in `retrieval/indexes/models.py`) | R8 |
| `universal_memory/tests/test_r6_router.py`, the orchestrator and budget tests in `test_r8_orchestrator_history.py`, `test_r9_access_gateway.py` test 12 and the HTTP contract test, `test_buddy_proposal_stored_and_counted` in `test_r11_*` | |
