# M2 definition of done

## Roadmap section 18, verbatim

> A task is complete only when all applicable conditions are satisfied.
>
> - Implementation follows the approved architecture.
> - Existing FloBrain conventions are respected.
> - Database migrations are reviewed.
> - API contracts remain compatible.
> - Authentication and authorization are enforced.
> - Error handling and retry behavior are implemented.
> - Unit tests pass.
> - Relevant integration tests pass.
> - Relevant security tests pass.
> - Logs and audit events are implemented.
> - Documentation is updated.
> - Pull request is reviewed and approved.
> - No unsupported deployment or production-readiness claims are made.

## Seat-specific gates

| Task | Gate |
|---|---|
| S1.2 | All five `test_s1_2_authz.py` tests pass on real models; `grep -rn "objects\." universal_memory/api/views` finds no direct UM model queries; a non-member GET on `/api/v2/orgs/<id>/memory/memories/` returns 404 with the envelope; removing a `TeamMember` row makes the very next request 404 (no caching); a Celery task payload contains no scopes and the task calls `recheck()`; security tests 1, 2, 4, 6 pass. |
| S1.6 | `test_s1_6_retrieval_export.py` three tests pass; list filters by `kind`, `status`, `tags`, `q` with `pagination` meta identical in shape to `activity/views.py:133-137`; revoked memories are absent from list, detail, search and export; export document validates against `03-CONTRACTS.md` section 2.5 including `manifest.content_sha256`; `memory.exported` event written; security test 12 queryset part passes. |
| S2.2 | Synthetic fixtures under `adapters/fixtures/chatgpt/` cover: linear conversation, branching (`mapping` with multiple children), missing optional fields, truncated JSON, non-ChatGPT zip; all five `test_s2_2_chatgpt_adapter.py` tests pass; `detect()` never reads a whole file; diagnostics are strings without user content. |
| S3.2 | `ClaudeAdapter` passes `test_s3_1_adapter_interface.py` contract tests unchanged and `test_s3_2_claude_adapter.py`; capability entry registered with `status` not `supported` until a fixture validation passes. |
| S4.2 | `test_s4_2_semantic_search.py` passes with `FakeEmbeddingFunction`; a hit whose id is not in `memories_qs(ctx)` is dropped (test seeds a foreign vector deliberately); revoking a memory removes its vector (security test 12 index part); eval set of at least 30 query/memory pairs committed under `tests/fixtures/semantic_eval.json` with recall@5 reported in the PR. |

## Security negative tests that apply to this seat

Tests 1, 2, 4, 6 before S1.2 is done; 12 before S1.6 (queryset) and S4.2 (index) are done; 5 and 15 stay skipped with the stage named.

## Exact CI commands that must pass

```
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --noinput
```

Plus for S1.6, run once against docker Postgres and paste: `python manage.py test universal_memory.tests.test_s1_6_retrieval_export`.

## Added 2026-12-23: retrieval task gates

| Task | Gate |
|---|---|
| R4 index | `test_r4_memories_index.py` (your two tests) pass on Postgres; a committed memory has an embedding within one worker run; revoking clears `embedding` and `search` in the same transaction. |
| R5 | `test_r5_hybrid_search.py` passes; a row outside `scope` can never appear (test seeds foreign rows deliberately); quoted text and codes go to keyword search as exact phrases; every hit carries index, query, kind and rank. |
| R9 | the twelve access tests pass on Postgres in CI; nothing in `AuthContext` comes from a request body; `user_id` is a UUID; a buddy with no opt-in gets an empty package and a logged refusal. |
| R11 deletion | after delete, vector and keyword search return nothing for the item; `rt_history_chunks` and `rt_document_chunks` rows with the deleted source id are gone; a summary covering a deleted message is rebuilt; account deletion clears all four indexes. |
