# M1 files

Goal: two seats never edit the same file in the same week. Paths are relative to `flobrain-core/backend/` unless they start with `docs/` or `.github/`.

## May create or edit

| Path | Notes |
|---|---|
| `universal_memory/__init__.py`, `apps.py`, `admin.py`, `urls.py` | `urls.py` only includes the per-seat `api/routes/*.py` modules |
| `universal_memory/models/` (all files) | the six models plus `ProcessingPolicy` |
| `universal_memory/migrations/` (all files) | nobody else writes here |
| `universal_memory/services/domain.py` | the only canonical writer |
| `universal_memory/services/storage/` (`quarantine.py`, `archives.py`) | S2.1 |
| `universal_memory/services/retrieval.py` | S4.1 |
| `universal_memory/adapters/base.py`, `adapters/registry.py` | interface and registry |
| `universal_memory/api/envelope.py` | error envelope helper |
| `universal_memory/api/serializers/common.py`, `api/serializers/providers.py` | shared representation helpers, providers |
| `universal_memory/api/views/uploads.py`, `api/views/providers.py` | S2.1, S3.4 |
| `universal_memory/api/routes/providers.py`, `api/routes/uploads.py` | |
| `universal_memory/events/emit.py` | `record_event` |
| `universal_memory/policies/defaults.py` | |
| `universal_memory/tests/test_s1_1_models.py`, `test_s2_1_upload_quarantine.py`, `test_s3_1_adapter_interface.py`, `test_s3_4_provider_registry.py`, `test_s4_1_retrieval_service.py` | |
| `universal_memory/tests/test_sec_negative.py` functions 7, 8, 13 only | other functions belong to their owners |
| `flobrain/settings.py` (`INSTALLED_APPS`, `UM_*` block), `flobrain/urls.py` (one include) | two approvals still apply |
| `flobrain-core/backend/CLAUDE.md`, `.env.example` (`UM_*` lines) | |
| `docs/features/universal-memory/team/00-shared/*` | you are the editor of record; others propose changes via PR |
| `docs/features/universal-memory/team/m1-lead-models/*` | |

## Must not touch without the owner's review

| Path | Owner | How to request a change |
|---|---|---|
| `universal_memory/services/authz.py`, `api/scope.py`, `api/permissions.py` | M2 | comment on M2's PR or write the need in `07-DECISIONS-NEEDED.md` |
| `universal_memory/services/queries.py`, `services/export.py`, `services/semantic.py`, `api/views/memories.py`, `api/views/search.py`, `api/views/export.py`, `api/serializers/memories.py`, `api/serializers/export.py`, `api/routes/memories.py`, `tasks/indexing.py`, `adapters/chatgpt.py`, `adapters/claude.py`, `adapters/fixtures/chatgpt/`, `adapters/fixtures/claude/` | M2 | same |
| `universal_memory/services/ingestion.py`, `services/jobs.py`, `services/review.py`, `services/batches.py`, `services/gateway.py`, `api/views/imports.py`, `api/views/candidates.py`, `api/serializers/imports.py`, `api/serializers/candidates.py`, `api/routes/imports.py`, `api/routes/candidates.py`, `tasks/imports.py`, `tasks/batches.py` | M3 | same |
| `universal_memory/services/extraction/`, `services/candidates.py`, `services/pipeline.py`, `tasks/extraction.py`, `adapters/gemini.py`, `adapters/fixtures/gemini/`, `tests/fakes.py`, `tests/factories.py`, `tests/test_e2e_flow_*.py` | M4 | same |
| `memory/` (entire legacy app) | nobody this cycle | ADR required |
| `users/`, `teams/`, `brain/` | existing owners (`@flomad-labs/backend-team`) | ADR plus two approvals; S4.4 hook in `brain/views.py` is M4's with your review |
| `requirements.txt`, `Dockerfile`, `docker-compose.yml` | shared, `NEEDS DEVOPS` awareness | ADR plus two approvals |

## Shared-file protocol (you are the approver)

- Model field requested by another seat: they describe field, type, nullability and why in their PR or in `07-DECISIONS-NEEDED.md`; you ship it in a one-migration PR within one working day.
- `urls.py` include requested: they add the single `include(...)` line in their own PR; you approve. This is the one exception where another seat edits `universal_memory/urls.py`.
- Settings requested: same as model fields; `.env.example` line comes with it.

## Added 2026-12-23 (retrieval tasks)

| Path | Notes |
|---|---|
| `universal_memory/retrieval/embeddings.py`, `retrieval/indexes/` (models for `rt_*`), `retrieval/okf/` | R3, R10 |
| `universal_memory/management/commands/um_import_legacy.py`, `okf_ingest.py` | R4 legacy move, R10 |
| `flobrain-core/backend/docker-compose.yml` `db` image (`pgvector/pgvector:pg15`) | R3, two approvals, `NEEDS DEVOPS` for other environments |
| `universal_memory/tests/test_r3_pgvector_store.py`, `test_r10_okf_ingest.py`, `test_r12_chroma_removal.py`, and `test_legacy_move_counts_match_and_is_repeatable` in `test_r4_memories_index.py` | |
| `memory/` (legacy app): only the chat hook (with M4), the legacy move read path, and the R12 removal | ADR-015 |
