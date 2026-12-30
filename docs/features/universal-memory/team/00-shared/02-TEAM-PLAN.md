# 02 Team plan

Scope: **S0 to S4** this cycle, S5 to S8 documented without dates (ADR-009, decided 2026-12-14). **Extended 2026-12-23** by the 18 December change requests: S4 is realised through tasks R1 to R9, and R10 to R12 follow, then S2 and S3 (ADR-016). The R-tasks, their owners and milestones M6 to M10 are in `10-RETRIEVAL-PLAN.md`; this file keeps the S-tasks.

Day one is **2026-12-15**. Dates below were accepted by the lead on 2026-12-14.

## 1. Seats

| Seat | Person | Roadmap roles absorbed (roadmap section 12) |
|---|---|---|
| M1 | UNKNOWN (fill in) | Backend Technical Lead + Backend Developer 1: models, storage, schema, lifecycle, contracts, integration decisions, code review |
| M2 | UNKNOWN (fill in) | Backend Developer 2 + Security/Privacy Engineer: authorization, security, provider adapters, privacy |
| M3 | UNKNOWN (fill in) | Backend Developer 3: import jobs, APIs, candidate review, MCP (S6, later) |
| M4 | UNKNOWN (fill in) | Backend Developer 4 + AI/ML Engineer + QA/DevEx: extraction, indexing, background processing, extraction quality, contract tests, E2E flows, CI gates |

DevOps/Infrastructure (storage, workers, secrets, deployment) is not a seat. Tasks that need it are marked `NEEDS DEVOPS`.

Two assignments differ from the roadmap's "Responsible" line; both are explained in section 6 (load check):

- S3.3 Gemini adapter: roadmap says Developer 3; here M4.
- S4.4 Flo Router integration: roadmap says Developer 3; here M4.

## 2. Ownership matrix

Sizes: S under 2 days, M 2 to 5 days, L over 5 days, for one person with Claude Code.

| Task ID | Title | Owner | Pairs with | Stage | Depends on | Blocks | Primary module(s) | Size |
|---|---|---|---|---|---|---|---|---|
| S0.1 | Inspect the existing Django backend | M1 | all | S0 | none | S1.1 | `00-shared/01-REPO-MAP.md` (done in this pack; M1 ratifies) | S |
| S0.2 | Review and pin memory contracts | M1 | M3 (API) | S0 | S0.1 | every first merge | `00-shared/03-CONTRACTS.md`, `04-INTERFACES.md` | M |
| S0.3 | Establish module boundaries | M1 | all | S0 | S0.1 | S1.1 | `00-shared/04-INTERFACES.md` section 1, each `FILES-I-OWN.md` | S |
| S1.1 | Memory database models | M1 | M2 (space/owner fields) | S1 | S0.1, S0.2, S0.3 | S1.2, S1.3, S1.4, S1.5, S1.6 | `universal_memory/models/`, `migrations/`, `admin.py`, `services/domain.py` | L |
| S1.2 | Personal and organization authorization | M2 | M1 | S1 | S1.1 | S1.3, S1.5, S1.6, S4.1 | `services/authz.py`, `api/scope.py`, `api/permissions.py` | M |
| S1.3 | Import API and job lifecycle | M3 | M4 (task payload) | S1 | S1.1, S1.2 | S1.4, S1.5, S2.1, S2.3 | `api/views/imports.py`, `services/ingestion.py`, `services/jobs.py`, `tasks/imports.py` | L |
| S1.4 | Extraction service | M4 | M3 | S1 | S1.3, extraction contract (`03-CONTRACTS.md` section 5) | S1.5, S2.4 | `services/extraction/`, `services/candidates.py`, `tasks/extraction.py` | L |
| S1.5 | Candidate review and approval | M3 | M1 (domain commit) | S1 | S1.1, S1.3, S1.4 | S1.6, S1 exit gate | `api/views/candidates.py`, `services/review.py` | M |
| S1.6 | Basic retrieval and export | M2 | M3 (export endpoint) | S1 | S1.1, S1.2, S1.5 | S1 exit gate | `api/views/memories.py`, `api/views/search.py`, `api/views/export.py`, `services/queries.py`, `services/export.py` | M |
| S2.1 | Secure archive upload and quarantine | M1 | M2 | S2 | S1.3 | S2.2, S2.3 | `api/views/uploads.py`, `services/storage/` | M |
| S2.2 | ChatGPT import adapter | M2 | M1 (S3.1 interface) | S2 | S2.1 (runtime), `BaseMemoryAdapter` DRAFT (day one) | S2.3, S2.4 | `adapters/chatgpt.py`, `adapters/fixtures/chatgpt/` | M |
| S2.3 | Resumable batch processing | M3 | M2 | S2 | S2.2, Celery | S2.4 | `tasks/batches.py`, `services/batches.py` | M |
| S2.4 | ChatGPT imports to extraction | M4 | M3 | S2 | S2.2, S2.3, S1.4 | Flow B | `services/pipeline.py`, `services/extraction/filters.py` | M |
| S3.1 | Reusable provider adapter interface | M1 | M2 | S3 | S2.2 | S3.2, S3.3, S3.4 | `adapters/base.py`, `adapters/registry.py` | S |
| S3.2 | Claude adapter | M2 | M1 | S3 | S3.1 | S3.4 | `adapters/claude.py`, `adapters/fixtures/claude/` | M |
| S3.3 | Gemini adapter | M4 | M2 | S3 | S3.1 | S3.4 | `adapters/gemini.py`, `adapters/fixtures/gemini/` | M |
| S3.4 | Provider capability registry | M1 | M4 (fixture validation) | S3 | S3.1 | frontend | `adapters/registry.py`, `api/views/providers.py` | S |
| S4.1 | Memory retrieval service | M1 | M2 | S4 | S1.1, S1.2 | S4.2, S4.3 | `services/retrieval.py` | M |
| S4.2 | Semantic memory search | M2 | M4 (eval set) | S4 | S4.1 | S4.3 | `services/semantic.py`, `tasks/indexing.py` | M |
| S4.3 | Context Gateway | M3 | M1 | S4 | S4.1 | S4.4 | `services/gateway.py` | M |
| S4.4 | Flo Router and Buddy retrieval | M4 | M3, brain owner | S4 | S4.3 | Flow C | `brain/views.py` hook, `services/gateway.py` client | M |

Documented, not scheduled: S5.1 to S5.5, S6.1 to S6.4, S7.1 to S7.5, S8.1 to S8.4. Default owners follow roadmap section 12 mapped onto seats (M1: S5.1, S5.4, S6.1, S7.3, S8.1; M2: S5.2, S5.5, S6.2, S7.4, S8.2; M3: S5.3, S5.4, S6.3, S7.5, S8.3; M4: S6.4, S7.2, S8.4; M1+M2: S7.1).

## 3. Dependency graph

```mermaid
flowchart TD
  S02[S0.2 contracts pinned<br/>M1] --> S11[S1.1 models<br/>M1]
  S02 --> S12stub[S1.2 authz against stubs<br/>M2]
  S02 --> S13stub[S1.3 import API against stubs<br/>M3]
  S02 --> S14stub[S1.4 extraction against fakes<br/>M4]
  S11 --> S12[S1.2 authz on real models<br/>M2]
  S11 --> S13[S1.3 jobs on real models<br/>M3]
  S11 --> S14[S1.4 candidate persistence<br/>M4]
  S12 --> S13
  S13 --> S14
  S14 --> S15[S1.5 review and approval<br/>M3]
  S12 --> S16[S1.6 list, search, export<br/>M2]
  S15 --> S16
  S16 --> GATE[S1 exit gate E2E<br/>M4 runs, all fix]
  S13 --> S21[S2.1 upload and quarantine<br/>M1]
  S21 --> S22[S2.2 ChatGPT adapter<br/>M2]
  S22 --> S23[S2.3 batch processing<br/>M3]
  S23 --> S24[S2.4 pipeline connection<br/>M4]
  S14 --> S24
  S22 --> S31[S3.1 adapter interface<br/>M1]
  S31 --> S32[S3.2 Claude<br/>M2]
  S31 --> S33[S3.3 Gemini<br/>M4]
  S31 --> S34[S3.4 capability registry<br/>M1]
  S11 --> S41[S4.1 retrieval service<br/>M1]
  S12 --> S41
  S41 --> S42[S4.2 semantic search<br/>M2]
  S41 --> S43[S4.3 context gateway<br/>M3]
  S43 --> S44[S4.4 Flo Router hook<br/>M4]
```

## 4. How four seats work in parallel during S1

The roadmap's S1 chain is sequential (S1.1 to S1.6). Parallelism comes from the pinned contracts in `03-CONTRACTS.md` and the stubs in `04-INTERFACES.md`. Concretely, on day one, before M1's models are merged:

| Seat | Day one work (no models merged yet) | Switches to real models when |
|---|---|---|
| M1 | PR 1: app scaffold (`universal_memory/apps.py`, empty `urls.py`, `INSTALLED_APPS`, `path("api/v2/", ...)`, `CLAUDE.md`). PR 2: models and migration 0001 exactly as `03-CONTRACTS.md` section 3. | n/a |
| M2 | `services/authz.py`: `AuthContext` dataclass, `resolve_personal_space(user)`, `resolve_org_space(user, org_id)`, `require_scope(ctx, action)` against a `SpaceRepository` protocol with an in-memory fake (`tests/fakes.py`). Tests prove cross-user and cross-org denials with fake users and fake teams. `api/scope.py` resolves `/me/` vs `/orgs/<org_id>/` URL kwargs into `AuthContext`. | M1 PR 2 merges: replace the fake repository with ORM queries, keep the tests. |
| M3 | `services/jobs.py`: the state machine from `03-CONTRACTS.md` section 4 as pure functions over a `JobState` dataclass (`transition(job, to_state, actor) -> JobState` raising `InvalidTransition`). `api/views/imports.py` request validation serializers and the `Idempotency-Key` handling with an in-memory job store. Tests for every allowed and forbidden transition. | M1 PR 2 merges: persist `ImportJob`, dispatch `universal_memory.tasks.process_import_job`. |
| M4 | `services/extraction/schema.py` (candidate JSON schema and validator from `03-CONTRACTS.md` section 5), `chunking.py`, `prompts.py`, `client.py` with `FakeExtractionClient`, and `ExtractionService.extract(normalized_input, policy) -> list[CandidateDraft]` with evidence span verification. `tests/fakes.py`, `tests/factories.py`. Golden fixture: three paragraphs with one explicit fact, one assistant suggestion, one third-party quote. | M1 PR 2 merges: `services/candidates.py` persists drafts to `MemoryCandidate`. |

Rule: a consumer never blocks on a provider. It codes to the signature in `04-INTERFACES.md`, tests against the stub, and swaps in the real implementation in a follow-up PR.

## 5. Milestones and gates

| # | Milestone | Gate (what must be true) | Proposed date | Owner |
|---|---|---|---|---|
| M0 | Pack ratified | Lead has answered ADR-001 to ADR-009 in `07-DECISIONS-NEEDED.md`; integration branch exists | 2026-12-15 | M1 |
| M1 | Scaffold merged | `universal_memory` in `INSTALLED_APPS`, `api/v2/` include, `CLAUDE.md`, test skeletons run and skip in CI | 2026-12-16 | M1 |
| M2 | Models merged | S1.1 PR merged; migration 0001 applies on SQLite and Postgres; `makemigrations --check` clean; model tests green | 2026-12-18 | M1 |
| M3 | Authz and jobs on real models | S1.2 and S1.3 PRs merged; `POST /api/v2/me/memory/imports/` returns a job id; cross-user job read is 404 | 2026-12-22 | M2, M3 |
| M4 | Paste-to-memory slice green | S1.4 and S1.5 merged; Flow A test (`tests/test_e2e_flow_a_basic_import.py`) passes with `FakeExtractionClient` | 2026-12-30 | M4, M3 |
| M5 | S1 exit gate | S1.6 merged; the exit gate flow below passes against a real Postgres and Celery worker, not only SQLite | 2027-01-08 (holiday week between; lead to confirm) | M4 runs, all seats fix |
| M6 to M10 | Replaced on 2026-12-23: see `10-RETRIEVAL-PLAN.md` section 5 (retrieval baseline 22 Jan, smart retrieval 5 Feb, knowledge and capture 19 Feb, imports 12 Mar, Chroma removal) | | |
| (old) M6 | ChatGPT archive slice (S2) | Flow B passes with a real fixture archive through quarantine, adapter, batches, extraction, review | +2 weeks after M5 | M1, M2, M3, M4 |
| M7 | Adapters and registry (S3) | Claude and Gemini fixtures parse; `GET /api/v2/memory/providers/` reflects registry | +1 week after M6 | M1, M2, M4 |
| M8 | Retrieval inside FloBrain (S4) | Flow C passes: Buddy request through gateway, disclosure event recorded | +2 weeks after M7 | M1, M2, M3, M4 |

### S1 exit gate flow (roadmap page 19 to 20, verbatim)

> S1 exit gate: A real end-to-end test must demonstrate:
>
> Submit text
> ↓
> Create import job
> ↓
> Extract candidates
> ↓
> Review candidates
> ↓
> Approve memory
> ↓
> Store canonical record
> ↓
> Retrieve memory
> ↓
> Export memory
>
> This complete flow must work against the real backend and database.

Interpretation for M5: the test module `universal_memory/tests/test_e2e_flow_a_basic_import.py` runs green in CI on SQLite with the fake extraction client, and the same flow is executed once by M4 against the docker-compose stack (Postgres, Redis, a Celery worker) with the real extraction client, with the output pasted into `00-shared/STATE.md`. Both are required.

## 6. Load check (14 December; the 23 December load is in `10-RETRIEVAL-PLAN.md` section 12)

Counting only S0 to S4 and weighting S=1, M=2, L=4:

| Seat | Tasks | Weight | Notes |
|---|---|---|---|
| M1 | S0.1, S0.2, S0.3, S1.1, S2.1, S3.1, S3.4, S4.1 | 1+2+1+4+2+1+1+2 = 14 | Plus code review of every migration and every shared-file PR. Front-loaded: S0 and S1.1 are the critical path for the first week. |
| M2 | S1.2, S1.6, S2.2, S3.2, S4.2 | 2+2+2+2+2 = 10 | Plus security review for auth/permission PRs (roadmap 15.4). |
| M3 | S1.3, S1.5, S2.3, S4.3 | 4+2+2+2 = 10 | Two of these are on the S1 critical path. |
| M4 | S1.4, S2.4, S3.3, S4.4 | 4+2+2+2 = 10 | Plus QA/DevEx: owns `09-TEST-PLAN.md`, E2E flows A to E, CI gate changes, and the extraction eval set. |

Rebalancing applied:

- S3.3 Gemini moved from M3 to M4. Reason: M3 carried S1.3 (L), S1.5, S2.3, S4.3 and S4.4 under the roadmap mapping (weight 14) while M4 had two tasks. Gemini parsing is fixture-driven work that fits the seat that owns fixtures and the eval set.
- S4.4 moved from M3 to M4. Reason: the hook is in `brain/views.py`, next to the extraction and indexing code M4 owns, and M4 owns Flow C in the test plan.

Residual risk: M1 is the critical path in week one. Mitigation: M1 does nothing in week one except the scaffold PR, the models PR and ADR answers. If M1 is pulled away, M2 takes S1.1 models with M1 reviewing.

## 7. Integration cadence

- Integration target: `main` directly, trunk-based (ADR-001, decided 2026-12-14; the repo merges to `main`, not `development`, see `01-REPO-MAP.md` section 8). The feature is dark behind `UM_ENABLED=False` until the S1 exit gate (ADR-010).
- Task branches: `feat/memory-<task-id>-<short-desc>`, for example `feat/memory-s1-1-core-models`, cut from `origin/main`. PRs target `main`.
- Rebase: every morning, and before opening a PR: `git fetch origin && git rebase origin/main`.
- Who merges: the PR author merges after one approval and green CI, except shared files (`05-CONVENTIONS.md` section 6) which need two approvals including M1.
- Blocks a merge: red CI, a migration not approved by M1, a change to a pinned contract without an ADR entry, a test skeleton un-skipped by a seat that does not own it, a PR body without pasted test output.
- Pack files: every seat starts from the same extracted bundle (`docs/features/universal-memory/` and `flobrain-core/backend/universal_memory/`) on a branch cut from `origin/main`. They reach `main` with the first merged PR (expected M1's scaffold). Identical files merge cleanly; `00-shared/*` is edited only by M1, so it never conflicts; each seat edits only its own `STATE.md`.
- Daily: 10-minute sync, each seat reads its `STATE.md` "Next steps" aloud. Blockers go to `07-DECISIONS-NEEDED.md` the same day.
