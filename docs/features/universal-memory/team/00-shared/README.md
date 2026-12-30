# Universal Memory backend: team pack

This folder is the working agreement for the four engineers building FloBrain Universal Memory in `flobrain-core/backend/`. It was generated on 2026-12-14 from the roadmap PDF "FLOBRAIN UNIVERSAL MEMORY, Backend Implementation Roadmap and Task Breakdown, v1.0" (61 pages) and from the repository as it stood at commit `49d92b0c` on `main`.

Every repository claim in this pack cites a file path. Every roadmap claim cites a task ID (S1.1, S2.3, ...). Anything that could not be checked is prefixed `VERIFY:`. Anything that is not in the roadmap, the repository or a companion file is labelled `PROPOSED`.

## Status of the engineering package

The roadmap (S0.2, page 6) says it is derived from six companion files. None of them were available when this pack was written:

| File | Status in this pack |
|---|---|
| FloBrain_Universal_Memory_PRD_v1.2 | NOT AVAILABLE |
| FloBrain_Memory_OpenAPI.yaml | NOT AVAILABLE |
| FloBrain_Memory_Reference_Schema.sql | NOT AVAILABLE |
| Provider_Capability_Registry.json | NOT AVAILABLE |
| FloBrain_Memory_Backlog.json | NOT AVAILABLE |
| FloBrain_Memory_Test_Catalog.json | NOT AVAILABLE |

Consequence: `03-CONTRACTS.md` was derived from the roadmap text plus the existing code and was approved by the lead on 2026-12-14 (S0.2), together with all twelve ADRs in `07-DECISIONS-NEEDED.md`. It is binding for implementation. If any companion file arrives, it wins; the lead records the diff in `07-DECISIONS-NEEDED.md` and announces it.

## Change requests of 18 December

A second set of documents arrived on 18 December (`docs/features/universal-memory/changes-2026-12-18/`): 52 changes and an implementation guide. They were integrated on 2026-12-23 as `10-RETRIEVAL-PLAN.md`, ADR-013 to ADR-022, new contract sections, new test skeletons (`test_r*.py`) and additions to every seat pack. The S1 core is unchanged; the order after S1 is now retrieval (R1 to R9), then knowledge and capture (R10, R11), then imports (S2, S3), then Chroma removal (R12).

## Reading order

Day one, in this order, for everyone:

1. `00-shared/README.md` (this file)
2. `00-shared/01-REPO-MAP.md`: what already exists and what we reuse
3. `00-shared/02-TEAM-PLAN.md`: who owns which task, milestones, the S1 exit gate
4. `00-shared/03-CONTRACTS.md`: routes, models, job states, candidate schema
5. `00-shared/04-INTERFACES.md`: the Python seams between seats and how to stub them
6. `00-shared/05-CONVENTIONS.md`: branches, PRs, migrations, test commands, CI
7. `00-shared/06-ENV-SETUP.md`: clone to green tests
8. `00-shared/07-DECISIONS-NEEDED.md`: open ADRs, who decides, by when
9. `00-shared/08-SECURITY.md`: threat model and the 15 mandatory negative tests
10. `00-shared/09-TEST-PLAN.md`: traceability matrix and the skeleton rule
11. `00-shared/10-RETRIEVAL-PLAN.md`: the 18 December change requests (pgvector, gateway, orchestrator, data classes, OKF) mapped to tasks R0 to R12 and owners
12. Your own seat folder, all six files, ending with `KICKOFF-PROMPT.md`

Then paste your seat's `KICKOFF-PROMPT.md` into Claude Code at the repository root.

## Folder layout

```
docs/features/universal-memory/team/
  00-shared/                 shared pack (this folder)
  m1-lead-models/            M1: Backend Technical Lead + Developer 1
  m2-auth-security/          M2: Developer 2 + Security/Privacy
  m3-import-api/             M3: Developer 3
  m4-extraction-qa/          M4: Developer 4 + AI/ML + QA/DevEx
```

Test skeletons live in the backend, not here: `flobrain-core/backend/universal_memory/tests/` (see `09-TEST-PLAN.md`).

## Daily protocol

1. Start of session: read your seat `STATE.md`, then `00-shared/STATE.md`. Do not open code before that.
2. Pull the integration branch and rebase your task branch on it (`05-CONVENTIONS.md`, section "Integration cadence").
3. Work in small vertical slices with tests. Run the exact test commands in `05-CONVENTIONS.md`. Never claim a step is done without pasting the test output.
4. Before you stop, or when the conversation grows long enough that compaction is likely: update your seat `STATE.md` first. Decisions, gotchas and test results live in files, never only in the conversation.
5. Commit `STATE.md` with the code it describes. A decision that affects another seat goes to `07-DECISIONS-NEEDED.md` or `00-shared/STATE.md` in the same commit.
6. Whoever merges to the integration branch updates `00-shared/STATE.md` (status column, interfaces landed).
7. Blocked for more than half a day: write it in `STATE.md` under "Open questions / blocked on", then raise it with the lead. Do not work around a contract silently.

## Shared `CLAUDE.md`

`00-shared/CLAUDE.md` is a drop-in for `flobrain-core/backend/CLAUDE.md`. The backend has no `CLAUDE.md` today (only `flobrain-website/CLAUDE.md` exists). M1 lands it in the first scaffold PR so every seat's Claude loads the same harness.

## Who to ask

| Topic | Seat |
|---|---|
| Models, migrations, contracts, module boundaries, merges | M1 |
| Authorization, scopes, org membership, adapters, privacy | M2 |
| Import jobs, candidate review, state machine, gateway | M3 |
| Extraction, candidate persistence, fixtures, test plan, E2E, CI gates | M4 |
| Storage buckets, workers, secrets, deployment | NEEDS DEVOPS (not a seat) |
