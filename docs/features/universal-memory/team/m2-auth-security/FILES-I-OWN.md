# M2 files

Paths relative to `flobrain-core/backend/` unless they start with `docs/`.

## May create or edit

| Path | Notes |
|---|---|
| `universal_memory/services/authz.py` | `AuthContext`, resolvers, `require_scope`, `recheck`, scoped querysets |
| `universal_memory/api/scope.py`, `universal_memory/api/permissions.py` | request to context; mixin |
| `universal_memory/services/queries.py` | S1.6 listing, filters, text search |
| `universal_memory/services/export.py` | S1.6 export document |
| `universal_memory/services/semantic.py`, `universal_memory/tasks/indexing.py` | S4.2 |
| `universal_memory/api/views/memories.py`, `api/views/search.py`, `api/views/export.py` | |
| `universal_memory/api/serializers/memories.py`, `api/serializers/export.py` | |
| `universal_memory/api/routes/memories.py` | exports `urlpatterns` for memories, search, export, policies read |
| `universal_memory/adapters/chatgpt.py`, `universal_memory/adapters/claude.py` | S2.2, S3.2 |
| `universal_memory/adapters/fixtures/chatgpt/`, `adapters/fixtures/claude/` | synthetic fixtures only |
| `universal_memory/tests/test_s1_2_authz.py`, `test_s1_6_retrieval_export.py`, `test_s2_2_chatgpt_adapter.py`, `test_s3_2_claude_adapter.py`, `test_s4_2_semantic_search.py`, `test_e2e_flow_d_deletion.py` | |
| `universal_memory/tests/test_sec_negative.py` functions 1, 2, 4, 5, 6, 12, 15 only | |
| `universal_memory/tests/fakes.py`: `FakeSpaceRepository`, `make_ctx`, `StaticScopeMixin` | M4 owns the file; add your fakes in a PR M4 reviews within a day |
| `docs/features/universal-memory/team/00-shared/08-SECURITY.md` | you are the editor of record |
| `docs/features/universal-memory/team/m2-auth-security/*` | |

## Must not touch without the owner's review

| Path | Owner | How to request a change |
|---|---|---|
| `universal_memory/models/*`, `migrations/*`, `services/domain.py`, `adapters/base.py`, `adapters/registry.py`, `api/envelope.py`, `events/emit.py`, `policies/defaults.py`, `services/storage/`, `services/retrieval.py`, `urls.py`, `apps.py`, `admin.py` | M1 | describe the field/signature you need in your PR or `07-DECISIONS-NEEDED.md`; M1 ships within a day. Exception: you may add the single `include(...)` line for `api/routes/memories.py` to `universal_memory/urls.py` in your own PR. |
| `universal_memory/services/ingestion.py`, `services/jobs.py`, `services/review.py`, `services/batches.py`, `services/gateway.py`, `api/views/imports.py`, `api/views/candidates.py`, `api/serializers/imports.py`, `api/serializers/candidates.py`, `api/routes/imports.py`, `api/routes/candidates.py`, `tasks/imports.py`, `tasks/batches.py` | M3 | comment on M3's PR |
| `universal_memory/services/extraction/`, `services/candidates.py`, `services/pipeline.py`, `tasks/extraction.py`, `adapters/gemini.py`, `adapters/fixtures/gemini/`, `tests/factories.py`, `tests/test_e2e_flow_a/b/c/e_*.py` | M4 | comment on M4's PR |
| `flobrain/settings.py`, `flobrain/urls.py`, `requirements.txt`, `.github/workflows/*` | M1 (two approvals) | ask M1; for `UM_VECTOR_COLLECTION` (S4.2) write the setting and `.env.example` line in your PR and request M1's approval |
| `users/`, `teams/`, `memory/`, `brain/` | existing owners | ADR; you never need to edit `teams/` for S1.2, you read `TeamMember` only |

## Protocol reminders

- `users/permissions.py` says the project deliberately reuses `get_user_from_request`; `api/scope.py` calls `flobrain.api_support.authenticate` and nothing else for identity.
- Views never query UM models directly; they call your `*_qs(ctx)` helpers. If you see `CanonicalMemory.objects` in a view during review, request changes.

## Added 2026-12-23 (retrieval tasks)

| Path | Notes |
|---|---|
| `universal_memory/retrieval/search.py` | R5 |
| `universal_memory/services/semantic.py`, `tasks/indexing.py` (now pgvector, no Chroma) | R4 |
| `universal_memory/services/authz.py` additions (`reader`, `ceiling`, `memory_on`, scope builders) | R9 |
| `universal_memory/tests/test_r4_memories_index.py` (except the legacy-move test, M1), `test_r5_hybrid_search.py`, `test_r9_access_gateway.py` tests 01 to 09 and 11, and `test_delete_every_copy_and_account_deletion` in `test_r11_capture_proposals_deletion.py` | |
| `users/views.py` account-deletion hook for the four indexes | R11, two approvals including M1 |
