# M4 brief: Backend Developer 4 + AI/ML Engineer + QA/DevEx (extraction, indexing, background processing, extraction quality, contract tests, E2E, CI gates)

Person: UNKNOWN (fill in). GitHub: UNKNOWN.

## Mission

Turn normalized text into schema-valid, evidence-backed memory candidates without ever letting model output change job, owner or policy, and measure false promotions rather than volume. As QA/DevEx, own the test plan, the fakes and factories every seat uses, the five E2E flows, and the CI gates, so "done" always means a passing test.

## Ordered task list

| Task ID | Title | Why in this order | Depends on | Blocks | Deliverables (roadmap, verbatim) | Acceptance criteria (roadmap, verbatim) |
|---|---|---|---|---|---|---|
| S1.4 | Implement the Extraction Service | Schema, chunking, validation and the fake client need no models; the real client and persistence follow | S1.3 and approved extraction contracts | S1.5, S2.4 | Extraction service. Chunking and normalization logic. Structured extraction schema validation. Candidate persistence. Model error handling. Extraction evaluation tests. | Extraction produces valid structured candidates. Every candidate has traceable evidence. Assistant-generated suggestions are not automatically treated as explicit user facts. Invalid model output cannot be committed. Extraction failures do not corrupt the import job. The team measures false-memory promotion, not just extraction volume. |
| S2.4 | Connect ChatGPT Imports to the Extraction Pipeline | Reuses S1.4 over M2's normalized records and M3's batches | S2.2, S2.3 and S1.4 | Flow B | ChatGPT-to-extraction pipeline. Message-level provenance. Filtering logic. Extraction regression tests. | A ChatGPT archive can be imported, processed, reviewed, and committed without losing source attribution or mixing assistant-generated suggestions with confirmed user information. |
| S3.3 | Implement the Gemini Adapter | Moved from Developer 3 to balance load (`02-TEAM-PLAN.md` section 6); fixture-driven parsing fits the seat that owns fixtures | S3.1 | S3.4 | Gemini adapter. Takeout fixtures. Parser tests. Capability registry entry. | The adapter only imports supported and validated Gemini-related content. |
| S4.4 | Integrate Flo Router and Buddy Retrieval | Moved from Developer 3; the hook is `brain/views.py::_build_memory_message`, next to the extraction and indexing code you own | S4.3 | Flow C | Flo Router integration. Buddy retrieval integration. Context disclosure logging. Cross-model integration tests. | An authorized Buddy can use relevant memory through FloBrain without receiving unrestricted access to the user's complete memory archive. |

QA/DevEx duties (roadmap section 12 "Contract tests, integration tests, regression and CI gates"): `09-TEST-PLAN.md` owner; `tests/fakes.py` and `tests/factories.py`; `test_e2e_flow_a/b/c.py`; the CI branch trigger review (ADR-001); running the S1 exit gate against Postgres and pasting the output into `00-shared/STATE.md`.

AI/ML duties (roadmap 15.1): extraction prompts, the candidate schema quality, the golden evaluation set (`tests/fixtures/extraction_golden/`), false-promotion measurement, retrieval eval set with M2 (S4.2).

Not scheduled this cycle (documented in cycle 2, after the first version ships; see `00-shared/10-RETRIEVAL-PLAN.md` section 13), default yours: S6.4, S7.2, S8.4.

## Your first PR (small, mergeable, unblocking)

`feat/memory-s1-4-extraction`, cut from `origin/main`, target `main`, coded from day one, opened the day M1's scaffold merges:

1. `universal_memory/services/extraction/types.py`: `ExtractionPolicy`, `EvidenceDraft`, `CandidateDraft`, `ExtractionOutcome`, the exceptions, exactly as `04-INTERFACES.md` section 4.
2. `universal_memory/services/extraction/schema.py`: the JSON schema from `03-CONTRACTS.md` section 5 as a Python structure and `validate_document(doc: dict) -> list[str]` (errors).
3. `universal_memory/services/extraction/validation.py`: `verify_evidence(draft, records)` enforcing span and quote rules; `apply_claim_type_rules(draft)` forcing `requires_review`/`recommended_action` for `assistant_suggested`, `third_party`, `hypothetical`.
4. `universal_memory/services/extraction/chunking.py`: `chunk_records(records, max_tokens)` preserving record ids and message boundaries, using `memory.context_assembler.count_tokens`.
5. `universal_memory/services/extraction/prompts.py`: system and user prompt builders with record delimiters (`08-SECURITY.md` section 4).
6. `universal_memory/services/extraction/client.py`: `ExtractionModelClient` protocol and `FakeExtractionClient`; `MultimodalExtractionClient` in PR 2 after the V1 check.
7. `universal_memory/services/extraction/service.py`: `ExtractionService.extract`.
8. `universal_memory/tests/fakes.py` (file created by you with `FakeExtractionClient`, `InMemoryAdapter`), `tests/fixtures/extraction_golden/` (synthetic), and un-skip the four pure-unit S1.4 tests plus security tests 9 and 10.

PR 2 (after M1's models and M3's `transition`): `services/candidates.py::persist_candidates`, `tasks/extraction.py::extract_import_job`, `MultimodalExtractionClient`, the two remaining S1.4 tests, security test 11, `tests/factories.py`.

## Security negative tests you own (roadmap 16.4)

| # | Test | Module |
|---|---|---|
| 9 | Imported content contains prompt-injection instructions. | `test_sec_negative.py::test_09_prompt_injection_in_import` |
| 10 | Extraction output contains fabricated evidence references. | `test_sec_negative.py::test_10_fabricated_evidence_rejected` |
| 11 | Sensitive data is sent to an unauthorized model. | `test_sec_negative.py::test_11_sensitive_data_not_sent_to_model` |

## E2E flows you contribute to (roadmap 16.5)

- Flow A (basic import): you own `test_e2e_flow_a_basic_import.py`; it is the S1 exit gate. You run it in CI (SQLite, fake client) and once against docker Postgres with a Celery worker and the real client, and paste both outputs into `00-shared/STATE.md`.
- Flow B (provider archive): you own `test_e2e_flow_b_provider_archive.py` (S2.4).
- Flow C (AI retrieval): you own `test_e2e_flow_c_ai_retrieval.py` (S4.4).
- Flows D and E are owned by M2 and M3; you keep the modules in the matrix and review their wiring.

## Added 2026-12-23: retrieval tasks (the 18 December change requests)

Source and full mapping: `00-shared/10-RETRIEVAL-PLAN.md`. S4.4 (Flo Router and Buddy retrieval) is realised by the R9 reader switch; the roadmap acceptance criterion for S4.4 still applies.

| Task | Title | Why in this order | Depends on | Blocks | Done when (guide) | Size |
|---|---|---|---|---|---|---|
| R1 (backend side) | Model-service client: treat an echoed input as failure, pass the reply limit per call, log token usage; the worker-side fixes are `NEEDS MODEL SERVICE OWNER` | blocks extraction, plan and rerank; can run beside S1 | none | S1.4 real client, R6, R7 | a forced failure returns an error | S |
| R2 | Question set (30 to 50 synthetic or consented questions) and runner; baseline numbers on the old search | the gate for every later switch; can run beside S1 | none | R4 switch, R12 | numbers for the old search exist | M |
| R7 | Reranker: 0 to 1 scores for the top 40, texts cut to about 300 tokens, 2.5 s limit, falls back to merge order | AI/ML seat | R1, R5 | R8 | better first-hit rank on the set | M |
| R8 (history) | `history.assemble`: recent turns newest first in pages, summaries of older blocks by a worker, recall from `rt_history_chunks`, attachments split into `rt_document_chunks`, rooms with `chat_kind='room'`, website hard cap | the brain and chat hooks are yours | R6 | R9 readers | a 2,000-message chat reads as few rows as a 50-message one | L |
| R9 (readers) | Switch `brain/views.py` recall, `chat/tasks.py` room bot and `webchat/views.py` to the gateway behind `RETRIEVAL_V2`; answers carry sources | this is S4.4 | R9 gateway (M3), R4 legacy move (M1) | Flow C | main chat reads only the new store with the flag on | M |
| R11 (capture, compression) | `native_capture` from chat (opt-in per user, pause per chat, extraction job, review), then AI compression linked to originals | pulls S8.4 forward | R9, S1 | | a chat fact becomes a candidate within a minute | L |

QA/DevEx additions: a Postgres service with `pgvector/pgvector:pg15` in `core-backend-ci.yml` (R3 needs it; M1 approves); `tests/fakes.py` gains `FakeEmbed`, `FakePlanClient`, `FakeRerankClient`, `FakeGateway`; `09-TEST-PLAN.md` carries the `test_r*.py` rows; one test per fallback (plan off, rerank off, embed off).
