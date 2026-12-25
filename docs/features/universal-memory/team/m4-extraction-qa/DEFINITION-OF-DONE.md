# M4 definition of done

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
| S1.4 | All six `test_s1_4_extraction.py` tests pass; `validate_document` rejects unknown keys, bad `kind`/`claim_type`, confidence outside [0, 1], more than 50 candidates; `verify_evidence` drops a candidate whose quote is not `record.text[span_start:span_end]` and counts it as `fabricated_evidence`; `assistant_suggested`/`third_party`/`hypothetical` always get `requires_review=True`; a client raising `ExtractionUnavailable` leaves the job retryable in `failed` with `attempt` unchanged, a client returning garbage for every chunk ends `failed` non-retryable, a mixed run ends `partially_completed`; the job is never left in `extracting`; `persist_candidates` is idempotent on re-run (same `dedup_key` count); golden set of at least 20 synthetic records with labelled expected candidates committed, and the PR body reports precision, recall and the false-promotion rate (candidates that would be committed as `explicit` but are labelled assistant/third-party/hypothetical); security tests 9, 10, 11 pass; M2 security review ticked for the real client. |
| S2.4 | `test_s2_4_pipeline.py` passes with a synthetic ChatGPT fixture through `InMemoryAdapter` or the real adapter; every committed memory has evidence rows whose `message_id` exists in the fixture; no `assistant` message yields an `explicit` candidate; user-selected conversation exclusions are honoured; Flow B passes. |
| S3.3 | `GeminiAdapter` passes the S3.1 contract tests and `test_s3_3_gemini_adapter.py`; unrelated Takeout files (Chrome, Maps, Drive) produce no records and a diagnostic; registry entry status is `beta` until a second fixture validates. |
| S4.4 | `test_s4_4_flo_router_integration.py` and Flow C pass; `_build_memory_message` (or its replacement) requests context through `ContextGateway` with the authenticated user and org context; the model receives only the selected memories; memory ids used are recorded per interaction; `MEMORY_RECALL_ENABLED=False` still disables recall; switching models creates no import job; existing `brain/tests.py` still passes unchanged. |
| QA/DevEx | `09-TEST-PLAN.md` matrix matches the test modules (a reviewer can grep every function name); `tests/fakes.py` and `tests/factories.py` have docstrings; CI runs on every PR to `main`; the S1 exit gate output (SQLite in CI and Postgres with a worker) is pasted in `00-shared/STATE.md`. |

## Security negative tests that apply to this seat

Tests 9, 10, 11 pass before S1.4 is done.

## Exact CI commands that must pass

```
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --noinput
```

Plus, for the S1 exit gate, against docker Postgres with `celery -A flobrain worker` running and the real extraction client configured:

```
python manage.py test universal_memory.tests.test_e2e_flow_a_basic_import -v 2
```

with the output pasted into `00-shared/STATE.md` and the PR that closes M5.

## Added 2026-12-23: retrieval task gates

| Task | Gate |
|---|---|
| R1 backend | `test_r1_model_service_client.py` passes; an HTTP 200 whose body echoes the prompt raises `ExtractionUnavailable`; the reply limit is sent per call; usage is logged with ids only. |
| R2 | at least 30 questions in `questions.jsonl` with `kind` labels covering exact, meaning, multi-part, old-turn, file; the runner prints recall@5, recall@10, first-hit rank, median and p95 time, tokens and cost; baseline for `memory.tier_2.retrieve_memories` recorded in `00-shared/STATE.md`. |
| R7 | `test_r7_rerank.py` passes; first-hit rank on the question set improves over RRF alone (number in the PR); failure keeps merge order and is logged. |
| R8 history | the four history tests pass; `_build_llm_messages` no longer loads every message; a 300-page attachment yields only matching chunks; a fact from turn 12 is recalled at turn 900; the room bot uses `assemble` with `chat_kind='room'`; website chat keeps its fixed cap. |
| R9 readers | with `RETRIEVAL_V2` on, `brain/views.py` calls the gateway and never `memory.tier_2`; with it off, behaviour is unchanged and `brain/tests.py` passes; Flow C passes; `test_10_injected_text_changes_nothing` passes. |
| R11 capture, compression | capture on: a user message of at least `MEMORY_CAPTURE_MIN_CHARS` becomes a candidate with chat id, message id and quote within one worker run; capture off or chat paused: nothing written; assistant claims always `requires_review`; compression eval on the question set shows no loss. |
