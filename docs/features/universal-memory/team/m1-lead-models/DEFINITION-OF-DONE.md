# M1 definition of done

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
| S0.2 | Done 2026-12-14: `03-CONTRACTS.md` header reads APPROVED; every `PROPOSED` item accepted via ADR-002 to ADR-012. Remaining duty: record the diff if a companion file arrives. |
| S0.3 | Every seat's `FILES-I-OWN.md` reviewed by its owner; no path appears in two "May create or edit" lists. |
| S1.1 | Migration `0001_initial` applies on SQLite and on docker Postgres; `migrate universal_memory zero` succeeds on SQLite; `makemigrations --check --dry-run` clean; all six `test_s1_1_models.py` tests pass; `MemoryDomainService.approve_candidate` is transactional and idempotent (test in M3's module relies on it); `record_event` refuses value-bearing payload keys; "Migration verification report" section pasted in the PR body. |
| S2.1 | Hostile fixtures committed under `universal_memory/tests/fixtures/archives/` (traversal entry, absolute path, symlink entry, 1000:1 ratio bomb, over-entry-count archive); every one rejected before any byte lands outside the quarantine dir; `test_s2_1_upload_quarantine.py` and `test_sec_negative.py` tests 7 and 8 pass; M2 security review ticked. |
| S3.1 | `InMemoryAdapter` and `ChatGPTAdapter` both pass `test_s3_1_adapter_interface.py` contract tests; registry resolves by provider and by detection; versions are semver strings. |
| S3.4 | `GET /api/v2/memory/providers/` returns only registered adapters with status derived from configuration, never `supported` for a provider without a passing fixture validation. |
| S4.1 | `test_s4_1_retrieval_service.py` five tests pass; every returned id was re-joined to `memories_qs(ctx)`; a `memory.disclosed` event is written per call with the ids and token estimate. |

## Security negative tests that apply to this seat

Tests 7, 8 and 13 in `universal_memory/tests/test_sec_negative.py` pass before S2.1 (7, 8) and S1.1 plus S1.6 (13) are called done.

## Exact CI commands that must pass

From `flobrain-core/backend/`:

```
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --noinput
```

Plus, for migration PRs only, run against docker Postgres (`06-ENV-SETUP.md` section 6):

```
python manage.py migrate
python manage.py test universal_memory
```

and paste both outputs.

## Added 2026-12-23: retrieval task gates

| Task | Gate |
|---|---|
| R3 | `SELECT '[1,2,3]'::vector` works in dev and CI; `embed()` returns 384 floats and is the only place a model is named; `rt_knowledge_chunks`, `rt_history_chunks`, `rt_document_chunks`, `rt_retrieval_log` exist with HNSW and GIN indexes; `um_memories.embedding` and `search` added by vendor-guarded migrations; `makemigrations --check` clean on both vendors; `test_r3_pgvector_store.py` passes on Postgres and skips visibly on SQLite. |
| R4 legacy move | `um_import_legacy --dry-run` and the real run report counts equal to eligible `MemoryNode` rows; a second run adds nothing; moved rows are `active`, `user_confirmed`, `data_class` 2, `category` `uncategorised`, with evidence from `source_chat_id`/`source_message_id`. |
| R10 | `test_r10_okf_ingest.py` passes; a file missing `type`, `title` or `data_class` is rejected and listed in the report; `review_by` in the past marks `stale`; every chunk carries `file_path` and `heading_path`. |
| R12 | `chromadb` absent from `requirements.txt`; `MEMORY_VECTOR_*` gone; `memory/embedding_service.py`, `hybrid_retrieval_service.py`, `knowledge_graph_service.py`, `workflow_service.py` deleted; `brain/views.py` has no path to `memory.tier_2`; comparison table from R2 in the PR; flag on in production for two weeks first. |
