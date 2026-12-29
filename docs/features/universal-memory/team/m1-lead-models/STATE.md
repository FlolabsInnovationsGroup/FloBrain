# M1 STATE (living)

Read this first every session. Update it before you stop. Commit it with the code.

## Current task

- Merged 2026-12-30: S0 scaffold plus S1.1 with "spaces" (PR #419), and the `tokenizers` bound (PR #420).
- In review: PR #440 (shared docs) and PR #441 (`feat/memory-r3-embed`, R3 part 1).
- `feat/memory-r3-pgvector` (on top of #441): R3 part 2, pgvector, `embedding` and `search` on `um_memories`, CI job `test-postgres`. On 2026-12-31 M1 decided to go ahead on the assumption that pgvector can be enabled; the check in "Open questions" still has to happen before the merge.
- `feat/memory-r3-index-tables` (this branch, on top of `feat/memory-r3-pgvector`): R3 part 3, the `rt_*` tables, empty until R8 and R10 fill them. `test_index_tables_rebuild_from_sources` stays skipped until `rt_rebuild_history`, `rt_rebuild_documents` (M4) and `okf_ingest` (R10) exist.

## Last green run

- Date: 2026-12-31, on `origin/main` `db39c60e`, Windows, Python 3.12.10, the environment values of `core-backend-ci.yml` plus `CHANNEL_LAYER=inmemory` and an empty `MULTIMODAL_API_KEY`.
- SQLite, whole backend in parallel parts (a single run collects the same numbers), all OK: `feat/memory-r3-embed` 1403 (124 skipped), `feat/memory-r3-pgvector` 1414 (129 skipped), `feat/memory-r3-index-tables` 1430 (132 skipped).
- Postgres 15 with pgvector, `manage.py test universal_memory`: `feat/memory-r3-pgvector` 202 OK (120 skipped), `feat/memory-r3-index-tables` 218 OK (120 skipped). Earlier, with the same migration files: 0002 back and forward with 5,004 memories (2026-12-28), none lost; 0003 back and forward (2026-12-30), tables and indexes removed and restored. The CI job `test-postgres` has not run on GitHub yet.
- `embed()` against Chroma's own code on the same model files: 70 texts, no difference. `RealEmbeddingModelTests` repeats a small part of this and skips where the model is not downloaded, as in CI.

## Done since last merge

- PR #419: the pack and skeletons, the scaffold, and S1.1: the eight models, migration `0001_initial`, `events/emit.py`, `policies/defaults.py`, `services/domain.py`, `services/spaces.py`, a read-only `admin.py`, `test_s1_1_models.py` un-skipped, `test_s1_1_domain.py` and `test_s1_1_categories.py` new.
- On this branch: `retrieval/embeddings.py`, `um_download_embedding_model`, migrations `0002_memory_search_columns` and `0003_search_tables`.
- Not implemented on `main`: routes, `services/authz.py` (M2) and the job state machine (M3), all in review as PRs #435 to #439; extraction (M4), any adapter, anything that fills or reads the `rt_*` tables.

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
- 2026-12-28, R3 part 1: `embed()` never downloads. `manage.py um_download_embedding_model` fetches the model once, checks its SHA-256 and installs two files into `RETRIEVAL_EMBED_MODEL_DIR`. Without them `embed()` raises `EmbeddingError`, which R5 turns into keyword-only search.
- 2026-12-28, R3 part 2: not blocked on DevOps any more (ADR-014 update). Migration `0002` stops with a clear message if pgvector cannot be enabled. `search` is null unless the memory is active, and `domain.py` clears `embedding` when the text changes or the memory is revoked or superseded, so nothing out of use can be found.
- 2026-12-29, R3 part 3 (approved plan): document chunks carry no chat or room, sharing is looked up at search time; deleting a team deletes its knowledge chunks; `position` and `is_summary` added; `chat_kind` dropped. Details in `03-CONTRACTS.md` 9.2.

## Open questions / blocked on

| Who | What | Since |
|---|---|---|
| DevOps | V5 quarantine storage, V6 chroma topology | 2026-12-14 |
| PRD/OpenAPI owner | companion files (none available) | 2026-12-14 |
| M1 with M2 and the `users/` owners, before `UM_ENABLED` goes on | ADR-011 `PROTECT`: deleting the account of a user who created a team with an organization space raises `ProtectedError`, which `DeleteAccountView` does not handle. Confirmed by `test_team_with_memories_cannot_be_deleted`. Harmless while the flag is off. | 2026-12-25 |
| M3 | Pass a reviewer's rewrite of the claim through `edits`, or it is not counted as an edit. | 2026-12-28 |
| M2 (security review) | ADR-012: `create_manual` needs only `memory:propose`, so an organization `member` can add an active memory without `memory:approve`. | 2026-12-28 |
| M1 | `ImportJob.created_by` is `CASCADE`, so deleting a user also deletes the jobs and candidates they made in an organization space; the memories stay. `03-CONTRACTS.md` 3.8 says team data is untouched. | 2026-12-28 |
| DevOps, before R4 | The image build or a shared volume has to run `um_download_embedding_model` (about 90 MB) and set `RETRIEVAL_EMBED_MODEL_DIR` to a folder the `flobrain` user can read. | 2026-12-28 |
| DevOps | `main` bounds `tokenizers` below 1.0 since PR #420. VERIFY which version production ran before: with 1.0 or later, memories saved meanwhile are marked `failed` for indexing. `memory_reconcile --dry-run` counts them, without the flag it repairs them. | 2026-12-28 |
| Whoever manages the RDS databases, **before `0002` merges to `main`** | Can the application's user enable pgvector on staging and production? Queries in ADR-014. If not, an administrator runs `CREATE EXTENSION vector;` first. Otherwise `migrate` fails and stops every deploy. | 2026-12-28 |
| M4 | `core-backend-ci.yml` gained the job `test-postgres` in R3 part 2. It is your file: please review. | 2026-12-28 |
| M2, for R4 and R5 | Write vectors only for the version that was embedded, and use `hnsw.iterative_scan` in `vector_search` (0 of 3 own memories found without it). Both in `04-INTERFACES.md` section 8. | 2026-12-28 |

## Gotchas discovered

- `main` needs `livekit-api` and `nh3` since late December: run `pip install -r requirements.txt` after pulling, or nothing starts.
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
- PostgreSQL refuses to change the type of `subject`, `predicate`, `value` or `status` on `um_memories` while the generated `search` column uses them. Such a migration must drop `search` first and add it again.
- Three `flobrain.test_cors` tests take 30 s each on this machine; run them as separate processes.

## Next steps

1. Get PRs #440 and #441 merged.
2. Get pgvector confirmed on staging and production, then merge migration 0002.
3. Settle the account-deletion question with M2 before `UM_ENABLED` goes on.

## Added 2026-12-23

- The 18 December change requests are integrated (`00-shared/10-RETRIEVAL-PLAN.md`). My retrieval tasks are listed in `BRIEF.md` under "Added 2026-12-23". S1 work is unchanged.
- Next step after the three above:
4. After S1.1 merges: R3 (pgvector image, `embed()`, `rt_*` tables) behind vendor guards so SQLite CI stays green; then `um_import_legacy`.
