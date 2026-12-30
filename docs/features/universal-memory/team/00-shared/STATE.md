# Team STATE (living)

Updated by whoever merges to `main`. Last update: 2026-12-31 (S0 scaffold and S1.1 merged as PR #419 on 2026-12-30).

## Decisions log (one line each; detail in 07-DECISIONS-NEEDED.md)

| Date | ADR | Decision | By |
|---|---|---|---|
| 2026-12-14 | ADR-001 | DECIDED: trunk-based, branch from `origin/main`, PRs to `main`, dark behind `UM_ENABLED` | lead |
| 2026-12-14 | ADR-002 | DECIDED: new app `universal_memory` beside legacy `memory/` | lead |
| 2026-12-14 | ADR-003 | DECIDED: wrap multimodal adapter behind `ExtractionModelClient`; fake in tests; V1 check by M4 | lead |
| 2026-12-14 | ADR-004 | DECIDED: `teams.Team` is the organization; role to scope mapping per 03-CONTRACTS section 2 | lead |
| 2026-12-14 | ADR-005 | DECIDED: chromadb, separate collection `flobrain_um_memory_v1` (S4) | lead |
| 2026-12-14 | ADR-006 | DECIDED: `Idempotency-Key` header, unique per user; 200 replay, 409 conflict | lead |
| 2026-12-14 | ADR-007 | DECIDED: raw text and archives not retained after terminal state | lead |
| 2026-12-14 | ADR-008 | DECIDED: `{detail, code, errors?}` envelope | lead |
| 2026-12-14 | ADR-009 | DECIDED: S0 to S4 this cycle; exit gate 2027-01-08 | lead |
| 2026-12-14 | ADR-010 | DECIDED: `UM_ENABLED` flag, default off | lead |
| 2026-12-14 | ADR-011 | DECIDED: `PROTECT` on `MemorySpace.owner_team` | lead |
| 2026-12-14 | ADR-012 | DECIDED: manual creation = manual job + explicit candidate + same-transaction approval | lead |
| 2026-12-14 | S0.2 | `03-CONTRACTS.md` APPROVED, provisional on companion files | lead |
| 2026-12-23 | ADR-013 to 018 | DECIDED: one app with `retrieval/` subpackage; pgvector replaces Chroma (ADR-005 superseded); one read path + legacy move + retirement; retrieval before imports; data classes D0 to D3 with buddy ceilings and opt-in; chat capture right after S1 gate | lead |
| 2026-12-23 | ADR-019 to 022 | OPEN: embeddings location (model service owner), OKF repo and content owner, room space, plan caps and D3 | outside the team |
| 2026-12-25 | cycle 2 | DECIDED: ship the first version, then write the S5 to S8 pack (10-RETRIEVAL-PLAN.md section 13); no S5 to S8 code before that | lead |
| 2026-12-28 | S1.1 | Scaffold and models ship in one PR, over the 400-line limit | lead |
| 2026-12-28 | ADR-008, ADR-010 | Notes added: difference from `api_errors.py`; API tests use `urls_testing.py`, not `override_settings(UM_ENABLED=True)` | M1 |
| 2026-12-28 | ADR-023 | PROPOSED: hand a team over when its creator deletes their account | M1, needs M2 and the `users/` owner |
| 2026-12-30 | ADR-024 | DECIDED: categories the user defines ("spaces"), seven starters, one vector index | team update |

## Milestones

| # | Milestone | Proposed date | Status | Evidence (PR, test output) |
|---|---|---|---|---|
| M0 | Pack ratified, ADRs 1 to 12 decided, bundles sent | 2026-12-14 | done | this file, 07-DECISIONS-NEEDED.md |
| M1 | Scaffold merged (`INSTALLED_APPS`, `api/v2/` include, `CLAUDE.md`, skeletons skip in CI) | 2026-12-16 | done 2026-12-30 | PR #419 |
| M2 | Models merged (S1.1) | 2026-12-18 | done 2026-12-30 | PR #419 |
| M3 | Authz and jobs on real models (S1.2, S1.3) | 2026-12-22 | pending | |
| M4 | Paste-to-memory slice green (S1.4, S1.5, Flow A with fake client) | 2026-12-30 | pending | |
| M5 | S1 exit gate (S1.6; Flow A against Postgres and a worker) | 2027-01-08 | pending | |
| M6 | Retrieval baseline (R3, R4, R5, R9 core, R2 numbers, R1 landed or dated) | 2027-01-22 | pending | |
| M7 | Smart retrieval (R6, R7, R8; room and website readers; question-set gates; 12 access tests) | 2027-02-05 | pending | |
| M8 | Knowledge and capture (R10, R11) | 2027-02-19 | pending | |
| M9 | Imports (S2, S3) | 2027-03-12 | pending | |
| M10 | Chroma removal (R12) | flag on + 2 weeks | pending | |
| M11 | First version called done by the lead; second pack for S5 to S8 written (10-RETRIEVAL-PLAN.md section 13) | after M10 | pending | |

## Ownership matrix with status

Status values: `not started`, `in progress`, `in review`, `merged`, `blocked`.

| Task ID | Title | Owner | Status | Branch / PR |
|---|---|---|---|---|
| S0.1 | Inspect the existing Django backend | M1 | done in pack, awaiting M1 ratification | |
| S0.2 | Review and pin memory contracts | M1 | done (APPROVED, provisional on companion files) | |
| S0.3 | Establish module boundaries | M1 | done (04-INTERFACES.md section 1, FILES-I-OWN.md files) | |
| S1.1 | Memory database models | M1 | merged | PR #419 |
| S1.2 | Personal and organization authorization | M2 | not started | `feat/memory-s1-2-authz` |
| S1.3 | Import API and job lifecycle | M3 | not started | `feat/memory-s1-3-import-jobs` |
| S1.4 | Extraction service | M4 | not started | `feat/memory-s1-4-extraction` |
| S1.5 | Candidate review and approval | M3 | not started | `feat/memory-s1-5-candidate-review` |
| S1.6 | Basic retrieval and export | M2 | not started | `feat/memory-s1-6-retrieval-export` |
| S2.1 | Secure archive upload and quarantine | M1 | not started | |
| S2.2 | ChatGPT import adapter | M2 | not started | |
| S2.3 | Resumable batch processing | M3 | not started | |
| S2.4 | ChatGPT imports to extraction | M4 | not started | |
| S3.1 | Reusable provider adapter interface | M1 | not started (DRAFT pinned in 04-INTERFACES.md) | |
| S3.2 | Claude adapter | M2 | not started | |
| S3.3 | Gemini adapter | M4 | not started | |
| S3.4 | Provider capability registry | M1 | not started | |
| S4.1 | Memory retrieval service | M1 | not started | |
| S4.2 | Semantic memory search | M2 | not started | |
| S4.3 | Context Gateway | M3 | not started | |
| S4.4 | Flo Router and Buddy retrieval | M4 | not started | |
| R0 | Decisions recorded and countersigned | M1 | in progress (ADR-013 to 018 decided; countersignature pending) | |
| R1 | Model service fixes (worker) + client adaptation | model service owner; M4 | not started, `NEEDS MODEL SERVICE OWNER` | |
| R2 | Question set and runner | M4 | not started | |
| R3 | pgvector, embed(), rt_* tables | M1 | in progress: `embed()` only; the tables wait, `NEEDS DEVOPS` | |
| R4 | Memories index + legacy move | M2, M1 | not started | |
| R5 | Hybrid search + RRF | M2 | not started | |
| R6 | Router + multi-query | M3 | not started | |
| R7 | Reranker | M4 | not started | |
| R8 | Orchestrator, budget (M3); history (M4) | M3, M4 | not started | |
| R9 | Access scope, gateway, readers, 12 tests | M2, M3, M4 | not started | |
| R10 | OKF ingest | M1 | blocked on ADR-020 | |
| R11 | Capture, compression, proposals, delete every copy | M4, M3, M2 | not started | |
| R12 | Remove Chroma and dead code, retire old app | M1 | not started | |

## Interfaces landed

| Interface (04-INTERFACES.md section) | Provider seat | Merged | PR |
|---|---|---|---|
| 2. `MemoryDomainService`, `record_event` | M1 | no | |
| 3. `AuthContext`, `resolve_*`, `require_scope`, scoped querysets, `UMContextMixin` | M2 | no | |
| 4. `ExtractionService.extract`, `extract_import_job` task, `ExtractionModelClient` | M4 | no | |
| 5. `persist_candidates` | M4 | no | |
| 6. `BaseMemoryAdapter`, `NormalizedRecord`, registry | M1 (interface), M2/M4 (adapters) | no | |
| 7. `build_export` | M2 | no | |
| 8. `RetrievalService` (S4) | M1 | no | |
| 9. `tests/fakes.py`, `tests/factories.py` | M4 | no | |
| 8 (revised). `AuthContext` extension, `embed`, `search.run/rrf`, `router.plan`, `rerank.order`, `budget.ceiling`, `history.assemble`, `build_context`, `ContextGateway` | M2, M1, M2, M3, M4, M3, M4, M3, M3 | no | |

## Last green run (whole suite or `universal_memory`)

- Date: 2026-12-14, pack generator, Windows, Python 3.12.10 venv with `requirements.txt` installed, env `DB_ENGINE=sqlite DEBUG=False CHANNEL_LAYER=inmemory MONGO_HOST=10.255.255.1 MULTIMODAL_SERVICE_URL=http://10.255.255.1:9 MEMORY_AUTO_CAPTURE=False MEMORY_TOKENIZER=estimate`.
- `python manage.py check` → `System check identified no issues (0 silenced).`
- `python manage.py makemigrations --check --dry-run` → `No changes detected`
- `python manage.py test universal_memory -v 2 --noinput` → `Ran 128 tests in 0.119s  OK (skipped=127)` (2026-12-23 run after adding the R-task skeletons; the 2026-12-14 run was `Ran 78 tests  OK (skipped=77)`) (one real test: `test_skeleton_health.py`, passing).
- Whole backend suite (`python manage.py test --noinput`): not run by the generator; each seat runs it once in `06-ENV-SETUP.md` step 5 and records the result in their own `STATE.md`.

## Blockers

| Since | Seat | Blocked on | Owner of the answer |
|---|---|---|---|
| 2026-12-14 | M4 | V1: strict-JSON check of the multimodal worker before the real client PR | M4 |
| 2026-12-14 | M1 | V5 quarantine and file storage | NEEDS DEVOPS |
| 2026-12-23 | M1 | pgvector image and extension in dev, CI, staging, production (ADR-014) | NEEDS DEVOPS |
| 2026-12-23 | M4 | model service: errors as errors, reply limit parameter, token usage, plan/rerank/summarise capabilities (R1) | NEEDS MODEL SERVICE OWNER |
| 2026-12-23 | M3 | buddy call tokens, manifests, ceilings for the gateway HTTP path | NEEDS BUDDY PLATFORM OWNER |
| 2026-12-23 | M1 | OKF repo location and content owner (ADR-020) | platform owner |
| 2026-12-28 | M1 | ADR-023, account deletion with team memories; blocks turning on `UM_ENABLED` | M1, M2, `users/` owner |
| 2026-12-30 | all | ADR-024: which seat builds the endpoints for categories ("spaces") and for moving a memory | lead |

## Skeleton run 2026-12-23 (after the R-task skeletons)

```
Ran 128 tests in 0.119s

OK (skipped=127)
```

37 modules: 23 S-task modules, 12 R-task modules (`test_r1` to `test_r12`), `test_sec_negative.py`, 5 E2E flows, `test_skeleton_health.py`.

## Day-one skeleton run (2026-12-14, tail of the output)

```
test_gemini_only_supported_content (universal_memory.tests.test_s3_3_gemini_adapter.S33GeminiAdapterTests.test_gemini_only_supported_content)
S3.3: The adapter only imports supported and validated Gemini-related content. ... skipped 'S3.3 not implemented'
test_skeleton_modules_are_discoverable (universal_memory.tests.test_skeleton_health.SkeletonHealthTests.test_skeleton_modules_are_discoverable)
Every test module in this package imports and is named test_*.py (05-CONVENTIONS.md section 5). ... ok

----------------------------------------------------------------------
Ran 78 tests in 0.109s

OK (skipped=77)
Destroying test database for alias 'default' ('file:memorydb_default?mode=memory&cache=shared')...
```

Skip reasons by stage: S1.x 29, S2.x 14, S3.x 4, S4.x 8, security 15 (two of them S6/S8), E2E 5 (two of them S6/S7), plus 2 contract rows. Progress is measured by this number falling.
