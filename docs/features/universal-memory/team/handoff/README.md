# Handoff bundle: how to distribute the pack

This folder holds what the lead sends to each person, and the group-chat message. Nothing here is new information; it packages the pack in `../00-shared/` and `../m*/` for sending.

## The flow we use (ADR-001, decided)

1. Everyone clones `FlolabsInnovationsGroup/FloBrain` and creates a task branch from the GitHub `main` as it is today: `git checkout -b feat/memory-<task-id>-<desc> origin/main`. `main` does not contain any of this work yet.
2. Everyone extracts their own bundle (`Mx-universal-memory-bundle.zip`) at the root of that clone. The zip paths mirror the repo, so the pack lands in `docs/features/universal-memory/` and the test skeletons in `flobrain-core/backend/universal_memory/`.
3. Everyone pastes the prompt from their handoff into Claude Code, opened at the repo root. The agent sees `main` plus the pack, reads the pack, proposes a plan, waits for approval.
4. PRs target `main`. The pack files are committed with each person's first PR; the first one merged carries them to `main`, the others merge cleanly because the copies are identical. Only M1 edits `00-shared/*`; each seat edits only its own `STATE.md`.

## Before sending

1. ADR-001 to ADR-018 are decided and the contracts are approved (2026-12-14, extended 2026-12-23 with the 18 December change requests). Nothing to decide before sending; ADR-019 to 022 are owned outside the team.
2. Fill in names and GitHub handles in `../00-shared/02-TEAM-PLAN.md` section 1 and in each `../m*/BRIEF.md` (search `UNKNOWN`). Rebuild the bundles after that so everyone gets the same files.
3. If you have the PRD v1.2 or any other companion file, add it to `docs/features/universal-memory/` before building the bundles. The prompts tell every agent to read a `*PRD*` file if present.

## What to send to whom

| Person | Send | They paste into Claude Code |
|---|---|---|
| M1 (lead, you) | `M1-universal-memory-bundle.zip` (contains `00-START-HERE-M1-HANDOFF.md`) | the prompt at the end of the handoff (also `../m1-lead-models/KICKOFF-PROMPT.md`) |
| M2 | `M2-universal-memory-bundle.zip` | the prompt at the end of `00-START-HERE-M2-HANDOFF.md` |
| M3 | `M3-universal-memory-bundle.zip` | the prompt at the end of `00-START-HERE-M3-HANDOFF.md` |
| M4 | `M4-universal-memory-bundle.zip` | the prompt at the end of `00-START-HERE-M4-HANDOFF.md` |
| Everyone | `GROUP-MESSAGE.md` pasted into the group chat | nothing |

Each bundle contains: the person's handoff, all of `00-shared/`, only their seat folder, the roadmap and the 18 December documents (PDF and text), and the test skeletons. Each handoff is self-contained: cover note, what the person owns, reading order, clone-branch-extract-setup steps, the complete starting prompt, and the loop they follow until their tasks are done.
