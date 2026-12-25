# M3 kickoff prompt

Paste everything below the line into Claude Code, opened at the repository root (`FloBrain/`).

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
