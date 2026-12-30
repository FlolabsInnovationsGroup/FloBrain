# M2 handoff: Backend Developer 2 + Security/Privacy Engineer

To: M2 (name to be filled in by the lead). From: the lead (M1). Date: 2026-12-14, revised 2026-12-23.

## Cover note

We are building FloBrain Universal Memory in the Django backend (`flobrain-core/backend/`), four of us in parallel, each with Claude Code. This document is everything you need to start and to keep going without waiting on anyone: what you own, what to read in which order, how to set up, the exact prompt to paste into Claude Code, and the loop you follow until your tasks are done. The full pack is in the bundle under `docs/features/universal-memory/team/`; this file only points you into it.

On 18 December a second set of documents arrived (52 change requests and an implementation guide: pgvector instead of ChromaDB, one Context Gateway for every reader, an orchestrator that sets limits per question, hybrid multi-query search with a reranker, data classes and buddy ceilings, company knowledge files). They were integrated into the pack on 23 December as `00-shared/10-RETRIEVAL-PLAN.md`, tasks R0 to R12. The S1 core is unchanged; after S1 comes retrieval, then knowledge and capture, then archive imports.

Nothing of Universal Memory exists yet in the code. Do not let the agent describe anything as implemented until a test proves it.

## What you own

You own authorization: the `AuthContext`, resolving the personal space (`/api/v2/me/memory/`) and the organization space (`/api/v2/orgs/{org_id}/memory/`), the scoped querysets every view and service must use, and the re-check that workers run. Then memory list, detail, search and export (S1.6), and, since 23 December, the memories index on pgvector (R4), hybrid search with the RRF merge (R5), the extended scope with readers, buddy ceilings and opt-in plus the twelve access tests (R9), and delete-every-copy including account deletion (R11). Later the ChatGPT and Claude adapters (S2.2, S3.2). You are the security reviewer of every sensitive PR.

Your tasks, in order: **S1.2, S1.6, R4 (index), R5, R9 (scope, matrix, tests), R11 (deletion), S2.2, S3.2**. The full tables with deliverables and acceptance criteria, quoted word for word, are in `m2-auth-security/BRIEF.md` (roadmap tasks and, under "Added 2026-12-23", the retrieval tasks).

Your first PR: `feat/memory-s1-2-authz`: `services/authz.py` and `api/scope.py` exactly as `04-INTERFACES.md` section 3, against an in-memory space repository, with three S1.2 tests un-skipped. Second PR after M1's models: the ORM repository, the remaining two tests, and `make_ctx` in `tests/fakes.py` for everyone.

You need: M1's scaffold (Tue 16 Dec) to open PR 1; M1's models (Thu 18 Dec) for PR 2; M1's `embed()` and `rt_*` tables (R3) before R4 and R5; the buddy platform owner for call tokens and ceilings (R9 HTTP path); M3's gateway to run the twelve access tests end to end.

You provide: `AuthContext` (extended with `reader`, `ceiling`, `memory_on`), `require_scope`, the scope builders, the scoped querysets, `UMContextMixin`, the test helpers `make_ctx` and `StaticScopeMixin`, then `search.run` and `rrf` for the orchestrator and the twelve access tests as a CI gate.

## Security reviewer role

You review, with the checklist in `00-shared/08-SECURITY.md` section 5, every PR that touches authentication, permissions, deletion, external model calls, the gateway or browser capture. In S1 that is M3's import and candidate APIs, M4's real extraction client, and M1's domain service; from M6 every retrieval PR that touches a filter. Turn reviews around the same day; a blocked review blocks the slice.

You own seven of the fifteen mandatory negative tests (1, 2, 4, 5, 6, 12, 15; 5 and 15 stay skipped this cycle) and ten of the twelve access tests (`test_r9_access_gateway.py`, all but tests 10 and 12).

## Read in this order (about two hours)

1. `docs/features/universal-memory/team/00-shared/README.md`: how the pack works and the daily protocol.
2. `00-shared/02-TEAM-PLAN.md`: who owns what, the dependency graph, how we work in parallel during S1, milestones and the S1 exit gate.
3. `00-shared/10-RETRIEVAL-PLAN.md`: the 18 December change requests mapped to tasks R0 to R12, the new order, the gateway contract, the access matrix, the twelve access tests.
4. `00-shared/03-CONTRACTS.md`: the routes, models, job states, candidate schema, export shape, audit events, and section 9 (the 23 December additions). Approved by the lead and binding; if a companion file ever arrives and differs, the change will be announced.
5. `00-shared/04-INTERFACES.md`: the Python signatures between seats (section 8 for retrieval) and how to stub what you do not have yet.
6. `00-shared/05-CONVENTIONS.md`: branches, PR template, migration rules, exact test commands, CI gates, two-approval files.
7. `00-shared/08-SECURITY.md` and `00-shared/09-TEST-PLAN.md`.
8. Your folder `m2-auth-security/`: `BRIEF.md`, `FILES-I-OWN.md`, `DEPENDENCIES.md`, `DEFINITION-OF-DONE.md`, `STATE.md`.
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

1. **Session start**: Claude reads your `m2-auth-security/STATE.md` and `00-shared/STATE.md`. You fetch and rebase your task branch on `origin/main`.
2. **Plan**: Claude proposes a plan for the next slice (files, tests to un-skip, commands). You approve or correct it. No code before approval.
3. **Slice**: implement the smallest complete piece with its tests. Run the exact commands. If a provider interface you depend on is not merged yet, code against the signature in `04-INTERFACES.md` and the fake in `tests/fakes.py`; swap the real one in a follow-up PR.
4. **PR**: branch `feat/memory-<task-id>-<desc>` cut from `origin/main`, PR targets `main`, under 400 lines of non-test code, body from the template in `05-CONVENTIONS.md` with the test output pasted. Request one reviewer (two including M1 for shared files; M2 for anything touching auth, permissions, deletion, model calls or the gateway).
5. **Session end**: Claude updates your `STATE.md` (current task, last green run, done, decisions, open questions, gotchas, next three steps). You commit it with the code. Anything that affects another seat also goes into `00-shared/07-DECISIONS-NEEDED.md` or `00-shared/STATE.md`.
6. **Blocked**: write it in your `STATE.md` under "Open questions / blocked on" and say it in the daily 10-minute sync or the group chat. Do not work around a contract silently.
7. **Done** means every acceptance-criterion test for the task passes (your module in `universal_memory/tests/`), the definition of done in `m2-auth-security/DEFINITION-OF-DONE.md` is met, and the PR is merged. Then move to the next task in your order. When your last task is merged, you are not finished until the E2E flows you contribute to pass and the question-set gates hold.

Rules that never bend: you un-skip only the test skeletons your seat owns; you never edit models, migrations, `flobrain/settings.py`, `flobrain/urls.py`, `users/`, `teams/`, the old `memory/` app or another seat's files (ask M1 or the owner, who ships it within a day); the backend assigns owner, space, sensitivity and data class, never the client; every search takes an `AuthContext` and its filters live in the SQL; every number is a setting; nothing in tests reaches the network; everything stays behind `UM_ENABLED` and `RETRIEVAL_V2` until the lead turns them on.

## The prompt to paste into Claude Code

Open Claude Code at the repository root (`FloBrain/`), on your task branch, after extracting the bundle, so it can see the pack. Your agent has only `main` plus these files; that is all it needs. Paste everything below the line. The canonical copy is `m2-auth-security/KICKOFF-PROMPT.md`; if they differ, the repo copy wins.

---
You are my pair on the FloBrain Universal Memory backend. I am seat **M2: Backend Developer 2 + Security/Privacy Engineer** (authorization, security, provider adapters, privacy). The work is in the Django 5.2 backend at `flobrain-core/backend/`. Nothing of Universal Memory is implemented yet; never describe anything as implemented, tested or deployed unless you have read the code and run the test.

## 1. Branch

Integration target: `main` (ADR-001, decided 2026-12-14: trunk-based; every seat branches from the GitHub `origin/main`, every PR targets `main`, the feature stays dark behind `UM_ENABLED=False` until the S1 exit gate). Not `development`: the repo merges to `main`.

My first task branch, from `origin/main` exactly as it is on GitHub today:

```
git fetch origin
git checkout -b feat/memory-s1-2-authz origin/main
```

The team pack (`docs/features/universal-memory/`) and the test skeletons (`flobrain-core/backend/universal_memory/`) are not on `main` yet. I extracted them into this working copy from the lead's bundle, so they show as untracked files. Commit them together with my code in my first PR. Every seat holds byte-identical copies of the shared files, so git merges them without conflict. If they are already on `origin/main` when I start (another seat's PR merged first), my copies are identical and `git status` shows nothing for them.

Never modify `00-shared/*` or another seat's folder in my PRs; my own seat folder (`m2-auth-security/`) is mine.

## 2. Read first, in this order, before proposing anything

1. `docs/features/universal-memory/team/00-shared/README.md`
2. `docs/features/universal-memory/team/00-shared/STATE.md` and `docs/features/universal-memory/team/m2-auth-security/STATE.md`
3. `00-shared/03-CONTRACTS.md` (sections 1, 2, 3.1, 3.4), `04-INTERFACES.md` (sections 1, 3, 6, 7, 8, 9), `05-CONVENTIONS.md`, `08-SECURITY.md`, `09-TEST-PLAN.md`, `CLAUDE.md`; skim `01-REPO-MAP.md`, `02-TEAM-PLAN.md`, `07-DECISIONS-NEEDED.md` (all ADRs decided; the ones naming your modules are binding)
3b. `00-shared/10-RETRIEVAL-PLAN.md` (all; your tasks R4 index, R5, R9 scope and tests, R11 deletion), and the two source PDFs' text in `docs/features/universal-memory/changes-2026-12-18/` (guide pages 5 to 7, 10, 12 to 15).
4. My seat pack: `m2-auth-security/BRIEF.md`, `FILES-I-OWN.md`, `DEPENDENCIES.md`, `DEFINITION-OF-DONE.md`
5. Roadmap sections for my task IDs: S1.2 (pages 12 to 13), S1.6 (pages 18 to 20), S2.2 (pages 21 to 22), S3.2 (pages 25 to 26), S4.2 (pages 29 to 30), 16.4 (page 54), 17 and 18 (pages 56 to 58). The roadmap is in the repo as text at `docs/features/universal-memory/FLOBRAIN_UNIVERSAL_MEMORY_ROADMAP_v1.0.txt` (page markers `===== PAGE n =====`) and as PDF next to it. If a file named like `*PRD*` exists in `docs/features/universal-memory/`, read it too: it wins over the roadmap text where they differ.
6. Repository files for my modules: `flobrain/api_support.py` (all), `users/views.py` function `get_user_from_request` (lines 198 to 215), `users/permissions.py` (all, note the docstring on why DRF auth is not used), `users/models.py` (`User`, `Role`, `UserRole`), `teams/models.py` (all), `teams/views.py` lines 63 to 120 (inline membership checks we are replacing with a service), `vault/views.py` lines 71 to 124 (the `Access` object pattern), `activity/views.py` lines 125 to 137 (paginated response shape), `memory/tier_2.py` (chroma pattern for S4.2), `memory/testing.py` (fakes), `universal_memory/tests/test_s1_2_authz.py`, `test_s1_6_retrieval_export.py`, `test_sec_negative.py`.

## 3. Then produce a plan and wait

Write an implementation plan for my first PR (`BRIEF.md` section "Your first PR"): the files, the exact `AuthContext` and function signatures copied from `04-INTERFACES.md` section 3, the `SpaceRepository` protocol and its fake, the three tests you will un-skip, and the commands you will run. **Stop and wait for my approval before writing any code.** Do the same for every later task.

## 4. How we work

- Small vertical slices, each with tests. From `flobrain-core/backend/` with the venv active:
  - `python manage.py check`
  - `python manage.py makemigrations --check --dry-run`
  - `python manage.py test universal_memory.tests.test_s1_2_authz -v 2`
  - `python manage.py test universal_memory -v 2`
  - `python manage.py test --noinput` before every PR
- Never claim done without pasting the command and output.
- Mark unverified statements `VERIFY:`.
- Identity comes only from `flobrain.api_support.authenticate(request)`. Never add a second authentication mechanism, never read `request.user`.
- Foreign objects are 404, never 403. Scopes come from `TeamMember.role` and `MemorySpace.access_policy`, never from a request body or a tool argument.
- Un-skip only the test skeletons listed in `FILES-I-OWN.md`.

## 5. Ask me before doing any of these

- Any change to `universal_memory/models/*` or a migration (M1 owns them; we describe the field we need).
- Adding a dependency, a Docker service or infrastructure.
- Touching `users/`, `teams/`, `memory/`, `brain/`, `flobrain/settings.py`, `flobrain/urls.py`, or another seat's files (`FILES-I-OWN.md` second table).
- Changing any signature in `04-INTERFACES.md` section 3; other seats code against it from day one.
- Committing any fixture that is not obviously synthetic.
- Creating a second scope object; `AccessScope` from the guide is folded into `AuthContext`, never duplicated.
- Any search that applies a filter after the SQL.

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
<routes added/changed or "none">

## Database changes
<"none" expected for M2; otherwise the field request M1 shipped>

## Tests added
<modules and functions; skeletons un-skipped>

## Test execution results
<exact command and summary output>

## Security considerations
<08-SECURITY.md section 5 checklist pasted and ticked for auth/permission PRs>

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

PRs target `main`, stay under 400 lines of non-test code, one approval (M1 is required when a shared file is touched).

## 7. Security reviewer role

When I review another seat's PR, help me run the checklist in `08-SECURITY.md` section 5 against the diff: list every new view and whether it uses `UMContextMixin`, every queryset and whether it starts from `services/authz.py`, every `logger.` call and its arguments, every serializer field.

## 8. Session protocol (hard rules)

1. At the start of every session, read `m2-auth-security/STATE.md` and `00-shared/STATE.md` before touching code.
2. Before ending a session, and whenever the conversation has grown long enough that compaction is likely, update `m2-auth-security/STATE.md` first: current task, last green run (command, date, result), done since last merge, decisions, open questions, gotchas, next three steps. Decisions, gotchas and test results live in files, never only in the conversation.
3. Commit `STATE.md` together with the code it describes.
4. If a decision affects another seat, write it to `00-shared/07-DECISIONS-NEEDED.md` or `00-shared/STATE.md` in the same commit.

Start with step 2 (read), then step 3 (plan), then wait.

