# M3 STATE (living)

Read this first every session. Update it before you stop. Commit it with the code.

## Current task

- Roadmap ID: S1.3 (import API and job lifecycle), PR 1: state machine, serializers, paste normalization, no ORM.
- Branch: `feat/memory-s1-3-import-jobs` (not yet created; cut from `origin/main`).
- Started on: 2026-12-15 (planned).

## Last green run

- Command: `python manage.py test universal_memory -v 2` (pack generator, 2026-12-14 and 2026-12-23, Python 3.12 venv, `DB_ENGINE=sqlite`, `CHANNEL_LAYER=inmemory`)
- Result: `Ran 128 tests in 0.119s  OK (skipped=127)` (2026-12-23 run after adding the R-task skeletons; the 2026-12-14 run was `Ran 78 tests  OK (skipped=77)`). My modules (`test_s1_3_import_jobs.py`, `test_s1_5_candidate_review.py`, `test_s2_3_batch_processing.py`, `test_s4_3_context_gateway.py`, `test_e2e_flow_e_external_integration.py`, functions 3 and 14 in `test_sec_negative.py`) all skip.

## Done since last merge

- Nothing. Pack read.

## Decisions made in this seat

- 2026-12-14 (decided, S0.2): state table in `03-CONTRACTS.md` section 4 is the contract; `review_required` is re-entrant; `completed` only via review/committing. Binding.
- 2026-12-14 (decided, ADR-006): `Idempotency-Key` header, unique per `(created_by, key)`, 200 on identical replay, 409 on different body (ADR-006).

## Open questions / blocked on

| Who | What | Since |
|---|---|---|
| M1 | scaffold merged; then models | 2026-12-14 |
| M2 | `AuthContext`, `UMContextMixin`, `make_ctx` (or I write `make_ctx` first) | 2026-12-14 |
| M4 | confirm `extract_import_job` payload keys before PR 2 | 2026-12-14 |

## Gotchas discovered

- Celery tasks in this repo are `@shared_task(name="app.tasks.name", bind=True, max_retries=...)` (`chat/tasks.py:36-42`); autodiscovery requires the module to be importable as `universal_memory.tasks` (a package with `__init__.py` importing the task modules).
- `transaction.on_commit` is used in the repo to defer derived-store work (`memory/views.py:302`); enqueue extraction the same way so a rolled-back job never dispatches a task.
- SQLite in tests ignores `select_for_update`; the concurrency gate for S1.5 must run on Postgres (`TransactionTestCase` + threads) and is skipped on SQLite with `connection.vendor`.
- V2 list responses use `{"results", "pagination"}` (`activity/views.py:133-137`); legacy views use `{"error"}`; do not mix.

## Next steps

1. Day one: branch, write `services/jobs.py` pure state machine with the full `ALLOWED` table and `InvalidTransition`.
2. Write `api/serializers/imports.py` and `services/ingestion.py::fingerprint/normalize_paste`; un-skip and pass `test_invalid_transition_rejected`; open PR 1 with pasted output.
3. After M1's models and M2's context land: views, idempotency, `process_import_job`, remaining S1.3 tests, security tests 3 and 14; then S1.5 review service against `FakeDomainService` until M1's domain service merges.

## Added 2026-12-23

- The 18 December change requests are integrated (`00-shared/10-RETRIEVAL-PLAN.md`). My retrieval tasks are listed in `BRIEF.md` under "Added 2026-12-23". S1 work is unchanged.
- Next step after the three above:
4. After R5 lands: R6 router with `FakePlanClient` and rules-only fallback; then the gateway core (R9) so M4 can switch the main chat behind `RETRIEVAL_V2`.
