# M3 handoff: Backend Developer 3

To: M3 (name to be filled in by the lead). From: the lead (M1). Date: 2026-12-14, revised 2026-12-23.

## Cover note

We are building FloBrain Universal Memory in the Django backend (`flobrain-core/backend/`), four of us in parallel, each with Claude Code. This document is everything you need to start and to keep going without waiting on anyone: what you own, what to read in which order, how to set up, the exact prompt to paste into Claude Code, and the loop you follow until your tasks are done. The full pack is in the bundle under `docs/features/universal-memory/team/`; this file only points you into it.

On 18 December a second set of documents arrived (52 change requests and an implementation guide: pgvector instead of ChromaDB, one Context Gateway for every reader, an orchestrator that sets limits per question, hybrid multi-query search with a reranker, data classes and buddy ceilings, company knowledge files). They were integrated into the pack on 23 December as `00-shared/10-RETRIEVAL-PLAN.md`, tasks R0 to R12. The S1 core is unchanged; after S1 comes retrieval, then knowledge and capture, then archive imports.

Nothing of Universal Memory exists yet in the code. Do not let the agent describe anything as implemented until a test proves it.

## What you own

You own the intake half of the pipeline: the import API (`POST {prefix}/imports/`, status, retry, cancel), the server-validated job state machine with its eleven states, idempotency keys, Celery dispatch, and then the candidate review and approval API with per-candidate outcomes and the six counts (S1.5). Since 23 December also the router and multi-query (R6), the orchestrator and budget (R8), the Context Gateway in-process and over HTTP (R9), and buddy proposals (R11). Later: resumable batch processing for large archives (S2.3).

Your tasks, in order: **S1.3, S1.5, R6, R8 (orchestrator, budget), R9 (gateway), R11 (proposals), S2.3 (plus the manual-creation endpoint and the export route wiring in S1.6)**. The full tables with deliverables and acceptance criteria, quoted word for word, are in `m3-import-api/BRIEF.md` (roadmap tasks and, under "Added 2026-12-23", the retrieval tasks).

Your first PR: `feat/memory-s1-3-import-jobs`: the state machine as pure functions with the full transition table from `03-CONTRACTS.md` section 4, the import serializers with their caps, paste normalization, and the table-driven `test_invalid_transition_rejected` un-skipped. Second PR after M1's models and M2's context: the views, `Idempotency-Key` handling, the `process_import_job` task, the remaining S1.3 tests and security tests 3 and 14.

You need: M1's scaffold (Tue 16 Dec) to open PR 1; M1's models and M2's `AuthContext` (Thu 18 Dec) for PR 2; M1's `MemoryDomainService.approve_candidate` for S1.5 (use `FakeDomainService` until then); M2's `search.run` (R5) and M4's `rerank.order` (R7) and `history.assemble` (R8) for the orchestrator; the model service `plan` capability (R1) for the router, with the rules-only fallback as the default until then.

You provide: `services/jobs.py::transition` (M4's extraction task calls it), the import endpoints and `process_import_job` task, the candidate review API, then `router.plan`, `build_context`, `budget.ceiling`, `ContextGateway` and `POST /api/v2/memory/context/` for every reader and for the buddy teams.

## Rules that are yours to enforce

- Only `services/jobs.py::transition` changes `ImportJob.state`. If you see `job.state = ...` anywhere else in a review, request changes.
- A job is never `completed` because extraction finished. `completed` is reachable only through `review_required` or `committing`, and candidate counts are reported separately from applied counts.
- No reader searches an index itself; every reader calls the gateway. The router's model call may only drop indexes from the rules' list, never add one. Every number in `retrieval/*` is a `RETRIEVAL_*` setting.

## Read in this order (about two hours)

1. `docs/features/universal-memory/team/00-shared/README.md`: how the pack works and the daily protocol.
2. `00-shared/02-TEAM-PLAN.md`: who owns what, the dependency graph, how we work in parallel during S1, milestones and the S1 exit gate.
3. `00-shared/10-RETRIEVAL-PLAN.md`: the 18 December change requests mapped to tasks R0 to R12, the new order, the gateway contract, the access matrix, the twelve access tests.
4. `00-shared/03-CONTRACTS.md`: the routes, models, job states, candidate schema, export shape, audit events, and section 9 (the 23 December additions). Approved by the lead and binding; if a companion file ever arrives and differs, the change will be announced.
5. `00-shared/04-INTERFACES.md`: the Python signatures between seats (section 8 for retrieval) and how to stub what you do not have yet.
6. `00-shared/05-CONVENTIONS.md`: branches, PR template, migration rules, exact test commands, CI gates, two-approval files.
7. `00-shared/08-SECURITY.md` and `00-shared/09-TEST-PLAN.md`.
8. Your folder `m3-import-api/`: `BRIEF.md`, `FILES-I-OWN.md`, `DEPENDENCIES.md`, `DEFINITION-OF-DONE.md`, `STATE.md`.
9. The roadmap sections for your task IDs in `docs/features/universal-memory/FLOBRAIN_UNIVERSAL_MEMORY_ROADMAP_v1.0.txt`, and the pages of the 18 December guide named in your prompt, in `docs/features/universal-memory/changes-2026-12-18/`. If a PRD file appears in `docs/features/universal-memory/`, it wins over the roadmap where they differ.

Skim `00-shared/01-REPO-MAP.md` and `00-shared/07-DECISIONS-NEEDED.md` so you know what exists in the backend today and what was decided (ADR-001 to 018 decided; 019 to 022 open and owned outside the team).

## Setup: clone, branch, extract, environment (under an hour, no Docker needed in week one)

1. Clone `FlolabsInnovationsGroup/FloBrain` and create your task branch from the GitHub `main` as it is today (it does not contain any of this yet):

```
git fetch origin
git checkout -b feat/memory-<task-id>-<desc> origin/main
```

2. Extract this bundle at the root of the clone (the folder that contains `flobrain-core/`, `flobrain-website/`, `docs/`). The zip's paths mirror the repo, so you get `docs/features/universal-memory/` (pack, roadmap, 18 December documents) and `flobrain-core/backend/universal_memory/` (test skeletons) in your working copy. Move this handoff file wherever you like; it is not committed.

3. These files are untracked until someone's PR carries them to `main`. Commit them with your first PR. We all hold byte-identical copies, so git merges them without conflict. Only edit your own seat folder and files you own; `00-shared/*` is edited by M1 only.

4. Environment, following `00-shared/06-ENV-SETUP.md`. In short: Python 3.11 venv in `flobrain-core/backend/`, `pip install -r requirements.txt`, copy `.env.example` to `.env` and set `DEBUG=True`, `DB_ENGINE=sqlite`, `CHANNEL_LAYER=inmemory`, `MULTIMODAL_SERVICE_URL=http://127.0.0.1:9`, `MEMORY_AUTO_CAPTURE=False`. Then prove it works:

```
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test universal_memory -v 2
```

Expected: no issues, no changes detected, and `OK (skipped=N)` with one test passing and every skeleton skipped. Docker Postgres with pgvector (`pgvector/pgvector:pg15`), Redis and a Celery worker are needed from R3 on and for the exit-gate runs; section 6 of the setup file covers them.

## How you work until your tasks are done

Repeat this loop for every task in your order, and inside a task for every slice:

1. **Session start**: Claude reads your `m3-import-api/STATE.md` and `00-shared/STATE.md`. You fetch and rebase your task branch on `origin/main`.
2. **Plan**: Claude proposes a plan for the next slice (files, tests to un-skip, commands). You approve or correct it. No code before approval.
3. **Slice**: implement the smallest complete piece with its tests. Run the exact commands. If a provider interface you depend on is not merged yet, code against the signature in `04-INTERFACES.md` and the fake in `tests/fakes.py`; swap the real one in a follow-up PR.
4. **PR**: branch `feat/memory-<task-id>-<desc>` cut from `origin/main`, PR targets `main`, under 400 lines of non-test code, body from the template in `05-CONVENTIONS.md` with the test output pasted. Request one reviewer (two including M1 for shared files; M2 for anything touching auth, permissions, deletion, model calls or the gateway).
5. **Session end**: Claude updates your `STATE.md` (current task, last green run, done, decisions, open questions, gotchas, next three steps). You commit it with the code. Anything that affects another seat also goes into `00-shared/07-DECISIONS-NEEDED.md` or `00-shared/STATE.md`.
6. **Blocked**: write it in your `STATE.md` under "Open questions / blocked on" and say it in the daily 10-minute sync or the group chat. Do not work around a contract silently.
7. **Done** means every acceptance-criterion test for the task passes (your module in `universal_memory/tests/`), the definition of done in `m3-import-api/DEFINITION-OF-DONE.md` is met, and the PR is merged. Then move to the next task in your order. When your last task is merged, you are not finished until the E2E flows you contribute to pass and the question-set gates hold.

Rules that never bend: you un-skip only the test skeletons your seat owns; you never edit models, migrations, `flobrain/settings.py`, `flobrain/urls.py`, `users/`, `teams/`, the old `memory/` app or another seat's files (ask M1 or the owner, who ships it within a day); the backend assigns owner, space, sensitivity and data class, never the client; every search takes an `AuthContext` and its filters live in the SQL; every number is a setting; nothing in tests reaches the network; everything stays behind `UM_ENABLED` and `RETRIEVAL_V2` until the lead turns them on.

## The prompt to paste into Claude Code

Open Claude Code at the repository root (`FloBrain/`), on your task branch, after extracting the bundle, so it can see the pack. Your agent has only `main` plus these files; that is all it needs. Paste everything below the line. The canonical copy is `m3-import-api/KICKOFF-PROMPT.md`; if they differ, the repo copy wins.

---
You are my pair on the FloBrain Universal Memory backend. I am seat **M3: Backend Developer 3** (import jobs, APIs, candidate review; MCP in a later cycle). The work is in the Django 5.2 backend at `flobrain-core/backend/`. Nothing of Universal Memory is implemented yet; never describe anything as implemented, tested or deployed unless you have read the code and run the test.

## 1. Branch

Integration target: `main` (ADR-001, decided 2026-12-14: trunk-based; every seat branches from the GitHub `origin/main`, every PR targets `main`, the feature stays dark behind `UM_ENABLED=False` until the S1 exit gate). Not `development`: the repo merges to `main`.

My first task branch, from `origin/main` exactly as it is on GitHub today:

```
git fetch origin
git checkout -b feat/memory-s1-3-import-jobs origin/main
```

The team pack (`docs/features/universal-memory/`) and the test skeletons (`flobrain-core/backend/universal_memory/`) are not on `main` yet. I extracted them into this working copy from the lead's bundle, so they show as untracked files. Commit them together with my code in my first PR. Every seat holds byte-identical copies of the shared files, so git merges them without conflict. If they are already on `origin/main` when I start (another seat's PR merged first), my copies are identical and `git status` shows nothing for them.

Never modify `00-shared/*` or another seat's folder in my PRs; my own seat folder (`m3-import-api/`) is mine.

## 2. Read first, in this order, before proposing anything

1. `docs/features/universal-memory/team/00-shared/README.md`
2. `docs/features/universal-memory/team/00-shared/STATE.md` and `docs/features/universal-memory/team/m3-import-api/STATE.md`
3. `00-shared/03-CONTRACTS.md` (sections 1, 2.1, 2.2, 2.3, 3.3, 3.6, 4, 6, 7), `04-INTERFACES.md` (sections 1, 2, 3, 4, 5, 6), `05-CONVENTIONS.md`, `08-SECURITY.md`, `09-TEST-PLAN.md`, `CLAUDE.md`; skim `01-REPO-MAP.md`, `02-TEAM-PLAN.md`, `07-DECISIONS-NEEDED.md` (all ADRs decided; the ones naming your modules are binding)
3b. `00-shared/10-RETRIEVAL-PLAN.md` (all; your tasks R6, R8 orchestrator and budget, R9 gateway, R11 proposals), and the two source PDFs' text in `docs/features/universal-memory/changes-2026-12-18/` (guide pages 8, 9, 11, 14, 15).
4. My seat pack: `m3-import-api/BRIEF.md`, `FILES-I-OWN.md`, `DEPENDENCIES.md`, `DEFINITION-OF-DONE.md`
5. Roadmap sections for my task IDs: S1.3 (pages 13 to 15), S1.5 (pages 17 to 18), S2.3 (pages 22 to 23), S4.3 (pages 30 to 31), 16.4 (page 54), 17 and 18 (pages 56 to 58). The roadmap is in the repo as text at `docs/features/universal-memory/FLOBRAIN_UNIVERSAL_MEMORY_ROADMAP_v1.0.txt` (page markers `===== PAGE n =====`) and as PDF next to it. If a file named like `*PRD*` exists in `docs/features/universal-memory/`, read it too: it wins over the roadmap text where they differ.
6. Repository files for my modules: `flobrain/api_support.py` (all), `flobrain/sanitize.py` (`clean_text`, `PlainTextField`), `flobrain/celery.py`, `chat/tasks.py` lines 36 to 60 (Celery task with `bind`, `max_retries`), `docs/tasks.py` lines 170 to 200 (another task pattern), `memory/views.py` lines 40 to 54 and 312 to 347 (audit payload rule; a legacy save view), `memory/serializers.py` (owner never accepted), `teams/views.py` lines 21 to 60 (an `APIView` with throttle scope), `activity/views.py` lines 125 to 137 (paginated response), `universal_memory/tests/test_s1_3_import_jobs.py`, `test_s1_5_candidate_review.py`, `test_sec_negative.py`.

## 3. Then produce a plan and wait

Write an implementation plan for my first PR (`BRIEF.md` section "Your first PR"): the files, the `ALLOWED` transition table copied from `03-CONTRACTS.md` section 4, the serializer fields with their caps, the test you will un-skip (`test_invalid_transition_rejected`, table-driven), and the commands you will run. **Stop and wait for my approval before writing any code.** Do the same for every later task.

## 4. How we work

- Small vertical slices, each with tests. From `flobrain-core/backend/` with the venv active:
  - `python manage.py check`
  - `python manage.py makemigrations --check --dry-run`
  - `python manage.py test universal_memory.tests.test_s1_3_import_jobs -v 2`
  - `python manage.py test universal_memory -v 2`
  - `python manage.py test --noinput` before every PR
- Never claim done without pasting the command and output.
- Mark unverified statements `VERIFY:`.
- A job is never `completed` because extraction finished. `completed` is reachable only through `review_required`/`committing`. Candidate and applied counts are reported separately.
- Only `services/jobs.py::transition` changes `ImportJob.state`. Only M1's `services/domain.py` creates `CanonicalMemory`; my review service calls it.
- Serializers never accept `owner`, `space`, `created_by`, `sensitivity`. The backend assigns them.
- Un-skip only the test skeletons listed in `FILES-I-OWN.md`.

## 5. Ask me before doing any of these

- Any change to `universal_memory/models/*` or a migration (M1 owns them; we describe the field we need in the PR).
- Adding a dependency, a Docker service, a Celery queue or any infrastructure.
- Touching `users/`, `teams/`, `memory/`, `brain/`, `flobrain/settings.py`, `flobrain/urls.py`, or another seat's files (`FILES-I-OWN.md` second table).
- Changing the state table, the job representation, the candidate endpoints or the `extract_import_job` payload in `03-CONTRACTS.md`/`04-INTERFACES.md`.
- Deleting or rewriting a test skeleton.
- Any constant inside `retrieval/*`; every number is a `RETRIEVAL_*` setting.
- A search path that bypasses the gateway, or a plan that lets the model add an index.

## 6. PR body template

```markdown
## Task
<roadmap task ID and title>

## Description
<what this PR implements>

## Motivation and Context
<why now; milestone in 02-TEAM-PLAN.md>

## Files changed
<grouped list>

## API changes
<routes added/changed with method, path, scope>

## Database changes
<"none" expected for M3; otherwise the field request M1 shipped>

## Tests added
<modules and functions; skeletons un-skipped>

## Test execution results
<exact command and summary output>

## Security considerations
<08-SECURITY.md section 5 checklist pasted and ticked; M2 review requested>

## Known limitations
<stubs, not done>

## Dependencies on other tasks
<task IDs and 04-INTERFACES.md sections>

## Types of changes
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Checklist
- [ ] My code follows the code style of this project.
- [ ] I have updated the documentation accordingly (seat STATE.md; shared STATE.md if an interface landed).
- [ ] I have added tests to cover my changes.
- [ ] All new and existing tests passed.
- [ ] No claim of completeness beyond what the tests prove.
```

PRs target `main`, stay under 400 lines of non-test code, one approval (M1 required when a shared file is touched; M2 security review for every API PR in S1).

## 7. Session protocol (hard rules)

1. At the start of every session, read `m3-import-api/STATE.md` and `00-shared/STATE.md` before touching code.
2. Before ending a session, and whenever the conversation has grown long enough that compaction is likely, update `m3-import-api/STATE.md` first: current task, last green run (command, date, result), done since last merge, decisions, open questions, gotchas, next three steps. Decisions, gotchas and test results live in files, never only in the conversation.
3. Commit `STATE.md` together with the code it describes.
4. If a decision affects another seat, write it to `00-shared/07-DECISIONS-NEEDED.md` or `00-shared/STATE.md` in the same commit.

Start with step 2 (read), then step 3 (plan), then wait.

