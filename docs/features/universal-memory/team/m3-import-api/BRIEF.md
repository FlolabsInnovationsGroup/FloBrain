# M3 brief: Backend Developer 3 (import jobs, APIs, candidate review, MCP)

Person: UNKNOWN (fill in). GitHub: UNKNOWN.

## Mission

Build the intake and review half of the ingestion pipeline: a user submits material, gets a stable job id, watches the job move through a server-validated state machine, and approves or rejects the candidates extraction produced, with every outcome counted separately. Later, make large archives resumable and put the Context Gateway in front of retrieval.

## Ordered task list

| Task ID | Title | Why in this order | Depends on | Blocks | Deliverables (roadmap, verbatim) | Acceptance criteria (roadmap, verbatim) |
|---|---|---|---|---|---|---|
| S1.3 | Implement the Memory Import API and Job Lifecycle | The job is the spine of S1; the state machine and idempotency can be built and tested with no models | S1.1 and S1.2 | S1.4, S1.5, S2.1, S2.3 | Import API endpoints. Import job model integration. Background task dispatch. State-transition service. Job status API. Retry and cancellation handling. | A user can submit material and receive a job ID. A user cannot inspect another user's job. Duplicate requests with the same idempotency key do not create duplicate jobs. Invalid state transitions are rejected. Failed jobs can be retried safely where permitted. |
| S1.5 | Implement Candidate Review and Approval Services | Turns M4's candidates into canonical memory through M1's domain service; closes the paste-to-memory slice | S1.1, S1.3 and S1.4 | S1.6, S1 exit gate | Candidate review API. Approval and rejection services. Transactional commit implementation. Audit events. Batch-operation support. | Unapproved candidates do not become active canonical memories. Unauthorized users cannot approve candidates. Approval is idempotent. Concurrent approvals do not create duplicate canonical records. Partial batch failures are reported accurately. |
| S2.3 | Implement Resumable Batch Processing | Archives have thousands of conversations; the job you built must checkpoint and resume | S2.2 and existing background-task infrastructure | S2.4 | Batch processing service. Checkpoint storage. Retry mechanism. Progress reporting. Partial-failure handling. | A failed batch does not require restarting the entire archive. Successfully processed records are not duplicated on retry. Job progress is accurate. Partial imports are reported explicitly. |
| S4.3 | Implement the Context Gateway | The controlled entry point AI consumers use; sits on M1's retrieval service | S4.1 | S4.4 | Context Gateway service. Context package schema. Disclosure event handling. Token-budget enforcement. Integration tests. | Every context request produces a scope-checked, bounded, auditable response. |

Also yours in S1.6: wiring the export route include and the `POST {p}/memories/` manual-creation endpoint (ADR-012) that calls `MemoryDomainService.create_manual`; the export service itself is M2's.

Not scheduled this cycle (documented in cycle 2, after the first version ships; see `00-shared/10-RETRIEVAL-PLAN.md` section 13), default yours: S5.3, S5.4 (with M1), S6.3, S7.5, S8.3.

## Your first PR (small, mergeable, unblocking)

`feat/memory-s1-3-import-jobs`, cut from `origin/main`, target `main`, coded from day one against fakes, opened the day M1's scaffold merges:

1. `universal_memory/services/jobs.py`: the state machine from `03-CONTRACTS.md` section 4 as pure functions over a `JobState` value (`ALLOWED: dict[str, set[str]]`, `TERMINAL`, `transition(current: str, to: str, *, actor: str) -> str` raising `InvalidTransition`). No ORM yet.
2. `universal_memory/api/serializers/imports.py`: `CreateImportSerializer` (`method`, `content`, `title`, `source_provider`, `policy`, `claim` for manual) with the caps from `03-CONTRACTS.md` 2.1, using `flobrain.sanitize.PlainTextField` for `title`. No `owner`, `space`, `created_by` fields, ever.
3. `universal_memory/services/ingestion.py`: `fingerprint(body: dict) -> str` and `normalize_paste(job_id, content, provider) -> NormalizedRecord` (section 6 of `03-CONTRACTS.md`).
4. `universal_memory/tests/test_s1_3_import_jobs.py`: un-skip `test_invalid_transition_rejected` (table-driven over every pair) now; the rest in PR 2.

PR 2 (after M1's models and M2's `AuthContext`): `api/views/imports.py` (create, list, detail, retry, cancel) with `UMContextMixin`, `Idempotency-Key` handling (ADR-006), `tasks/imports.py::process_import_job` doing `created -> validating -> parsing` then enqueueing M4's `extract_import_job`, `api/routes/imports.py`, the remaining five S1.3 tests, and security tests 3 and 14.

## Security negative tests you own (roadmap 16.4)

| # | Test | Module |
|---|---|---|
| 3 | Caller submits a forged owner ID. | `test_sec_negative.py::test_03_forged_owner_id` |
| 14 | Duplicate import jobs attempt to create repeated memories. | `test_sec_negative.py::test_14_duplicate_import_jobs` |

Plus `test_s1_3_import_jobs.py::test_error_envelope_has_no_content` (no submitted text in any error body) and `test_s1_5_candidate_review.py::test_unauthorized_user_cannot_approve`.

## E2E flows you contribute to (roadmap 16.5)

- Flow A (basic import): "Import job created", "User approves" steps; you fix job and review defects found by M4's run.
- Flow B (provider archive): "Candidate review" step and the resumable batches (S2.3).
- Flow C (AI retrieval): "Context Gateway" and "Context filtering" steps (S4.3).
- Flow E (external integration): you own the module `test_e2e_flow_e_external_integration.py`; passable from S6.2, not this cycle.

## Added 2026-12-23: retrieval tasks (the 18 December change requests)

Source and full mapping: `00-shared/10-RETRIEVAL-PLAN.md`. S4.3 (Context Gateway) is realised by R9 with the pinned HTTP contract; the roadmap acceptance criterion for S4.3 still applies.

| Task | Title | Why in this order | Depends on | Blocks | Done when (guide) | Size |
|---|---|---|---|---|---|---|
| R6 | Router and multi-query: rules first, one model call with validated JSON, the model may only drop indexes, fallback to rules and one query | first step of the orchestrator | R1, R5 | R8 | works with the model call off | M |
| R8 (orchestrator, budget) | `build_context` loop (plan, search, merge, rerank, fit, check, up to 3 rounds), `budget.ceiling` from model window, plan cap and caller ceiling, `RetrievalLog` | the dynamic variables of C1 | R6, R7 | R9 | no old constant is read | L |
| R9 (gateway) | `ContextGateway.request_context` in-process and `POST /api/v2/memory/context/`; consent and ceiling checks; `memory.disclosed` and `RetrievalLog` per request; `ContextPackage` with sources for C19 | the one door every reader uses | R5 (core), R8 (full) | buddy teams, M4 readers | twelve access tests green (test 12 is yours) | M |
| R11 (proposals) | `POST {p}/proposals/`: buddy candidates with evidence, stored with `proposed_by_buddy` at the buddy's class or higher, six counts | pulls S6.3 forward | R9, S1.5 | | a proposal becomes a reviewable candidate | M |
