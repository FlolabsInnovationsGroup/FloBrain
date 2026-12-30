# M3 definition of done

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
| S1.3 | All six `test_s1_3_import_jobs.py` tests pass; the transition test is table-driven and covers every pair in `03-CONTRACTS.md` section 4 (allowed and forbidden); `POST {p}/imports/` with the same `Idempotency-Key` and body twice yields one row and a 200 on the second call, different body yields 409; a job in `extracting` cannot be retried (409 `invalid_state_transition`); `transition` uses `select_for_update` and writes `job.state_changed`; error bodies never contain `content` (test asserts a marker string is absent); `process_import_job` enqueues extraction with the exact payload keys; security tests 3 and 14 pass; M2 security review ticked. |
| S1.5 | All five `test_s1_5_candidate_review.py` tests pass; approving twice returns the same `memory_id` with no second `CanonicalMemory`; two threads approving the same candidate (`TransactionTestCase`, Postgres run) produce one memory; batch returns the six counts and one result per decision; a candidate whose job is not `review_required` is refused with 409; approvals re-check scope through `recheck()`; `candidate.reviewed` and `memory.approved` events written. |
| S2.3 | `test_s2_3_batch_processing.py` four tests pass with `InMemoryAdapter`; a batch failing at record 7 of 10 resumes from checkpoint 7 on retry and the first 6 records are not re-persisted (assert by `dedup_key` counts); `progress` totals equal enumerated records; a partially failed import ends `partially_completed` with the failed record ids in `progress`. |
| S4.3 | `test_s4_3_context_gateway.py` passes; the `ContextPackage` carries request id, authorized scope, selected memory ids and versions, evidence references, omitted count, omission reasons, token estimate, disclosure id (roadmap S4.3); token budget enforced by dropping whole memories, never truncating one (pattern from `memory/context_assembler.py:84-85`); a `memory.disclosed` event is written per request; an agent-supplied memory dump in the request is ignored (not persisted, not returned). |

## Security negative tests that apply to this seat

Tests 3 and 14 pass before S1.3 is done. `test_unauthorized_user_cannot_approve` passes before S1.5 is done.

## Exact CI commands that must pass

```
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --noinput
```

Plus, for S1.5 only, the concurrency test run against docker Postgres with output pasted: `python manage.py test universal_memory.tests.test_s1_5_candidate_review`.

## Added 2026-12-23: retrieval task gates

| Task | Gate |
|---|---|
| R6 | `test_r6_router.py` passes; with the model client disabled the plan is rules plus one query; the model can never add an index; invalid JSON or a timeout falls back; every plan is in `RetrievalLog`. |
| R8 orchestrator | `test_dynamic_budgets_differ_per_question` and `test_ceiling_is_the_smallest_of_limits` pass; no code reads `MEMORY_RETRIEVAL_LIMIT`, `MEMORY_CONTEXT_TOKEN_BUDGET`, `MEMORY_LEXICAL_CORPUS_LIMIT` or `CHAT_HISTORY_TOKEN_BUDGET` (grep in the PR); `fit` drops whole items, never truncates one; the last four turns are always kept; every step is timed in the log. |
| R9 gateway | `test_12_every_package_has_disclosure` and `test_http_context_endpoint_contract` pass; 403 `consent_required`, 403 `access_denied`, 404 `not_found` as specified; the package carries `omitted` with reasons, `token_estimate`, `disclosure_id`, and `source` (file, heading) for knowledge items. |
| R11 proposals | a proposal without evidence is rejected; stored `data_class` is never below the buddy's; `requires_review` is true; the six counts are returned; M2 security review ticked. |
