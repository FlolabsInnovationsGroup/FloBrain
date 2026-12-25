# M1 STATE (living)

Read this first every session. Update it before you stop. Commit it with the code.

## Current task

- Roadmap ID: scaffold PR from `BRIEF.md` (S0). Code complete and committed locally; not pushed, no PR yet. Next: S1.1.
- Branch: `feat/memory-s0-scaffold`, from `origin/main` at `de13d0e7`.
- Started on: 2026-12-25 (planned 2026-12-15).

## Last green run

- Date: 2026-12-25, Windows, Python 3.12.10, SQLite, the environment values of `core-backend-ci.yml` plus `CHANNEL_LAYER=inmemory` and an empty `MULTIMODAL_API_KEY`.
- `python manage.py check`: one existing warning (`keys.W001`), no errors. `makemigrations --check --dry-run`: `No changes detected`.
- `python manage.py test universal_memory`: `Ran 140 tests  OK (skipped=127)`.
- Whole backend, run as eight parallel parts: 1194 tests, all OK, 127 skipped. A single run collects the same 1194.
- Not run: Python 3.11 (CI does that), Postgres.

## Done since last merge

- Nothing merged. On the branch: the pack and skeletons, then the scaffold: `apps.py`, `urls.py` behind `UM_ENABLED`, `urls_testing.py`, `adapters/base.py` (interface only), `api/envelope.py`, the `UM_*` settings, the `api/v2/` include, `CLAUDE.md`, `tests/test_s0_scaffold.py` (12 tests).
- Not implemented: models, migrations, routes, services, any adapter.

## Decisions made in this seat

- 2026-12-14: pack recommends new app `universal_memory` (ADR-002), trunk-based branching from `origin/main` with PRs to `main` (ADR-001, decided), Team as organization (ADR-004). All twelve ADRs decided by the lead on 2026-12-14; `03-CONTRACTS.md` approved (S0.2).
- 2026-12-25 (approved with the scaffold plan): `api/envelope.py` ships in the scaffold, as `DEPENDENCIES.md` promises. `00-shared/*` stays untouched in the scaffold PR because other seats hold identical copies; corrections go in a docs PR once they have pulled `main`.

## Open questions / blocked on

| Who | What | Since |
|---|---|---|
| DevOps | V5 quarantine storage, V6 chroma topology | 2026-12-14 |
| PRD/OpenAPI owner | companion files (none available) | 2026-12-14 |
| M1 with M2, before the S1.1 PR | ADR-011 `PROTECT` on `MemorySpace.owner_team`: `Team.created_by` cascades from `User`, so deleting the account of a user whose team has an org space would raise `ProtectedError` in `users/views.py` `DeleteAccountView`. From reading the code; VERIFY with a test. | 2026-12-25 |

## Gotchas discovered

- `memory/tests.py:24-29` asserts the legacy app has only `tests.py` and `testing.py` as `test*.py`; never add test files there.
- `core-backend-ci.yml` triggers on `main` and `development`; since PRs target `main`, every PR gets CI without a workflow change.
- `manage.py test` on Windows needs `CHANNEL_LAYER=inmemory` or Channels tries `redis:6379`.
- `settings.py:325` defaults `MULTIMODAL_SERVICE_URL` to a public IP; local `.env` must override it to an unroutable address.
- Python 3.12 installs all requirements and runs the suite; CI is 3.11.
- The test database for SQLite is in-memory (`file:memorydb_default?mode=memory`), so migration tests that need a file DB must use `TransactionTestCase`.
- `UM_ENABLED` is read when `universal_memory/urls.py` is imported, so `override_settings(UM_ENABLED=True)` alone still gives 404. API tests use `@override_settings(ROOT_URLCONF="universal_memory.urls_testing")`; new includes go in `routes`, not `urlpatterns`.
- `.env.example` carries a placeholder `MULTIMODAL_API_KEY`; copied into `.env` it fails `flobrain.test_outbound...test_without_a_key_behaviour_is_unchanged`. Leave it empty locally. CI is not affected.
- `flobrain/api_errors.py` (on `main` since 2026-12-18) returns validation errors as bare fields; ADR-008 nests them under `errors`. The envelope keeps ADR-008 and builds on `error_response`.
- `test_skeleton_health.py` requires every module in `tests/` to start with `test_`, so it will fail when M4 adds `fakes.py` and `factories.py`. M4 owns the fix.
- Three `flobrain.test_cors` tests take 30 s each on this machine; run them as separate processes.

## Next steps

1. Push `feat/memory-s0-scaffold` and open the PR to `main` (needs the lead's go-ahead); second approver M2.
2. After it merges, a docs PR for `00-shared/`: ADR-010 test method, the ADR-008 note on `api_errors.py`, `owner_team` `CASCADE` to `PROTECT` in `03-CONTRACTS.md` 3.1 and 3.8, a `09-TEST-PLAN.md` row for `test_s0_scaffold.py`, milestone dates in `STATE.md`.
3. Settle the ADR-011 account-deletion question, then plan `feat/memory-s1-1-core-models`: models as in `03-CONTRACTS.md` section 3 plus the 9.1 columns, `services/domain.py`, `events/emit.py`, `policies/defaults.py`, migration 0001, `test_s1_1_models.py` un-skipped.

## Added 2026-12-23

- The 18 December change requests are integrated (`00-shared/10-RETRIEVAL-PLAN.md`). My retrieval tasks are listed in `BRIEF.md` under "Added 2026-12-23". S1 work is unchanged.
- Next step after the three above:
4. After S1.1 merges: R3 (pgvector image, `embed()`, `rt_*` tables) behind vendor guards so SQLite CI stays green; then `um_import_legacy`.
