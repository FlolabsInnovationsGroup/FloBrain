# M1 brief: Backend Technical Lead + Developer 1 (models, storage, schema, lifecycle, contracts)

Person: UNKNOWN (fill in). GitHub: UNKNOWN.

## Mission

Own the data model, the single canonical write path and the contracts the other three seats build against, so that by the S1 exit gate every memory operation has exactly one owning service and one schema. Decide the open ADRs fast, keep migrations additive, and review every shared-file PR the same day.

## Ordered task list

| Task ID | Title | Why in this order | Depends on | Blocks | Deliverables (roadmap, verbatim) | Acceptance criteria (roadmap, verbatim) |
|---|---|---|---|---|---|---|
| S0.1 | Inspect the Existing Django Backend | Done in `00-shared/01-REPO-MAP.md`; you ratify it on day one so nobody builds on a wrong assumption | none | S1.1 | Backend repository inventory. Existing architecture diagram. List of reusable components. Gap analysis between the existing backend and the memory architecture. List of files and modules likely to require modification. | The team can identify where the memory functionality should live in the existing backend. Existing authentication and organization permissions are documented. No duplicate service is proposed without justification. All architectural assumptions are supported by repository evidence. |
| S0.2 | Review and Pin Memory Contracts | Everyone codes against `03-CONTRACTS.md`; until you approve it every seat is building on a DRAFT | S0.1 | every first merge | Contract compatibility report. Approved API contract version. Database schema mapping. Updated implementation dependency map. Architecture Decision Records (ADRs) for unresolved design questions. | Backend developers use one agreed API contract. The database design has been compared with the actual existing database. Conflicting requirements have documented decisions. No developer independently changes shared authentication or canonical schema contracts. |
| S0.3 | Establish the Backend Module Boundaries | Fixes who writes what; the `FILES-I-OWN.md` files derive from it | S0.1 | S1.1 | Approved module structure. Service responsibility document. Import dependency rules. Initial development tickets. | Every memory operation has a clear owning service, and developers can implement separate tasks without creating competing sources of truth. |
| S1.1 | Implement Memory Database Models | Critical path: M2, M3, M4 switch from stubs to real models the day this merges | S0.1, S0.2 and S0.3 | S1.2, S1.3, S1.4, S1.5, S1.6 | Django models. Additive database migrations. Model validation. Database indexes and constraints. Model-level tests. Migration verification report. | The models can represent the approved canonical memory structure. Personal and organization records remain separated. Invalid ownership relationships cannot be created through normal application writes. Existing application migrations continue to work. Tests verify creation, updates, relationships, constraints, and deletion behavior. |
| S2.1 | Implement Secure Archive Upload and Quarantine | First S2 task; M2's adapter needs a safely extracted manifest | S1 import-job infrastructure | S2.2, S2.3 | Secure archive upload service. Quarantine handling. Archive validation. Upload failure reporting. Security tests. | Invalid and suspicious archives fail safely. Archive bombs and path traversal attempts are rejected. Untrusted archive content cannot execute application code. Uploads are associated with the correct user and memory space. |
| S3.1 | Establish a Reusable Provider Adapter Interface | Formalizes the `BaseMemoryAdapter` DRAFT you pin on day one, after one real adapter exists | S2 adapter implementation | S3.2, S3.3, S3.4 | Base adapter interface. Adapter registration mechanism. Adapter version management. Adapter contract tests. | A new provider can be integrated without modifying the canonical memory models or rewriting the extraction pipeline. |
| S3.4 | Integrate the Provider Capability Registry | Small; exposes adapter capabilities so the frontend stops hardcoding | S3.1 | frontend | Provider registry. Capability lookup service. API endpoint. Registry validation tests. | The frontend can accurately determine which provider import methods are currently supported, without claiming unsupported native memory integrations. |
| S4.1 | Implement the Memory Retrieval Service | The shared retrieval layer every consumer uses; needs S1 storage and authz | S1 canonical storage and S1 authorization | S4.2, S4.3 | Retrieval domain service. Search interface. Authorization-aware filtering. Result ranking. Retrieval tests. | Unauthorized memory never appears in retrieval results. Deleted or revoked memory is excluded. Results remain scoped to the requested context. Retrieval returns evidence references. Result limits and token budgets are enforced. |

Not scheduled this cycle (documented in cycle 2, after the first version ships; see `00-shared/10-RETRIEVAL-PLAN.md` section 13), default yours: S5.1, S5.4 (with M3), S6.1, S7.1 (with M2), S7.3 (`NEEDS DEVOPS`), S8.1.

## Your first PR (small, mergeable, unblocking)

`feat/memory-s0-scaffold`, cut from `origin/main`, target `main`:

1. `flobrain-core/backend/universal_memory/apps.py` (`UniversalMemoryConfig`, `default_auto_field = BigAutoField`), `__init__.py` already exists with the test skeletons.
2. `universal_memory/urls.py` with `urlpatterns = []` behind `UM_ENABLED` (ADR-010).
3. `flobrain/settings.py`: `"universal_memory"` appended to `INSTALLED_APPS`; `UM_ENABLED` and the `UM_*` settings from `03-CONTRACTS.md` section 8 next to the `MEMORY_*` block; matching `.env.example` lines.
4. `flobrain/urls.py`: `path("api/v2/", include("universal_memory.urls"))`.
5. `flobrain-core/backend/CLAUDE.md` copied from `00-shared/CLAUDE.md`.
6. The pack (`docs/features/universal-memory/`) and the test skeletons (`flobrain-core/backend/universal_memory/tests/`) committed, so they reach `main` first. No CI change: PRs to `main` already trigger `Core Backend CI`.
7. `universal_memory/adapters/base.py` with the dataclasses and `BaseMemoryAdapter` from `04-INTERFACES.md` section 6, no implementation.

No models yet. CI must show `manage.py check` clean and the skeleton tests skipping. This PR is what lets M2, M3 and M4 open theirs.

Your second PR is S1.1: `feat/memory-s1-1-core-models`, models exactly as `03-CONTRACTS.md` section 3, one migration `0001_initial`, `admin.py`, `services/domain.py` with `MemoryDomainService` (approve, create_manual, update, revoke, supersede), `events/emit.py::record_event`, `policies/defaults.py`, and the S1.1 tests un-skipped.

## Security negative tests you own (roadmap 16.4)

| # | Test | Module |
|---|---|---|
| 7 | Malicious archive attempts path traversal. | `universal_memory/tests/test_sec_negative.py::test_07_archive_path_traversal` |
| 8 | Archive contains oversized or suspicious compressed content. | `test_sec_negative.py::test_08_archive_bomb_rejected` |
| 13 | Concurrent updates use stale versions. | `test_sec_negative.py::test_13_stale_version_update_rejected` |

Plus `test_s1_1_models.py::test_event_payload_refuses_values` (audit payload rule).

## E2E flows you contribute to (roadmap 16.5)

- Flow A (basic import): the canonical commit and the stored record. You fix domain-service defects found by M4's run.
- Flow B (provider archive): quarantine and validation steps (S2.1).
- Flow C (AI retrieval): the retrieval service (S4.1).
- Flow D (deletion): not this cycle; your `revoke_memory` is the "immediate retrieval revocation" step it will use.

## Lead duties that are not tasks

- ADR-001 to ADR-012 are decided (2026-12-14). Reopen one only with a new entry in `00-shared/07-DECISIONS-NEEDED.md` and a note in `00-shared/STATE.md`.
- Review every PR that touches a two-approval file (`05-CONVENTIONS.md` section 6) the same day.
- At milestones M2, M5, M6, M7, M8: confirm `main` is green, update `00-shared/STATE.md`; at M5 decide how `UM_ENABLED` is turned on (ADR-010).
- Chase `NEEDS DEVOPS` items V5 and V6 (quarantine storage, chroma location).

## Added 2026-12-23: retrieval tasks (the 18 December change requests)

Source and full mapping: `00-shared/10-RETRIEVAL-PLAN.md`. S4.1 (retrieval service) is now realised by R3 to R5 and your role in it is design review; the roadmap acceptance criteria for S4.1 still apply.

| Task | Title | Why in this order | Depends on | Blocks | Done when (guide) | Size |
|---|---|---|---|---|---|---|
| R0 | Decisions of the guide's page 4 recorded (ADR-013 to 022) and countersigned by the platform owner | nothing after R3 starts before R0 is closed | none | R3 onward | a signed list | S |
| R3 | pgvector image, `CREATE EXTENSION`, `embed()`, the three `rt_*` tables, `embedding` and `search` on `um_memories`, `AIModel.context_window` | the store every R-task builds on; can run beside S1 | R0, S1.1, `NEEDS DEVOPS` | R4, R5, R10 | tables rebuild from their sources | M |
| R4 (legacy move) | `um_import_legacy`: `MemoryNode` to the personal space through the domain service, repeatable by `content_hash` | needed before the flag can switch chat to the new store | R3, S1.1 | R9 switch | counts match the old store | S |
| R10 | OKF ingest: `okf_ingest`, one chunk per `##`, labels to filters, rebuild from files | after the store; blocked on ADR-020 | R3, ADR-020 | C44 | one file edit re-indexes one file | M |
| R12 | Remove ChromaDB, `MEMORY_VECTOR_*`, the vector code in `memory/tier_2.py`, the four dead modules; retire the old recall | last; two weeks after `RETRIEVAL_V2` is on | everything | | chromadb is out of the requirements | M |

Also yours: adding the S1.1 columns of `03-CONTRACTS.md` section 9.1 (`data_class`, `category`, `proposed_by_buddy`, `room` kind, `native_capture` method) to migration 0001 if it has not merged, else 0002.
