# M1 STATE (living)

Read this first every session. Update it before you stop. Commit it with the code.

## Current task

- Roadmap ID: scaffold PR from `BRIEF.md` (S0 done); next S1.1.
- Branch: `feat/memory-s0-scaffold` (not yet created).
- Started on: 2026-12-15 (planned).

## Last green run

- Command: `python manage.py test universal_memory -v 2` (run by the pack generator on 2026-12-14, Python 3.12 venv, `DB_ENGINE=sqlite`, `CHANNEL_LAYER=inmemory`)
- Result: `Ran 128 tests in 0.119s  OK (skipped=127)` (2026-12-23 run after adding the R-task skeletons; the 2026-12-14 run was `Ran 78 tests  OK (skipped=77)`); `manage.py check` clean; `makemigrations --check --dry-run` printed `No changes detected`.

## Done since last merge

- Nothing merged. Pack generated under `docs/features/universal-memory/team/`; test skeletons under `universal_memory/tests/`.

## Decisions made in this seat

- 2026-12-14: pack recommends new app `universal_memory` (ADR-002), trunk-based branching from `origin/main` with PRs to `main` (ADR-001, decided), Team as organization (ADR-004). All twelve ADRs decided by the lead on 2026-12-14; `03-CONTRACTS.md` approved (S0.2).

## Open questions / blocked on

| Who | What | Since |
|---|---|---|
| DevOps | V5 quarantine storage, V6 chroma topology | 2026-12-14 |
| PRD/OpenAPI owner | companion files (none available) | 2026-12-14 |

## Gotchas discovered

- `memory/tests.py:24-29` asserts the legacy app has only `tests.py` and `testing.py` as `test*.py`; never add test files there.
- `core-backend-ci.yml` triggers on `main` and `development`; since PRs target `main`, every PR gets CI without a workflow change.
- `manage.py test` on Windows needs `CHANNEL_LAYER=inmemory` or Channels tries `redis:6379`.
- `settings.py:325` defaults `MULTIMODAL_SERVICE_URL` to a public IP; local `.env` must override it to an unroutable address.
- Python 3.12 installs all requirements and runs the suite; CI is 3.11.
- The test database for SQLite is in-memory (`file:memorydb_default?mode=memory`), so migration tests that need a file DB must use `TransactionTestCase`.

## Next steps

1. Fill in names and handles (`UNKNOWN`) in `02-TEAM-PLAN.md` and the briefs; send the bundles and the group message.
2. Open `feat/memory-s0-scaffold` (apps.py, empty urls behind `UM_ENABLED`, settings, include, `CLAUDE.md`, the pack and skeletons, `adapters/base.py`); paste `check`, `makemigrations --check`, `test universal_memory` output in the PR.
3. Open `feat/memory-s1-1-core-models` with models exactly as `03-CONTRACTS.md` section 3, `services/domain.py`, `events/emit.py`, migration 0001, and `test_s1_1_models.py` un-skipped.

## Added 2026-12-23

- The 18 December change requests are integrated (`00-shared/10-RETRIEVAL-PLAN.md`). My retrieval tasks are listed in `BRIEF.md` under "Added 2026-12-23". S1 work is unchanged.
- Next step after the three above:
4. After S1.1 merges: R3 (pgvector image, `embed()`, `rt_*` tables) behind vendor guards so SQLite CI stays green; then `um_import_legacy`.
