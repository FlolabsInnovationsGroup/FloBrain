# M3 STATE (living)

Read this first every session. Update it before you stop. Commit it with the code.

## Current task

- 2026-12-31, Step 6: buddy proposals (R11 M3 part). Branch `feat/memory-r11-proposals`, stacked on `feat/memory-s2-3-batches` (#448). PR to `main`. Plan and both recommendations approved 2026-12-31.
  - `POST {p}/proposals/` (`api/views/proposals.py`, debug-only buddy login as for `memory/context/`): one `external_proposal` job per call, straight to `review_required`; candidates `inferred`, `requires_review`; 202 `{job_id, counts}` with the six outcomes; `Idempotency-Key`.
  - Buddy kept on the job (`input_ref` `buddy:<id>`), class floor in `policy_snapshot["data_class_floor"]` (max of the buddy's ceiling and D2) until M1 adds `proposed_by_buddy` and `data_class` to `MemoryCandidate` (asked in the PR; M3 writes no migration because M1's local 0002/0003 would clash).
  - Evidence: references plus the buddy's quote (1 to 500 characters, required for now because M1's `_evidence_rows` needs a quote), marked `verified: false`.
  - A call with nothing new: job `failed`, code `nothing_to_review`.
  - The shared skeleton `test_buddy_proposal_stored_and_counted` stays skipped (it needs M1's two columns).

- 2026-12-31, Step 5: resumable archive imports (S2.3). Branch `feat/memory-s2-3-batches`, stacked on `feat/memory-r5-search-wiring` (#447). PR to `main`. Plan and both recommendations approved 2026-12-31.
  - `services/batches.py`: sources (`PasteSource`; `AdapterSource` over the pinned adapter contract; `register_source` for S2.1/S2.2), `start` (count once, resume at the checkpoint, or read the failed records again after a retry), `next_batch`, `save_batch` (candidates, counts, checkpoint in one transaction under the job lock; a batch saved twice or after a cancel is dropped).
  - `tasks/imports.py`: one batch per task run (`acks_late`, `reject_on_worker_lost`, Celery's retries, then failed as retryable); paste runs through the same code with one record.
  - `UM_IMPORT_BATCH_SIZE` = 20 (approved). Failure M4 does not name, or no answer: the whole batch fails (approved).
  - New failure codes `archive_unavailable` (no reader for archives until S2.1/S2.2) and `archive_unreadable` (`AdapterError`).
  - Real worker test (2026-12-31; Redis, Postgres, Celery 5.7 solo pool on Windows, worker killed in batch 3): the resume code works, but Redis hands a killed task out again only after `visibility_timeout` (1 hour by default) and only to a worker started after that. Fix approved the same day: `resume_stalled_imports` every 5 minutes (Celery beat, `um-resume-stalled-imports`) queues again `created` or `extracting` jobs with no change for `UM_IMPORT_STALL_MINUTES` (20). Real worker run with it: the running worker resumed at c7 and finished, 10 candidates, 10 distinct.
  - Known gap: a retry whose failed records give no new candidate lands in `review_required` with nothing open (same open question as a job with zero candidates; ask lead/M1).
  - Next: R11 proposals, then the SPACES doc fix in #435.

- 2026-12-31, Step 4 PR 4c, in two PRs (the copy alone is over 400 lines):
  - 4c-1 `feat/memory-r5-search-port` (on #445): M2's `memory/search` and `memory/settings.py` from #44 `0ac16048` copied to `core/search/`, `core/settings.py`, imports only; `clean` and `RankItem` in `core/search/m2_parts.py`.
  - 4c-2 `feat/memory-r5-search-wiring` (on 4c-1): `filters.in_spaces` (space names -> `um_memory_categories` ids, any case, in the caller's space), `retrieval/engine.py` `HybridEngine` (run, merge, load; M2's numbers from `RETRIEVAL_*`; M1's `embed()` imported lazily, keywords only until #441), `gateway.default_engine` uses it when `RETRIEVAL_V2` is on.
  - Checked 2026-12-31 (PRs of the last 5 days): Ahsan's #44 unchanged since `0ac16048`; M1's #441 (`embed()`) merges cleanly with this stack; M1's STATE says migrations 0002 (pgvector) and 0003 (index tables) exist on local branches, waiting for pgvector on staging. So M3 builds no table.
  - Not run anywhere yet: the hybrid SQL itself (needs pgvector and M1's 0002/0003). R9 01, 03, 05 to 11 and the R5 tests stay skipped.

- 2026-12-31, Step 4 PR 4b: the gateway (R9 M3 part, S4.3). Branch `feat/memory-r9-gateway`, stacked on `feat/memory-r6-router` (#444). PR to `main`.
  - `services/gateway.py` `request_context(scope, question, model, chat, ceiling_tokens)`: scope check, `recheck`, route, search with widening, second lock (over ceiling; not-may-leave for every reader but the main chat), M4's `/memory/rank`, budget, `memory.disclosed` (ids and counts; the website has no space, log only). A refusal is disclosed too. No engine plugged in raises `SearchUnavailable` (503), never an empty answer.
  - `ai_service.rank`; `_call` shared with `extract`. Text that may not leave is sent as "".
  - `POST /api/v2/memory/context/` (`api/views/context.py`): JWT plus `X-Buddy-Id` only when `DEBUG`; `consent_required`, `access_denied`, `not_found`; `room` refused until ADR-021.
  - `authz.resolve_buddy`: until the buddy registry exists every buddy is off (`ConsentRequired`).
  - Un-skipped: S4.3, R9 04, 12 and the HTTP contract test. R9 04 "empty package" is realised as M2's design: `ConsentRequired` / 403 with no item, and the refusal disclosed.

- 2026-12-31, Step 4 PR 4a: deciding what to search (R6, R8 M3 part). Branch `feat/memory-r6-router`, stacked on `feat/memory-s1-5-batch` (#443). PR to `main`. Plan and both recommendations approved 2026-12-31.
  - `flobrain/settings.py` (approved): the `RETRIEVAL_*` limits of 10-RETRIEVAL-PLAN.md section 6, `RETRIEVAL_SPACE_WIDEN_MIN_HITS` = 3, and PROPOSED `RETRIEVAL_SHORT_LOOKUP_WORDS` = 4, `RETRIEVAL_CHARS_PER_TOKEN` = 4, `RETRIEVAL_WEBSITE_MAX_TOKENS` = 1500, `RETRIEVAL_DEFAULT_MODEL_WINDOW` = 16000.
  - `retrieval/router.py`: rules per reader; short or exact lookups get one query; an optional planner may only drop indexes and add rewrites, else rules and one query; the plan is logged with the request id, counts only.
  - `retrieval/spaces.py`: spaces whose name or description share a word with the question, plus "About me" and "Other".
  - `retrieval/orchestrator.py`: `search(engine, plan, ctx)`, widening to every space when fewer than 3 memory hits. `Search.find` is the plug for M2's hybrid search (PR 4c).
  - `retrieval/budget.py`: `ceiling` (smallest of window minus answer room and prompt, plan cap, caller ceiling; website fixed cap) and `fit`.
  - No planner model call exists yet: M4's service has no `/memory/plan`. The router works with it off.
  - Human direction 2026-12-31 for PR 4c: check Ahsan's and M1's PRs (last 5 days); what is missing, M3 builds without conflicting with theirs, and the PR 4c description lists what M3 built so they need not.

- 2026-12-31, Step 3 PR 3b: batch and spaces. Branch `feat/memory-s1-5-batch`, stacked on `feat/memory-s1-5-review` (#442). PR to `main`.
  - `POST {p}/imports/<job_id>/candidates/batch/`: up to 200 decisions, each in its own savepoint; six counts; each failure named by a fixed code (`not_found`, `invalid_state_transition`, `validation_error`).
  - `services/categories.py` + `GET {p}/spaces/` (`memory:read`, with `memory_count`) and `PATCH {p}/spaces/<id>/` (`memory:admin`: name and/or description). "About me" and "Other" keep their names (M1's fallback and chat search find them by name); a name taken (any case) is 400. No event: there is no event type for spaces (ask M1).
  - With 3b, all five S1.5 skeletons run (the concurrency one on Postgres).

- 2026-12-31, Step 3 PR 3a: review one memory at a time (S1.5). Branch `feat/memory-s1-5-review`, stacked on `feat/memory-s1-3-suggested-spaces` (#439). PR to `main`.
  - `services/review.py`: `edit` (tags and space only), `approve` (through M1's `approve_candidate`, optional `edits`), `decide` (reject, skip, defer); the job row is locked first; `_settle` moves the job on and stores the counts.
  - Routes: `imports/<job_id>/candidates/`, `candidates/<id>/` (GET, PATCH), `approve/`, `reject/`, `skip/`, `defer/`.
  - Worker follows the approved S1.5 rule (failures counted, job still reviewed).
  - `core/django_db.py`: on SQLite only, values that are exactly a UUID are sent as 32 hex characters, so M2's SQL works unchanged in CI (promised to Ahsan).
  - Next: PR 3b (batch, `GET spaces/`, `PATCH spaces/<id>/` rename for all memories, approved 2026-12-31).

- 2026-12-30, Step 2 follow-up: suggested spaces. Branch `feat/memory-s1-3-candidate-space`, stacked on `feat/memory-s1-3-import-worker` (#438). PR to `main`.
  - M1 added the columns in #419 (`2fca478b`): `MemoryCandidate.category` (name), `space_is_new`, `tags`; `MemoryCategory`; `services/spaces.py::ensure_personal_space` with seven starters. **No M3 model change or migration.**
  - The whole M3 stack was rebased onto `2fca478b` (no conflicts; old heads kept as local `backup/*-pre-rebase`).
  - `FloBrainDirectory.personal_space` now calls `ensure_personal_space`, so a new user gets the starter spaces.
  - The worker sends the owner's spaces to M4 (`{"key": name, "description"}`, at most 100; a team without spaces sends `[]`, which M4 reads as only "other").
  - `persist_drafts` keeps M4's `space` as `category`, `space_is_new` only when M4 says exactly `true`, and cleaned `tags` (20 x 64, PROPOSED).

- 2026-12-30, Step 2 PR 2b: background job. Branch `feat/memory-s1-3-import-worker`, stacked on `feat/memory-s1-3-import-api` (#437). PR to `main`.
  - `tasks/imports.py::process_import_job` (`run_import`): `from_job`, checks (text present, `allow_external_extraction`, not `private_only`), `recheck` before sending, then `ai_service.extract`; drafts saved; `review_required`, `partially_completed` or `failed` with a fixed error code. Stops quietly if the owner cancelled.
  - `services/ai_service.py`: `POST {MULTIMODAL_SERVICE_URL}/memory/extract`, Bearer `MULTIMODAL_API_KEY`, https or loopback only (`credentials_allowed`), timeout `UM_EXTRACTION_TIMEOUT_S`; M4 error codes mapped to a fixed list.
  - `services/candidates.py::persist_drafts`: every field checked, every quote must equal the source at its span, same claim joined, one row per `(job, dedup_key)`. `dedup_key` is M1's `claim_hash`, not M4's key.
  - `ingestion.dispatch` queues the task after commit with `job_payload` (ids only); `ingestion.normalize_paste`.
  - Setting added (approved): `UM_EXTRACTION_TIMEOUT_S` = 900.
  - Not in it: the suggested area of life on candidates. Waiting for M1's answer ("does your spaces change add `space` to `MemoryCandidate`?"); then a small follow-up PR.

- 2026-12-30, Step 2 PR 2a: import endpoints. Branch `feat/memory-s1-3-import-api`, stacked on `feat/memory-s1-2-access-port` (#436). PR to `main`.
  - Routes `me/memory/imports/` and `orgs/<org_id>/memory/imports/` (+ `<job_id>/`, `retry/`, `cancel/`), one line in `universal_memory/urls.py`.
  - `services/jobs.py::move`: row lock, `transition`, `started_at`/`finished_at`, input text blanked at a terminal state (ADR-007), `job.state_changed` {from, to, attempt}.
  - `services/ingestion.py`: `create_import_job` (Idempotency-Key per user; fingerprint includes the space), `retry_job`, `cancel_job` (pending candidates -> skipped), `get_job`, manual through M1's `create_manual`; `dispatch` is an empty hook for PR 2b.
  - Un-skipped: the 5 remaining S1.3 skeletons; security tests 3 and 14.
- Next, Step 2 PR 2b (approved 2026-12-30): `process_import_job`, `normalize_paste`, AI-service client, new setting `UM_EXTRACTION_TIMEOUT_S` = 900, and a `space` field on `MemoryCandidate` (human approved M3 adding it; tell M1 first, separate migration, see Next steps).

- 2026-12-30, Step 1 of the 2-day plan: M2's access library wired into FloBrain. Branch `feat/memory-s1-2-access-port`, stacked on `feat/memory-s1-3-import-jobs` (PR #435). PR to `main`.
  - Copied unchanged except import lines from multi-modal-perception PR #44 commit `0ac16048`: `memory/access/{context,filters,resolve}.py`, `memory/database.py` -> `universal_memory/core/`.
  - New: `core/django_db.py` (`Database` over Django's connection), `core/directory.py` (`FloBrainDirectory`: users, `TeamMember` roles, `MemorySpace` made on first use; buddies, rooms, website answer none), `services/authz.py` (pack names: `resolve_*`, `recheck`, `job_payload`, `from_job`, `jobs_qs`, `candidates_qs`, `events_qs`, `memories_qs`), `api/scope.py` (`resolve_from_request`, `UMContextMixin`, JWT only).
  - Tests: `tests/test_s1_2_flobrain_wiring.py` (19). M2's `test_s1_2_authz.py` skeleton left skipped for M2.
  - Branch rule (human approved 2026-12-30): one branch per plan step, each PR to `main`, each stacked on the one before.

Earlier (PR #435):
- Roadmap ID: S1.3 (import API and job lifecycle), PR 1: state machine, request serializer, fingerprint, no ORM.
- Branch: `feat/memory-s1-3-import-jobs`, stacked on M1's `feat/memory-s0-scaffold` (PR #419, head `4f9fb617`, commits kept unchanged). PR to `main`; merge after #419. If #419 is squash-merged, rebase this branch onto `main` and drop M1's commits.
- M1's PR #420 (tokenizers pin) is unrelated to M3 and not included.
- Started on: 2026-12-30.

## Last green run

- 2026-12-31, `feat/memory-r11-proposals` (on #448):
  - `python manage.py check` -> `System check identified no issues (0 silenced).`
  - `python manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `python manage.py test universal_memory` -> `Ran 292 tests in 27.567s  OK (skipped=99)`
  - `python manage.py test --noinput` -> `Ran 1417 tests in 309.167s  OK (skipped=99)`
  - Postgres 15 (throwaway container, stopped after): `python manage.py test universal_memory` -> `Ran 292 tests in 77.913s  OK (skipped=95)`
- 2026-12-31, `feat/memory-s2-3-batches` (on #447), with the stalled-import check:
  - `python manage.py check` -> `System check identified no issues (0 silenced).`
  - `python manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `python manage.py test universal_memory` -> `Ran 285 tests in 27.664s  OK (skipped=99)`
  - `python manage.py test --noinput` -> `Ran 1410 tests in 318.657s  OK (skipped=99)`
- 2026-12-31, same branch before the check:
  - Postgres 15 (throwaway container, stopped after): `python manage.py test universal_memory` -> `Ran 282 tests in 73.244s  OK (skipped=95)`
- 2026-12-31, `feat/memory-r5-search-wiring` (on 4c-1, on #445):
  - `python manage.py check` -> `System check identified no issues (0 silenced).`
  - `python manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `python manage.py test universal_memory` -> `Ran 275 tests in 25.740s  OK (skipped=103)`
  - `python manage.py test --noinput` -> `Ran 1400 tests in 311.933s  OK (skipped=103)`
  - Postgres 15 without pgvector (throwaway container, stopped after): `python manage.py test universal_memory` -> `Ran 275 tests in 70.031s  OK (skipped=99)`
- 2026-12-31, `feat/memory-r9-gateway` (on #444):
  - `python manage.py check` -> `System check identified no issues (0 silenced).`
  - `python manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `python manage.py test universal_memory` -> `Ran 265 tests in 25.047s  OK (skipped=103)`
  - `python manage.py test --noinput` -> `Ran 1390 tests in 311.496s  OK (skipped=103)`
  - Postgres 15 (throwaway container, stopped after): `python manage.py test universal_memory` -> `Ran 265 tests in 69.572s  OK (skipped=99)`
- 2026-12-31, `feat/memory-r6-router` (on #443):
  - `python manage.py check` -> `System check identified no issues (0 silenced).`
  - `python manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `python manage.py test universal_memory` -> `Ran 259 tests in 24.516s  OK (skipped=107)`
  - `python manage.py test --noinput` -> `Ran 1384 tests in 306.656s  OK (skipped=107)`
- 2026-12-31, `feat/memory-s1-5-batch` (on #442):
  - `python manage.py check` -> `System check identified no issues (0 silenced).`
  - `python manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `python manage.py test universal_memory` -> `Ran 254 tests in 24.194s  OK (skipped=112)`
  - `python manage.py test --noinput` -> `Ran 1379 tests in 313.102s  OK (skipped=112)`
  - Postgres 15 (throwaway container, stopped after): `python manage.py test universal_memory` -> `Ran 254 tests in 67.780s  OK (skipped=108)`
- 2026-12-31, `feat/memory-s1-5-review` (on #439):
  - `python manage.py check` -> `System check identified no issues (0 silenced).`
  - `python manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `python manage.py test universal_memory` -> `Ran 248 tests in 23.550s  OK (skipped=113)`
  - `python manage.py test --noinput` -> `Ran 1373 tests in 315.542s  OK (skipped=113)`
  - Postgres 15 (throwaway container, stopped after): `python manage.py test universal_memory` -> `Ran 248 tests in 59.879s  OK (skipped=109)`, including `test_concurrent_approvals_no_duplicates`.
- 2026-12-30, `feat/memory-s1-3-candidate-space` (on #438, all rebased on #419 `2fca478b`):
  - `python manage.py check` -> `System check identified no issues (0 silenced).`
  - `python manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `python manage.py test universal_memory.tests.test_s1_3_import_worker` -> `Ran 17 tests in 1.145s  OK`
  - `python manage.py test universal_memory` -> `Ran 241 tests in 26.794s  OK (skipped=116)`
  - `python manage.py test --noinput` -> `Ran 1366 tests in 350.366s  OK (skipped=116)`
- 2026-12-30, `feat/memory-s1-3-import-worker` (on #437):
  - `python manage.py check` -> `System check identified no issues (0 silenced).`
  - `python manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `python manage.py test universal_memory.tests.test_s1_3_import_worker universal_memory.tests.test_s1_3_import_jobs` -> `Ran 41 tests in 1.589s  OK`
  - `python manage.py test universal_memory` -> `Ran 219 tests in 13.234s  OK (skipped=115)`
  - `python manage.py test --noinput` -> `Ran 1344 tests in 303.770s  OK (skipped=115)`
- 2026-12-30, `feat/memory-s1-3-import-api` (on #436, #435, #419):
  - `python manage.py check` -> `System check identified no issues (0 silenced).`
  - `python manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `python manage.py test universal_memory.tests.test_s1_3_import_jobs` -> `Ran 28 tests in 0.737s  OK`
  - `python manage.py test universal_memory` -> `Ran 206 tests in 22.516s  OK (skipped=115)`
  - `python manage.py test --noinput` -> `Ran 1331 tests in 371.921s  OK (skipped=115)`
- 2026-12-30, `feat/memory-s1-2-access-port` (on #435, #419):
  - `python manage.py check` -> `System check identified no issues (0 silenced).`
  - `python manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `python manage.py test universal_memory.tests.test_s1_2_flobrain_wiring` -> `Ran 19 tests in 0.376s  OK`
  - `python manage.py test universal_memory` -> `Ran 199 tests in 18.418s  OK (skipped=122)`
  - `python manage.py test --noinput` -> `Ran 1324 tests in 327.072s  OK (skipped=122)`
- 2026-12-30, on top of #419 (M1 models, migration 0001), Windows, Python 3.11.9 venv:
  - `python manage.py check` -> `System check identified no issues (0 silenced).`
  - `python manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `python manage.py test universal_memory.tests.test_s1_3_import_jobs --noinput` -> `Ran 21 tests  OK (skipped=5)`
  - `python manage.py test universal_memory --noinput` -> `Ran 180 tests in 9.728s  OK (skipped=122)`
  - `python manage.py test --noinput` -> `Ran 1305 tests in 234.523s  OK (skipped=122)` (base is 13 commits behind `main`, hence fewer tests than the run below)
- 2026-12-30, earlier, on plain `origin/main` `705b1218`, before stacking:
  - `python manage.py check` -> `System check identified no issues (0 silenced).`
  - `python manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `python manage.py test universal_memory.tests.test_s1_3_import_jobs -v 2 --noinput` -> `Ran 20 tests  OK (skipped=5)`
  - `python manage.py test universal_memory --noinput` -> `Ran 142 tests in 0.104s  OK (skipped=126)`
  - `python manage.py test --noinput` (whole backend) -> `Ran 1318 tests in 270.265s  OK (skipped=126)`

Earlier (pack generator):
- Command: `python manage.py test universal_memory -v 2` (pack generator, 2026-12-14 and 2026-12-23, Python 3.12 venv, `DB_ENGINE=sqlite`, `CHANNEL_LAYER=inmemory`)
- Result: `Ran 128 tests in 0.119s  OK (skipped=127)` (2026-12-23 run after adding the R-task skeletons; the 2026-12-14 run was `Ran 78 tests  OK (skipped=77)`). My modules (`test_s1_3_import_jobs.py`, `test_s1_5_candidate_review.py`, `test_s2_3_batch_processing.py`, `test_s4_3_context_gateway.py`, `test_e2e_flow_e_external_integration.py`, functions 3 and 14 in `test_sec_negative.py`) all skip.

## Done since last merge (2026-12-30)

- `universal_memory/services/jobs.py`: pure state machine. `STATES`, `TERMINAL`, `TRANSITIONS` ((from, to) -> allowed actors `worker`/`owner`/`service`), `ALLOWED` derived from it, `InvalidTransition` (`code = "invalid_state_transition"`), `transition(current, to, *, actor)`.
- `universal_memory/api/serializers/imports.py`: `CreateImportSerializer`, `ImportPolicySerializer`, `CandidateClaimSerializer`; unknown keys rejected at every level.
- `universal_memory/services/ingestion.py`: `fingerprint(validated_data)` (sha256 of canonical JSON).
- Empty `api/serializers/__init__.py` (the other package files come from M1's scaffold).
- Serializer uses M1's `ImportJob.Method`, `Provider`, `MemoryKind` and `settings.UM_IMPORT_MAX_TEXT_CHARS`; `test_states_match_import_job_model` pins `jobs.STATES` to `ImportJob.State`.
- `test_s1_3_import_jobs.py`: un-skipped `test_invalid_transition_rejected` (every from x to x actor triple against the contract table typed out in the test); added `S13StateMachineRulesTests`, `S13CreateImportSerializerTests`, `S13FingerprintTests`.

## Decisions made in this seat

- 2026-12-14 (decided, S0.2): state table in `03-CONTRACTS.md` section 4 is the contract; `review_required` is re-entrant; `completed` only via review/committing. Binding.
- 2026-12-14 (decided, ADR-006): `Idempotency-Key` header, unique per `(created_by, key)`, 200 on identical replay, 409 on different body (ADR-006).
- 2026-12-30 (M3 human approved): `transition()` also checks the actor against the contract's "Triggered by" column. M4's extraction task must pass `actor="worker"`.
- 2026-12-30: "re-entrant `review_required`" is `review_required -> committing -> review_required`; no self-loop (matches the section 4 rows exactly).
- 2026-12-30 (approved): unknown request keys are a 400 `validation_error`, not silently dropped (forged `owner` fails loudly; security test 3).
- 2026-12-30 (approved): `content` is not HTML-stripped (evidence quotes must match it); only control characters are removed. `title` uses `PlainTextField` (max 255, PROPOSED).
- 2026-12-30 (approved): `normalize_paste` moves to PR 2, after M1's `adapters/base.py::NormalizedRecord` lands; no local copy.
- 2026-12-30: choice fields answer "Not a valid choice." DRF's default repeats the submitted value, which `test_error_envelope_has_no_content` caught.
- 2026-12-30: the request `policy` can only make the space policy stricter (`allow_external_extraction` false, `require_review` true), never looser. VERIFY: which `ProcessingPolicy` row applies to a space is not written down; the oldest row of the space, else the defaults.
- 2026-12-30: an Idempotency-Key reused in another space (personal vs team) is a 409, because the fingerprint includes the space id.
- 2026-12-30 (human approved): new setting `UM_EXTRACTION_TIMEOUT_S`, default 900 s; M3 may add the `space` field on `MemoryCandidate` itself if it integrates M1, M2 and M4 without merge conflicts.
- 2026-12-31 (approved): S1.5 rule: when some parts fail but candidates exist, the worker still goes to `review_required`; the review ends the job `partially_completed`.
- 2026-12-31 (approved): `GET {p}/spaces/` read-only; "rename the space" covers both one memory during review and an existing space for all its memories (PR 3b).
- 2026-12-31, M3 human APPROVED; lead/M1 to confirm in the contract (2.2): `PATCH candidates/<id>/` takes only `tags`, `category`, `space_is_new`. A wording change (`kind`, `subject`, `predicate`, `value`) goes in `POST approve/` as `{"edits": {...}}`, the same shape as batch decisions. Reason: M1's approval marks a memory `user_confirmed` only when the rewrite comes as `edits`, and the candidate has no column to keep the original wording.
- 2026-12-31: Reject, skip and defer repeated give 200 and change nothing; a decided candidate cannot be changed (409). Decisions need the job in `review_required` (409 otherwise), except a repeated approve, which returns the same memory.
- PROPOSED caps awaiting confirmation: `title` 255; manual `claim.tags` 20 items x 64 chars. `UM_IMPORT_MAX_TEXT_CHARS` comes from M1's settings (default 200000).

## Architecture change of 2026-12-30: named memory spaces

Written up in `SPACES-CHANGE-2026-12-30.md` (this folder), the only source document. Positions: M4 agreed to receive the space list; M1 is changing the database; the M3 human approved the contract rule change and the new setting `RETRIEVAL_SPACE_WIDEN_MIN_HITS`. The lead copies the proposed text into `00-shared/`.

M3 scope as given:
1. Send the user's approved spaces to M4 with the text (extraction suggests a space per candidate).
2. In the approval step, let the user accept, change or rename the space.
3. Create a new space only after the user says yes.
4. Orchestrator: pick which of that user's spaces to search; always include "About me" and "Other".
5. If too little is found, search all the spaces that reader is allowed to see.

Impact (not yet in any contract):
- CONFLICT: `03-CONTRACTS.md` 3.1 allows one personal space per user (`um_space_one_personal_per_user`). Named spaces need an M1 model change (name, maybe a `system` flag for "About me"/"Other"). M1 decides.
- `extract_import_job` payload (`04-INTERFACES.md` section 4) gains the user's space list; candidate schema (section 5) gains a suggested space. Both need M4 agreement.
- Candidate review (S1.5, `03-CONTRACTS.md` 2.2) gains accept/change/rename space; a space chosen by the user is still validated server-side (must belong to the caller), so the "backend assigns space" rule becomes "the user picks among spaces the backend owns for them".
- Orchestrator (R8): space selection plus a widen-to-all-allowed-spaces fallback; "too little" needs a `RETRIEVAL_*` threshold setting.
- PR 1 is not affected.

## Open questions / blocked on

| Who | What | Since |
|---|---|---|
| M1 | PR #419 (scaffold + S1.1 models) review and merge; this PR is stacked on it | 2026-12-30 |
| M2 | review the wiring of the copied access library (`core/`, `services/authz.py`, `api/scope.py`), and the security checklist | 2026-12-30 |
| M4 | confirm `extract_import_job` payload keys before PR 2 | 2026-12-14 |
| M1 | named spaces: `MemorySpace` model change (in progress) | 2026-12-30 |
| lead | copy `SPACES-CHANGE-2026-12-30.md` section 4 into `00-shared/` contracts | 2026-12-30 |
| M2 | review section 3 rules and which spaces a reader may see | 2026-12-30 |
| M4 | agreed 2026-12-30 to receive the space list; suggested-space field in the candidate schema still to land | 2026-12-30 |

## Gotchas discovered

- Celery tasks in this repo are `@shared_task(name="app.tasks.name", bind=True, max_retries=...)` (`chat/tasks.py:36-42`); autodiscovery requires the module to be importable as `universal_memory.tasks` (a package with `__init__.py` importing the task modules).
- `transaction.on_commit` is used in the repo to defer derived-store work (`memory/views.py:302`); enqueue extraction the same way so a rolled-back job never dispatches a task.
- SQLite in tests ignores `select_for_update`; the concurrency gate for S1.5 must run on Postgres (`TransactionTestCase` + threads) and is skipped on SQLite with `connection.vendor`.
- M2's raw SQL filters pass `str(uuid)` (with dashes). On SQLite Django stores UUIDs as 32 hex characters, so those filters match nothing there; Postgres is fine. Matters for Step 4 (M2's search over `DjangoDatabase`): convert ids in `DjangoDatabase` or run those tests on Postgres only. Not decided.
- DRF's default authentication includes Session and Basic; `UMContextMixin` switches them off so only the FloBrain JWT counts.
- ADR-007 blanks `input_text` at every terminal state, `failed` included. So a retried paste job has no text left to process; per the ADR the user re-imports. PR 2b must fail such a run cleanly (reason `input_gone`). Raise with the lead if retry of pasted text matters.
- `title` in the create body has no column on `ImportJob`; it is validated and dropped. VERIFY with M1.
- M4's kinds, claim types and `recommended_action` values match M1's choices exactly (checked against #44 `memory/extraction/schema.py`).
- `extracting -> partially_completed` is terminal, so candidates of such a job cannot reach `review_required` through the state table. M3 recommendation for S1.5 (2026-12-30, to confirm): when some parts failed but candidates exist, the worker goes `reconciling -> review_required` and records the failures in `progress.failed`; when the last candidate is reviewed, the owner's move is `review_required -> partially_completed` (an existing row, "some failed"). `extracting -> partially_completed` stays for archives (S2.3). No contract row changes.
- V2 list responses use `{"results", "pagination"}` (`activity/views.py:133-137`); legacy views use `{"error"}`; do not mix.

## Next steps

1. Done 2026-12-30 (uncommitted): `services/jobs.py`, `api/serializers/imports.py`, `services/ingestion.py::fingerprint`, `test_invalid_transition_rejected` green.
2. PR 1 opened to `main`, stacked on #419; get M1 review and M2 security checklist; rebase after #419 merges.
3. Named-spaces change: document written (`SPACES-CHANGE-2026-12-30.md`); get it into `00-shared/` contracts and M1's model before S1.5 starts.
4. After M1's models and M2's context land: views, idempotency, `process_import_job`, remaining S1.3 tests, security tests 3 and 14; then S1.5 review service against `FakeDomainService` until M1's domain service merges.

## Added 2026-12-23

- The 18 December change requests are integrated (`00-shared/10-RETRIEVAL-PLAN.md`). My retrieval tasks are listed in `BRIEF.md` under "Added 2026-12-23". S1 work is unchanged.
- Next step after the ones above:
5. After R5 lands: R6 router with `FakePlanClient` and rules-only fallback; then the gateway core (R9) so M4 can switch the main chat behind `RETRIEVAL_V2`.
