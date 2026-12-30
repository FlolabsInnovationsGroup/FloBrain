# M2 dependencies

## I need

| I need | From seat | By milestone | Until then I use (stub) |
|---|---|---|---|
| Scaffold merged (app registered, `api/envelope.py`, `UM_ENABLED`) | M1 | M1 (2026-12-16) | code against `04-INTERFACES.md`; tests import nothing from `universal_memory` that does not exist yet (pure dataclass tests) |
| `MemorySpace`, `CanonicalMemory`, `SourceEvidence`, `MemoryEvent` models | M1 | M2 (2026-12-18) | `tests/fakes.py::FakeSpaceRepository` behind the `SpaceRepository` protocol; in-memory lists for queryset logic tests |
| PRD confirmation of ADR-004 (V2), if the PRD ever arrives | M1 | n/a | ADR-004 is decided: implement against `teams.Team`/`TeamMember`; keep the repository protocol so a different org model is one class swap |
| `MemoryDomainService.update_memory`, `revoke_memory` for `PATCH`/`DELETE /memories/{id}/` | M1 | M2 | `tests/fakes.py::FakeDomainService` |
| Approved candidates producing memories, so S1.6 list/export have data | M3 (S1.5) | M4 (2026-12-30) | `tests/factories.py::memory(space=...)` creates `CanonicalMemory` rows directly in tests |
| `record_event` for `memory.exported` | M1 | M2 | no-op fake |
| `ArchiveManifest` produced by quarantine for S2.2 | M1 (S2.1) | M6 | build `ArchiveManifest` by hand over a temp dir of synthetic fixture files |
| `RetrievalService` to plug `SemanticIndex` into (S4.2) | M1 (S4.1) | M8 | unit-test `SemanticIndex.search` alone with `memory.testing.FakeEmbeddingFunction` and `IsolatedVectorStoreMixin` pattern |
| chroma topology in production (V6) | NEEDS DEVOPS | start of S4 | local `PersistentClient` at `MEMORY_VECTOR_DB_PATH`, collection `UM_VECTOR_COLLECTION` |

## I provide

| I provide | To seat | By milestone | Interface reference |
|---|---|---|---|
| `AuthContext`, `Scope`, `require_scope`, `AuthzError` classes | M1, M3, M4 | M1 + 1 day | `04-INTERFACES.md` section 3 |
| `resolve_personal_space`, `resolve_org_space`, `recheck` | M3 (views, workers), M1 (domain), M4 (tasks) | M2 | section 3 |
| `memories_qs`, `jobs_qs`, `candidates_qs`, `events_qs` | M3, M1 | M2 | section 3 |
| `api/scope.py::UMContextMixin`, `resolve_from_request` | M3, M1 | M1 + 1 day | section 3 |
| `tests/fakes.py::make_ctx`, `StaticScopeMixin`, `FakeSpaceRepository` | M3, M4, M1 | M1 + 1 day | section 9 |
| List, detail, search, export endpoints and `build_export` | S1 exit gate (M4 runs it), frontend | M5 | `03-CONTRACTS.md` sections 2.3 to 2.5, `04-INTERFACES.md` section 7 |
| `ChatGPTAdapter` and fixtures | M3 (batches), M4 (pipeline) | M6 | `04-INTERFACES.md` section 6 |
| `ClaudeAdapter` and fixtures | M1 (registry) | M7 | section 6 |
| `SemanticIndex.search`, indexing task, index removal on `memory.revoked` | M1 (retrieval ranking) | M8 | section 8 |
| Security review of sensitive PRs | all | continuous | `08-SECURITY.md` section 5 |

## Stubbing rule for my consumers

M3 and M4 construct contexts with `make_ctx(...)` and patch `UMContextMixin` with `StaticScopeMixin` in view tests. They never call `resolve_org_space` with real teams until my PR 2 merges, and they never reimplement a scope check locally.

## Added 2026-12-23 (retrieval tasks)

### I need

| I need | From | By milestone | Until then I use (stub) |
|---|---|---|---|
| `embed()` and the `rt_*` tables | M1 (R3) | M6 | `tests/fakes.py::FakeEmbed`; tests skip on SQLite |
| Buddy call token format, manifests and ceilings for `scope_from_call_token` | NEEDS BUDDY PLATFORM OWNER | M6 | `X-Buddy-Id` header accepted only when `DEBUG` is true; ceilings from a settings dict |
| `ContextGateway` to run the twelve access tests end to end | M3 (R9) | M6 | tests 1 to 9 run against `search.run` directly |

### I provide

| I provide | To | By milestone | Interface reference |
|---|---|---|---|
| `AuthContext` extension and the four scope builders | M3 (gateway, router), M4 (readers, history) | M6 | `04-INTERFACES.md` section 8 |
| `search.run`, `rrf`, `vector_search`, `keyword_search` | M3 (orchestrator), M4 (rerank input) | M6 | section 8 |
| The twelve access tests | all (CI gate) | M7 | `10-RETRIEVAL-PLAN.md` section 9 |
