# M2 STATE (living)

Read this first every session. Update it before you stop. Commit it with the code.

## Current task

- Roadmap ID: S1.2 (authorization), PR 1 against fakes.
- Branch: `feat/memory-s1-2-authz` (not yet created; cut from `origin/main`).
- Started on: 2026-12-15 (planned).

## Last green run

- Command: `python manage.py test universal_memory -v 2` (pack generator, 2026-12-14 and 2026-12-23, Python 3.12 venv, `DB_ENGINE=sqlite`, `CHANNEL_LAYER=inmemory`)
- Result: `Ran 128 tests in 0.119s  OK (skipped=127)` (2026-12-23 run after adding the R-task skeletons; the 2026-12-14 run was `Ran 78 tests  OK (skipped=77)`). My modules (`test_s1_2_authz.py`, `test_s1_6_retrieval_export.py`, `test_s2_2_chatgpt_adapter.py`, `test_s3_2_claude_adapter.py`, `test_s4_2_semantic_search.py`, `test_e2e_flow_d_deletion.py`, my seven functions in `test_sec_negative.py`) all skip.

## Done since last merge

- Nothing. Pack read.

## Decisions made in this seat

- 2026-12-14 (decided with ADR-004): scopes are `memory:read|search|propose|update|delete|approve|export|admin`; role mapping lead=all, member=read/search/propose/export, intern=read/search (`03-CONTRACTS.md` section 2). Binding per ADR-004.
- 2026-12-14 (decided, ADR-008): foreign org or memory returns 404 at the API edge (`NotAMember` to 404), scope failures 403.

## Open questions / blocked on

| Who | What | Since |
|---|---|---|
| M1 | scaffold merged so `api/envelope.py` exists | 2026-12-14 |
| PRD owner | V2: are organizations Teams in the PRD? | 2026-12-14 |

## Gotchas discovered

- `users/permissions.py` documents that DRF authentication classes are configured but unused; `request.user` is `AnonymousUser` on every request. Use `api_support.authenticate`.
- `teams/views.py` returns the legacy `{"error": ...}` envelope; we use `{"detail", "code"}` per `03-CONTRACTS.md` 1.1; do not copy its responses.
- `TeamMember` has no "active" flag; revocation is row deletion. `recheck()` must query the row, not a cached membership.
- chroma `where={"o_id": ...}` filtering in `memory/tier_2.py:91` is a ranking optimization, not authorization; S4.2 must still re-join to SQL.

## Next steps

1. Day one: create the branch, write `services/authz.py` and `api/scope.py` exactly as `04-INTERFACES.md` section 3 with `FakeSpaceRepository`.
2. Un-skip and pass `test_personal_user_cannot_read_org_memory`, `test_member_cannot_access_unrelated_org`, `test_revocation_applies_on_next_request`; open PR 1 with pasted output.
3. After M1's models merge: `OrmSpaceRepository`, the two remaining S1.2 tests, `make_ctx` in `tests/fakes.py`; then start S1.6 `services/queries.py`.

## Added 2026-12-23

- The 18 December change requests are integrated (`00-shared/10-RETRIEVAL-PLAN.md`). My retrieval tasks are listed in `BRIEF.md` under "Added 2026-12-23". S1 work is unchanged.
- Next step after the three above:
4. After R3 lands: R4 memories index on pgvector and R5 hybrid search with `FakeEmbed`; extend `AuthContext` for R9 as soon as S1.2 PR 2 is merged.
