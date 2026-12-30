# M4 STATE (living)

Read this first every session. Update it before you stop. Commit it with the code.

## Current task

- Roadmap ID: S1.4 (extraction service), PR 1: types, schema, validation, chunking, prompts, fake client, service; no persistence.
- Branch: `feat/memory-s1-4-extraction` (not yet created; cut from `origin/main`).
- Started on: 2026-12-15 (planned).

## Last green run

- Command: `python manage.py test universal_memory -v 2` (pack generator, 2026-12-14 and 2026-12-23, Python 3.12 venv, `DB_ENGINE=sqlite`, `CHANNEL_LAYER=inmemory`)
- Result: `Ran 128 tests in 0.119s  OK (skipped=127)` (2026-12-23 run after adding the R-task skeletons; the 2026-12-14 run was `Ran 78 tests  OK (skipped=77)`). The one passing test is mine: `test_skeleton_health.py::test_skeleton_modules_are_discoverable`. My modules (`test_s1_4_extraction.py`, `test_s2_4_pipeline.py`, `test_s3_3_gemini_adapter.py`, `test_s4_4_flo_router_integration.py`, `test_e2e_flow_a/b/c*.py`, functions 9, 10, 11 in `test_sec_negative.py`) all skip.
- Also green on the same run: `manage.py check` (no issues), `makemigrations --check --dry-run` (No changes detected).

## Done since last merge

- Nothing merged. Test skeletons (25 modules, 78 tests) generated under `universal_memory/tests/` and `09-TEST-PLAN.md` written.

## Decisions made in this seat

- 2026-12-14 (decided, S0.2): candidate schema and validation rules in `03-CONTRACTS.md` section 5; `claim_type` drives `verification_status` and forced review; evidence verified by span and quote equality.
- 2026-12-14 (pack, provisional): `ExtractionModelClient` protocol with `FakeExtractionClient` in tests and `MultimodalExtractionClient` wrapping `brain.llm.get_llm_adapter()` (ADR-003, decided).

## Open questions / blocked on

| Who | What | Since |
|---|---|---|
| M1 | scaffold merged | 2026-12-14 |
| me | V1: does the multimodal worker return strict JSON when asked? Needs one manual run with `MULTIMODAL_SERVICE_URL` set | 2026-12-14 |
| M3 | `transition` table import or confirm payload keys | 2026-12-14 |

## Gotchas discovered

- `brain/llm/multimodal_adapter.py` flattens all messages into one `text_input` field (`_format_messages_as_prompt`) and sends multipart form data to `/process`; "system" messages are just a labelled paragraph. Prompt design must assume no real system role.
- `LLMResult.generated_response` is free text; on HTTP errors the adapter returns an error string in that field rather than raising (`multimodal_adapter.py` legacy path). `MultimodalExtractionClient` must detect that and raise `ExtractionUnavailable`.
- `memory/context_assembler.py::count_tokens` is offline by default (`MEMORY_TOKENIZER=estimate`); use it for chunk budgets so tests do not download tiktoken data.
- CI runs the whole backend suite; the legacy `memory` tests create a temp chroma store and take several seconds. Keep UM tests fast and network-free.
- `SimpleTestCase` forbids DB access; pure extraction tests use it, persistence tests use `TestCase`.

## Next steps

1. Day one: branch, write `services/extraction/types.py`, `schema.py`, `validation.py`, `chunking.py`, `prompts.py`, `client.py` (`FakeExtractionClient`), `service.py`, and `tests/fakes.py`.
2. Build the synthetic golden set under `tests/fixtures/extraction_golden/`; un-skip and pass the four unit S1.4 tests and security tests 9 and 10; open PR 1 with pasted output and the precision/recall/false-promotion numbers.
3. After M1's models and M3's `transition` merge: `persist_candidates`, `extract_import_job`, `MultimodalExtractionClient` (after V1), remaining S1.4 tests, security test 11, `tests/factories.py`.

## Added 2026-12-23

- The 18 December change requests are integrated (`00-shared/10-RETRIEVAL-PLAN.md`). My retrieval tasks are listed in `BRIEF.md` under "Added 2026-12-23". S1 work is unchanged.
- Next step after the three above:
4. Beside S1: R1 client hardening and R2 question set with the old-search baseline; add `FakeEmbed`, `FakePlanClient`, `FakeRerankClient`, `FakeGateway` to `tests/fakes.py`.
