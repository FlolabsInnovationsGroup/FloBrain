# M4 files

Paths relative to `flobrain-core/backend/` unless they start with `docs/` or `.github/`.

## May create or edit

| Path | Notes |
|---|---|
| `universal_memory/services/extraction/` (all files: `types.py`, `schema.py`, `validation.py`, `chunking.py`, `prompts.py`, `client.py`, `service.py`, `filters.py`) | |
| `universal_memory/services/candidates.py` | `persist_candidates` |
| `universal_memory/services/pipeline.py` | S2.4 |
| `universal_memory/tasks/extraction.py` | `universal_memory.tasks.extract_import_job` |
| `universal_memory/adapters/gemini.py`, `universal_memory/adapters/fixtures/gemini/` | S3.3, synthetic fixtures only |
| `universal_memory/tests/fakes.py`, `universal_memory/tests/factories.py` | you own the files; other seats add their fakes/factories in PRs you review within a day |
| `universal_memory/tests/fixtures/extraction_golden/`, `tests/fixtures/semantic_eval.json` (with M2) | |
| `universal_memory/tests/test_s1_4_extraction.py`, `test_s2_4_pipeline.py`, `test_s3_3_gemini_adapter.py`, `test_s4_4_flo_router_integration.py`, `test_e2e_flow_a_basic_import.py`, `test_e2e_flow_b_provider_archive.py`, `test_e2e_flow_c_ai_retrieval.py`, `test_skeleton_health.py` | |
| `universal_memory/tests/test_sec_negative.py` functions 9, 10, 11 only | |
| `brain/views.py` function `_build_memory_message` only, in S4.4, with M1 review | the one place UM touches the legacy chat path; keep the `MEMORY_RECALL_ENABLED` kill switch semantics |
| `.github/workflows/core-backend-ci.yml` | CI gates; two approvals (M1) |
| `docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md` | you are the editor of record |
| `docs/features/universal-memory/team/m4-extraction-qa/*` | |

## Must not touch without the owner's review

| Path | Owner | How to request a change |
|---|---|---|
| `universal_memory/models/*`, `migrations/*`, `services/domain.py`, `adapters/base.py`, `adapters/registry.py`, `api/envelope.py`, `events/emit.py`, `policies/defaults.py`, `services/storage/`, `services/retrieval.py`, `urls.py`, `apps.py`, `admin.py` | M1 | describe what you need in your PR or `07-DECISIONS-NEEDED.md` |
| `universal_memory/services/authz.py`, `api/scope.py`, `api/permissions.py`, `services/queries.py`, `services/export.py`, `services/semantic.py`, `api/views/memories.py`, `api/views/search.py`, `api/views/export.py`, `api/serializers/memories.py`, `api/serializers/export.py`, `api/routes/memories.py`, `tasks/indexing.py`, `adapters/chatgpt.py`, `adapters/claude.py` and their fixtures, `test_e2e_flow_d_deletion.py` | M2 | comment on M2's PR |
| `universal_memory/services/ingestion.py`, `services/jobs.py`, `services/review.py`, `services/batches.py`, `services/gateway.py`, `api/views/imports.py`, `api/views/candidates.py`, `api/serializers/imports.py`, `api/serializers/candidates.py`, `api/routes/imports.py`, `api/routes/candidates.py`, `tasks/imports.py`, `tasks/batches.py`, `test_e2e_flow_e_external_integration.py` | M3 | comment on M3's PR; your extraction task imports `transition` from `services/jobs.py` and nothing else |
| `flobrain/settings.py` (`UM_EXTRACTION_*` settings), `flobrain/urls.py`, `requirements.txt` | M1 (two approvals) | write the setting and `.env.example` line in your PR and request M1's approval |
| `users/`, `teams/`, `memory/` | existing owners | ADR; you reuse `memory.context_assembler.count_tokens` and `memory.testing` by import only |
| `brain/llm/*` | existing owners | you call `brain.llm.get_llm_adapter()`; never modify the adapter in this cycle (ADR-003 option 3 would be a separate decision) |

## Protocol reminders

- `persist_candidates` never sets `ImportJob.state`; the extraction task calls M3's `transition`.
- Nothing in model output sets owner, space, sensitivity or policy. `schema.py` rejects unknown keys.
- Fixtures are synthetic. A fixture that looks like a real person's export is a blocking review comment.

## Added 2026-12-23 (retrieval tasks)

| Path | Notes |
|---|---|
| `universal_memory/retrieval/rerank.py`, `retrieval/history.py`, `retrieval/eval.py` | R7, R8, R2 |
| `universal_memory/tests/retrieval/questions.jsonl` | R2 |
| `universal_memory/management/commands/rt_rebuild_history.py`, `rt_rebuild_documents.py` | R8 |
| `universal_memory/tasks/capture.py`, `tasks/summaries.py`, `api/views/capture.py`, `api/routes/capture.py` | R11 |
| `brain/views.py` (`_build_memory_message`, `_build_llm_messages`, `_capture_memory`), `chat/tasks.py` (`generate_flobrain_response`), `webchat/views.py` (`PublicChatView`): the reader switches only, with M1 review | R8, R9 |
| `universal_memory/tests/test_r1_model_service_client.py`, `test_r2_question_set.py`, `test_r7_rerank.py`, the history tests in `test_r8_orchestrator_history.py`, `test_10_injected_text_changes_nothing` in `test_r9_access_gateway.py`, capture and compression tests in `test_r11_*` | |
| `.github/workflows/core-backend-ci.yml` Postgres service | two approvals (M1) |
