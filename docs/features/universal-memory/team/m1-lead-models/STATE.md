# M1 STATE (living)

Read this first every session. Update it before you stop. Commit it with the code.

## Current task

- Roadmap ID: S0 scaffold plus S1.1 core models, in one PR to `main` (the lead's decision, 2026-12-28; over the 400-line limit, S1.1 is its own commit). Code complete, awaiting review; second approver M2.
- Branch: `feat/memory-s0-scaffold`, with `origin/main` at `2658f777` merged in.
- Started on: 2026-12-25 (planned 2026-12-15).

## Last green run

- Date: 2026-12-30, Windows, Python 3.12.10, the environment values of `core-backend-ci.yml` plus `CHANNEL_LAYER=inmemory` and an empty `MULTIMODAL_API_KEY`.
- SQLite: `manage.py check` no errors; `makemigrations --check --dry-run` `No changes detected`; `manage.py test universal_memory` `Ran 183 tests  OK (skipped=124)`; whole backend in nine parallel parts, 1308 tests, all OK, 124 skipped (a single run collects the same 1308).
- Postgres 15 (throwaway container): `manage.py test universal_memory` `Ran 183 tests  OK (skipped=121)`, including the three concurrency tests that skip on SQLite.
- Migration 0001: forward, `migrate universal_memory zero`, forward again, on SQLite (`S11MigrationTests`) and on Postgres 15. Rewritten 2026-12-30: whoever applied the older 0001 runs `migrate universal_memory zero` on the old code first, or drops the `um_*` tables.
- Not run: Python 3.11 (CI does that); the whole backend on Postgres.

## Done since last merge

- Nothing merged. On the branch: the pack and skeletons, the scaffold, and S1.1: the eight models, migration `0001_initial`, `events/emit.py`, `policies/defaults.py`, `services/domain.py`, `services/spaces.py`, a read-only `admin.py`, `test_s1_1_models.py` un-skipped, `test_s1_1_domain.py` and `test_s1_1_categories.py` new.
- Not implemented: routes, `services/authz.py` (M2), job state machine (M3), extraction (M4), any adapter, `embedding` and `search` columns (R3).

## Decisions made in this seat

- 2026-12-14: pack recommends new app `universal_memory` (ADR-002), trunk-based branching from `origin/main` with PRs to `main` (ADR-001, decided), Team as organization (ADR-004). All twelve ADRs decided by the lead on 2026-12-14; `03-CONTRACTS.md` approved (S0.2).
- 2026-12-25 (approved with the scaffold plan): `api/envelope.py` ships in the scaffold, as `DEPENDENCIES.md` promises. `00-shared/*` stays untouched in the scaffold PR because other seats hold identical copies; corrections go in a docs PR once they have pulled `main`.
- 2026-12-28, in S1.1 where the pack was silent (to be written into `03-CONTRACTS.md` and `04-INTERFACES.md` by the docs PR):
  - `CandidateClaim(kind, subject, predicate, value, language="en")` is defined in `services/domain.py`.
  - Extra domain exceptions: `MissingScope` (403), `InvalidClaim` (400, has `errors`), `InvalidMemoryState` (409).
  - Approving without an edit confirms only `explicit` claims; `inferred` and `imported_summary` keep their own status. An edit of kind, subject, predicate or value makes any claim `user_confirmed`; a tag edit does not.
  - A duplicate candidate becomes `skipped` and its `committed_memory` points at the existing memory, so approving it again gives the same answer.
  - `claim_hash()` in `models/memories.py` is the hash for both `content_hash` and M4's `dedup_key`.
  - Global policies (no space) have unique names, `um_policy_unique_global_name`.
- 2026-12-30, team update "spaces" (approved plan). The app says "space", the code says `MemoryCategory` (`um_memory_categories`), because `MemorySpace` already means the owner:
  - `CanonicalMemory.category` is a link to it (`SET_NULL`), no longer a fixed list. Indexed with `space`.
  - **M2:** `resolve_personal_space` calls `ensure_personal_space(user)` in `services/spaces.py`; it creates the space with the seven starters on first use. Teams get none.
  - **M4:** candidates carry `category` (a name, at most 64 characters), `space_is_new` and `tags`.
  - **M3:** `tags`, `category` and `space_is_new` can be saved on the candidate or passed as `edits`. A name the reviewer typed that does not exist raises `InvalidClaim` unless `space_is_new` is true. An unknown suggestion goes to "Other", or to none if the owner has no "Other".
  - A category is created only by an approval that stores a memory. Its name never goes into events or the admin.
  - Not built: endpoints or service methods to list, create, rename or delete categories, or to move an existing memory. No seat owns them yet.

## Open questions / blocked on

| Who | What | Since |
|---|---|---|
| DevOps | V5 quarantine storage, V6 chroma topology | 2026-12-14 |
| PRD/OpenAPI owner | companion files (none available) | 2026-12-14 |
| M1 with M2 and the `users/` owners, before `UM_ENABLED` goes on | ADR-011 `PROTECT`: deleting the account of a user who created a team with an organization space raises `ProtectedError`, which `DeleteAccountView` does not handle. Confirmed by `test_team_with_memories_cannot_be_deleted`. Harmless while the flag is off. | 2026-12-25 |
| M3 | Pass a reviewer's rewrite of the claim through `edits`, or it is not counted as an edit. | 2026-12-28 |
| M2 (security review) | ADR-012: `create_manual` needs only `memory:propose`, so an organization `member` can add an active memory without `memory:approve`. | 2026-12-28 |
| M1 | `ImportJob.created_by` is `CASCADE`, so deleting a user also deletes the jobs and candidates they made in an organization space; the memories stay. `03-CONTRACTS.md` 3.8 says team data is untouched. | 2026-12-28 |

## Gotchas discovered

- `memory/tests.py:24-29` asserts the legacy app has only `tests.py` and `testing.py` as `test*.py`; never add test files there.
- `core-backend-ci.yml` triggers on `main` and `development`; since PRs target `main`, every PR gets CI without a workflow change.
- `manage.py test` on Windows needs `CHANNEL_LAYER=inmemory` or Channels tries `redis:6379`.
- `MULTIMODAL_SERVICE_URL` has no default since 2026-12-28 (`main`); with `DEBUG=False`, `manage.py check` fails without it.
- `docker run` from Git Bash rewrites container paths; prefix it with `MSYS_NO_PATHCONV=1`.
- `docker-compose.yml` on `main` now requires `DB_PASS` and `REDIS_PASSWORD` in `.env`.
- Python 3.12 installs all requirements and runs the suite; CI is 3.11.
- The test database for SQLite is in-memory (`file:memorydb_default?mode=memory`), so migration tests that need a file DB must use `TransactionTestCase`.
- `UM_ENABLED` is read when `universal_memory/urls.py` is imported, so `override_settings(UM_ENABLED=True)` alone still gives 404. API tests use `@override_settings(ROOT_URLCONF="universal_memory.urls_testing")`; new includes go in `routes`, not `urlpatterns`.
- `.env.example` carries a placeholder `MULTIMODAL_API_KEY`; copied into `.env` it fails `flobrain.test_outbound...test_without_a_key_behaviour_is_unchanged`. Leave it empty locally. CI is not affected.
- `flobrain/api_errors.py` (on `main` since 2026-12-18) returns validation errors as bare fields; ADR-008 nests them under `errors`. The envelope keeps ADR-008 and builds on `error_response`.
- `test_skeleton_health.py` requires every module in `tests/` to start with `test_`, so it will fail when M4 adds `fakes.py` and `factories.py`. M4 owns the fix.
- Three `flobrain.test_cors` tests take 30 s each on this machine; run them as separate processes.

## Next steps

1. Get the PR reviewed (two approvals, M2 second) and merged.
2. Then a docs PR for `00-shared/`: the S1.1 decisions above, ADR-010 test method, the ADR-008 note on `api_errors.py`, `owner_team` `CASCADE` to `PROTECT` in `03-CONTRACTS.md` 3.1 and 3.8, `09-TEST-PLAN.md` rows for `test_s0_scaffold.py` and `test_s1_1_domain.py`, status and dates in `STATE.md`.
3. Settle the account-deletion question with M2 before `UM_ENABLED` goes on.

## Added 2026-12-23

- The 18 December change requests are integrated (`00-shared/10-RETRIEVAL-PLAN.md`). My retrieval tasks are listed in `BRIEF.md` under "Added 2026-12-23". S1 work is unchanged.
- Next step after the three above:
4. After S1.1 merges: R3 (pgvector image, `embed()`, `rt_*` tables) behind vendor guards so SQLite CI stays green; then `um_import_legacy`.
