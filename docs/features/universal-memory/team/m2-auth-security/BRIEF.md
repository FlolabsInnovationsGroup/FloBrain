# M2 brief: Backend Developer 2 + Security/Privacy Engineer (authorization, security, provider adapters, privacy)

Person: UNKNOWN (fill in). GitHub: UNKNOWN.

## Mission

Make it impossible for a request, a worker or a model output to read or write memory outside the caller's authorized space, and give every other seat one `AuthContext` and one set of scoped querysets to build on. Then own the provider adapters and the security review of every sensitive PR.

## Ordered task list

| Task ID | Title | Why in this order | Depends on | Blocks | Deliverables (roadmap, verbatim) | Acceptance criteria (roadmap, verbatim) |
|---|---|---|---|---|---|---|
| S1.2 | Implement Personal and Organization Memory Authorization | Every view and worker needs `AuthContext` first; you can build and test it against fakes before models land | S1.1 and the approved S0 authorization decisions | S1.3, S1.5, S1.6, S4.1 | Personal and organization permission services. DRF permission classes or existing equivalent. Scope-aware querysets. Authorization tests. | Personal users cannot read organization memory without authorization. Organization members cannot access unrelated organizations. Users cannot change ownership by modifying request bodies. Background jobs cannot bypass the original scope. Access revocation takes effect on subsequent operations. |
| S1.6 | Implement Basic Memory Retrieval and Export | Listing, filtering, search and export close the S1 exit gate; they sit directly on your scoped querysets | S1.1, S1.2 and S1.5 | S1 exit gate | Memory list API. Memory detail API. Basic filtering and search. JSON export service. Export tests. | A user can create, approve, retrieve, and export a memory without requiring a provider-specific archive import. |
| S2.2 | Develop the ChatGPT Import Adapter | First real provider; built against the pinned `BaseMemoryAdapter` and synthetic fixtures | S2.1 and normalized source-record contract | S2.3, S2.4 | ChatGPT adapter. Versioned parser. Normalized conversation output. Parser diagnostics. Realistic fixture dataset. | Supported archive fixtures parse correctly. Conversation ordering is preserved. User and assistant messages remain distinguishable. Unsupported formats fail clearly. Parser tests cover malformed and incomplete archives. |
| S3.2 | Implement the Claude Adapter | Second adapter; proves S3.1's interface holds | S3.1 | S3.4 | Claude adapter. Validated archive fixtures. Parser tests. Capability registry entry. | Validated Claude fixtures produce the expected normalized records and unsupported formats fail without corrupting import jobs. |
| S4.2 | Implement Semantic Memory Search | Extends your S1.6 search with the chroma pattern once S4.1 exists | S4.1 (retrieval service) | S4.3 | Embedding integration. Memory indexing process. Semantic retrieval implementation. Index synchronization tests. Retrieval evaluation dataset. | Semantic search retrieves relevant authorized memories and cannot expose content from another user or organization. |

Not scheduled this cycle (documented in cycle 2, after the first version ships; see `00-shared/10-RETRIEVAL-PLAN.md` section 13), default yours: S5.2, S5.5, S6.2, S7.1 (with M1), S7.4, S8.2.

## Your first PR (small, mergeable, unblocking)

`feat/memory-s1-2-authz`, cut from `origin/main`, target `main`, opened the day M1's scaffold merges (code it the same day against the interface):

1. `universal_memory/services/authz.py`: `AuthContext`, `Scope` constants, `AuthzError` hierarchy, `require_scope`, role-to-scope mapping, `resolve_personal_space`, `resolve_org_space`, `recheck`, and the four `*_qs` helpers, all exactly as `04-INTERFACES.md` section 3. Until M1's models merge, `resolve_*` and `*_qs` call a `SpaceRepository` protocol; `tests/fakes.py::FakeSpaceRepository` is the day-one implementation and `OrmSpaceRepository` lands in PR 2.
2. `universal_memory/api/scope.py`: `resolve_from_request`, `UMContextMixin` mapping `NotAuthenticated` to 401, `NotAMember` to 404, `ScopeDenied` to 403 through `api/envelope.py`.
3. `universal_memory/tests/test_s1_2_authz.py`: un-skip the three criteria you can prove with fakes (personal cannot read org, member cannot access unrelated org, revocation applies on next request). The other two stay skipped until PR 2.

PR 2 (after M1's models): `OrmSpaceRepository`, `get_or_create` of personal and organization spaces, worker `recheck()` test, body-ownership test, and `tests/fakes.py::make_ctx` for everyone.

## Security negative tests you own (roadmap 16.4)

| # | Test | Module |
|---|---|---|
| 1 | User A attempts to read User B's memory. | `test_sec_negative.py::test_01_cross_user_memory_read` |
| 2 | User attempts to access an unauthorized organization. | `test_02_unauthorized_org_access` |
| 4 | Caller attempts to elevate its own permissions. | `test_04_privilege_escalation_via_body` |
| 5 | External client attempts a write using read-only credentials. | `test_05_external_readonly_write` (S6, stays skipped this cycle) |
| 6 | Revoked user attempts retrieval. | `test_06_revoked_user_retrieval` |
| 12 | Deleted memory remains in a search index or cache. | `test_12_deleted_memory_absent_from_index_and_cache` (queryset part in S1.6, index part in S4.2) |
| 15 | Revoked browser grants attempt to submit queued captures. | `test_15_revoked_browser_grant` (S8, stays skipped this cycle) |

## E2E flows you contribute to (roadmap 16.5)

- Flow A (basic import): the "Memory retrieved" step through your list and detail API (S1.6).
- Flow B (provider archive): "Provider adapter" and "Normalized conversations" steps (S2.2).
- Flow C (AI retrieval): "Authorization" and the semantic ranking input (S1.2, S4.2).
- Flow D (deletion): you own the module `test_e2e_flow_d_deletion.py`; passable from S7.4, not this cycle.

## Security reviewer duties

You review, with the checklist in `08-SECURITY.md` section 5, every PR touching authentication, permissions, deletion, external model calls or browser capture (roadmap 15.4). In S1 that is M3's import and review APIs, M4's extraction client, and M1's domain service. Same-day turnaround.

## Added 2026-12-23: retrieval tasks (the 18 December change requests)

Source and full mapping: `00-shared/10-RETRIEVAL-PLAN.md`. S4.2 (semantic search) is realised by R4 and R5 on pgvector, not Chroma (ADR-014); the roadmap acceptance criterion for S4.2 still applies.

| Task | Title | Why in this order | Depends on | Blocks | Done when (guide) | Size |
|---|---|---|---|---|---|---|
| R4 (index) | Memories index on pgvector: embedding worker after commit, revoke clears `embedding` and `search` in the same change | first thing that makes the new store searchable | R3, S1.1 | R5 | counts match the old store | M |
| R5 | Hybrid search: vector and keyword per query with filters in the SQL, RRF merge, keyword-only fallback | the search every reader uses | R3 | R6, R7 | exact and meaning hits both found | M |
| R9 (scope, matrix, tests) | `AuthContext` extension (`reader`, `room_id`, `buddy_id`, `purpose`, `ceiling`, `memory_on`), the four scope builders, the access matrix as SQL filters, the twelve access tests | authorization is yours; the gateway (M3) and readers (M4) call your scope | R4, S1.2 | buddy teams | twelve access tests green | L |
| R11 (deletion) | Delete means every copy: memory delete clears vectors, summaries and chunks by source id; account deletion clears all four indexes (`users/views.py` hook, two approvals) | pulls S7.4 forward | R4, R9 | | after a delete, neither search returns the item | M |
