# 07 Decisions needed

One ADR per unresolved question. Status values: `OPEN`, `DECIDED <date>`, `SUPERSEDED`. The lead (M1) decides unless stated. Record the decision inline under "Decision" and copy a one-liner to `00-shared/STATE.md`.

Deadline convention: "day one" is 2026-12-15. ADR-001 to ADR-012 were decided on 2026-12-14 (ADR-005 later superseded by ADR-014); ADR-013 to ADR-018 were decided on 2026-12-23 when the 18 December change requests were integrated; ADR-019 to ADR-022 are OPEN and owned outside the four seats. the "Decision:" lines below are binding. Reopen one only with a new entry and a note in `00-shared/STATE.md`. ADR-023 is PROPOSED (2026-12-28).

---

## ADR-001 Integration branch and PR target

Status: DECIDED 2026-12-14 (lead). Decider: M1.

Context: `CONTRIBUTING.md:21` and `docs/ENGINEERING_HANDBOOK.md:30` say PRs target `development`. The last 15 merged PRs (386 down to 364, checked with `gh pr list --state merged` on 2026-12-14) all have base `main`. `origin/development` last moved 2026-10-30 and is 579 commits behind `origin/main`. `core-backend-ci.yml:5, 10` triggers only on `main` and `development`.

Options:
1. Cut `feat/universal-memory` from `main`; seats PR into it; M1 PRs it into `main` at milestones. Add `feat/universal-memory` to the CI trigger lists.
2. Each seat PRs straight into `main` behind `UM_ENABLED=False`. No integration branch.
3. Revive `development` as the docs say.

Recommendation: option 1. It matches reality (`main` is the integration target), keeps four seats' half-finished slices off `main` until the S1 exit gate, and costs one CI config line. Option 2 is acceptable if the lead prefers trunk-based work; option 3 is not, `development` would need a 579-commit catch-up and nobody uses it.

Blocked until decided: every branch name, every PR, the CI change in the scaffold PR.

Decision: **Option 2, trunk-based.** Every seat clones the GitHub repo, branches `feat/memory-<task-id>-<desc>` from `origin/main` as it is today, extracts the lead's bundle (pack plus test skeletons) into that working copy, and opens PRs against `main`. No integration branch. The feature stays dark behind `UM_ENABLED=False` (ADR-010). CI needs no change because PRs to `main` already trigger it. Pack files reach `main` with the first merged PR; identical copies in other branches merge without conflict.

---

## ADR-002 Extend the existing `memory` app or build beside it

Status: DECIDED 2026-12-14 (lead accepted the recommendation). Decider: M1. Deadline: day one.

Context: the existing `memory/` app is live chat recall (`brain/views.py:162-217`) and account-deletion cleanup (`users/views.py:314`). Its `MemoryNode` is a flat node with a string `owner_id`, tiers and weighted links (`memory/models.py`). The roadmap's domain is spaces, canonical claims, evidence, candidates, jobs and events (S1.1). Full inventory in `01-REPO-MAP.md` section 3.

Options:

| Option | What it means | Pros | Cons |
|---|---|---|---|
| A. Extend `memory/` | add six models to `memory/models.py`, new modules under `memory/` | one app, one settings namespace, direct reuse of `tier_2` chroma code | `memory/models.py` and `memory/tests.py` become hot shared files for four seats; `memory/tests.py:24-29` asserts the app has no other `test*.py` files and a `memory/tests/` package would clash with `memory/tests.py`; `MemoryNode.owner_id` is a string, not an FK, so the two ownership models would coexist in one app; four dead modules (`embedding_service.py`, `hybrid_retrieval_service.py`, `knowledge_graph_service.py`, `workflow_service.py`) import packages not in `requirements.txt`; migration ordering couples UM to the legacy app |
| B. New app `universal_memory/` beside it | roadmap module layout under a new app label; reuse by import or copy of patterns only | clean ownership boundaries (one `tests/` package, per-seat modules), no risk to live chat recall, additive migrations in a fresh namespace, explicit bridge points (S4.4 hook, S7.4 account deletion) | two "memory" concepts in the codebase until the legacy app is retired or bridged; one more `INSTALLED_APPS` entry; settings prefix `UM_` beside `MEMORY_*` |
| C. Replace `memory/` | migrate `MemoryNode` into `CanonicalMemory` | one model | out of scope; breaks chat recall; needs a data migration nobody has asked for |

Recommendation: **B**. The deciding evidence is the test-module constraint and the fact that the old app is live; the roadmap's principle A ("do not introduce a separate application") concerns a separate deployable or database, which B does not do. Name: `universal_memory` (matches `docs/features/universal-memory/`), tables `um_*`, settings `UM_*`. The legacy app is renamed in conversation only ("chat recall store") and left untouched in S1 to S4; S4.4 decides whether `_build_memory_message` reads from UM as well as, or instead of, `MemoryNode`.

Blocked until decided: `03-CONTRACTS.md` section 3, M1's scaffold PR, the location of the test skeletons (already placed under `universal_memory/tests/`; moving them is a one-commit change if the lead picks A).

Decision: **Option B.** New Django app `universal_memory` beside the legacy `memory/` app; tables `um_*`, settings `UM_*`; the legacy app is untouched in S1 to S4; S4.4 decides how `brain/views.py` recall bridges to it.

---

## ADR-003 Extraction LLM path

Status: DECIDED 2026-12-14 (lead accepted the recommendation). Decider: M1 with M4. Deadline: before S1.4 PR 2 (M4's first PR uses the fake client).

Context: the only model-call path is `brain/llm/multimodal_adapter.py` to `MULTIMODAL_SERVICE_URL/process` (or `/invoke` with `USE_CREDENTIALED_LLM`). It flattens messages into one `text_input` string and returns free text in `LLMResult.generated_response`. There is no JSON mode, no schema parameter, no model selection beyond an optional `model` string. `model_registry.AIModel` is a catalogue, not a router (`model_registry/models.py`, `views.py`).

Options:
1. Wrap the multimodal adapter: `MultimodalExtractionClient.complete_json` builds a strict JSON prompt, parses and validates the response, retries once on invalid JSON. VERIFY: the worker's model can follow a JSON-only instruction reliably.
2. Add a direct provider SDK (OpenAI/Anthropic) to `requirements.txt` for extraction. New dependency, new secret, bypasses the credentialed path in `keys/`.
3. Extend the multimodal worker with a `/extract` endpoint that enforces JSON. Changes a service outside this repo (`NEEDS DEVOPS` and the worker's owner).

Recommendation: option 1 for S1, behind the `ExtractionModelClient` protocol so options 2 or 3 can replace it without touching the pipeline. M4 measures invalid-JSON rate on the golden set and reports in `STATE.md`; if above 5%, escalate to option 3.

Blocked until decided: M4's second PR (real client). Not blocked: everything with `FakeExtractionClient`.

Decision: **Option 1.** `MultimodalExtractionClient` wraps `brain.llm.get_llm_adapter()` behind the `ExtractionModelClient` protocol; the backend parses and schema-validates the JSON; tests use `FakeExtractionClient`. M4 verifies the worker's strict-JSON rate on the golden set (V1); above 5% invalid, escalate to option 3.

---

## ADR-004 Organization model source of truth

Status: DECIDED 2026-12-14 (lead accepted the recommendation). Decider: M1 with M2. Deadline: before S1.2 PR 2 (real models).

Context: the roadmap needs `/api/v2/orgs/{org_id}/memory/` with membership and role checks. The repo has no `Organization` model (grep "organization" finds nothing in code). Membership models that exist: `teams.Team`/`TeamMember` with roles `lead`, `member`, `intern` (`teams/models.py`), used for access by `vault`, `leadership`, `activity`; and `users.Group`/`UserGroup` with a parent hierarchy and billing (`users/models.py:222-262`), used by nothing in the inspected views.

Options:
1. `teams.Team` is the organization; `org_id` is the Team integer pk; roles map to scopes as in `03-CONTRACTS.md` section 2.
2. `users.Group` is the organization (UUID pk, hierarchy).
3. Create a new `Organization` model in UM with explicit membership and grants.

Recommendation: option 1. Teams are what the product uses for access today and `TeamMember.role` is enough for S1; object-level grants arrive in S7.5 on `MemorySpace.access_policy`. VERIFY against the PRD: if it defines organizations as UUID entities with their own membership, revisit. Note the `on_delete` question in `03-CONTRACTS.md` section 3.8 (Team deletion cascading an org space vs `PROTECT`).

Blocked until decided: `MemorySpace.owner_team` FK target, URL converter `<int:org_id>`.

Decision: **Option 1.** `teams.Team` is the organization; `org_id` is the Team integer pk; scopes derive from `TeamMember.role` (lead all; member read/search/propose/export; intern read/search) plus `MemorySpace.access_policy` overrides. Revisit only if the PRD defines organizations differently (V2).

---

## ADR-005 Vector store for semantic search (S4.2)

Status: SUPERSEDED 2026-12-23 by ADR-014 (pgvector). Kept for the record. Decider: M1 with M2. Deadline: start of S4.

Context: chromadb `PersistentClient` on a local path with a server-side embedding function is live (`memory/tier_2.py:20-37`, `settings.py:348-355`). It is single-node disk storage; `MEMORY_VECTOR_DB_PATH` defaults to `/app/vector_db`. Multi-worker deployments need a shared or client-server chroma, or pgvector.

Options:
1. Reuse chromadb with a separate collection `flobrain_um_memory_v1` and metadata `{space_id, status}`; same embedding function.
2. pgvector in Postgres (new extension, `NEEDS DEVOPS`, new dependency).
3. Defer semantic search; text search only until S5.

Recommendation: option 1 for S4, with the collection and client factored behind `services/semantic.py` so pgvector can replace it. Authorization is never based on vector metadata; every hit is re-joined to `memories_qs(ctx)` (`04-INTERFACES.md` section 8). Raise the single-node limitation with DevOps now.

Decision: **Option 1.** Reuse chromadb with a separate collection `flobrain_um_memory_v1`, same server-side embedding function, behind `services/semantic.py`; every hit re-joined to `memories_qs(ctx)`; raise the single-node limitation with DevOps (V6).

---

## ADR-006 Idempotency key mechanism (S1.3)

Status: DECIDED 2026-12-14 (lead accepted the recommendation). Decider: M1 with M3. Deadline: before S1.3 PR 1.

Context: the repo has no idempotency mechanism (grep "idempot" finds only docstrings). Roadmap S1.3 acceptance: "Duplicate requests with the same idempotency key do not create duplicate jobs."

Options:
1. Header `Idempotency-Key` (1 to 128 chars), stored on `ImportJob.idempotency_key`, unique per `(created_by, key)`; same key and same body fingerprint returns the existing job with 200; same key and different body returns 409 `idempotency_conflict`. No expiry in S1.
2. Body field `client_request_id`.
3. Content-hash dedup only (no client key).

Recommendation: option 1 (PROPOSED in `03-CONTRACTS.md`). Header is what the OpenAPI file most likely specifies; VERIFY when it arrives. Option 3 is added anyway at the candidate level via `dedup_key`.

Decision: **Option 1.** `Idempotency-Key` header (1 to 128 chars) stored on `ImportJob.idempotency_key`, unique per `(created_by, key)`; same key and same body fingerprint returns the existing job with 200; same key and different body returns 409 `idempotency_conflict`; no expiry in S1.

---

## ADR-007 Raw archive and raw text retention default (S1.3, S2.1)

Status: DECIDED 2026-12-14 (lead accepted the recommendation). Decider: M1 with M2 (privacy). Deadline: before S1.3 PR 2.

Context: roadmap S2.1 says the backend records whether raw archive retention is enabled per policy; S5.3 says do not promise reconstruction of deleted evidence. Nothing in the repo retains uploads beyond `MEDIA_ROOT` files.

Options:
1. Default `retain_raw_archive=False`: `ImportJob.input_text` is blanked and quarantine objects deleted when the job reaches a terminal state; evidence `quote` excerpts are kept on `SourceEvidence`.
2. Default retain for 30 days.
3. Default retain indefinitely.

Recommendation: option 1. Least data at rest, consistent with "privacy before model processing". Users who want re-extraction re-import.

Decision: **Option 1.** `retain_raw_archive=False` by default; `ImportJob.input_text` is blanked and quarantine objects deleted when a job reaches a terminal state; evidence `quote` excerpts stay on `SourceEvidence`.

---

## ADR-008 Error envelope for V2 memory routes

Status: DECIDED 2026-12-14 (lead accepted the recommendation). Decider: M1 with M3. Deadline: before any API PR.

Context: two conventions coexist: legacy `{"error": ..., "details": ...}` (`memory/views.py`, `users/views.py`, `teams/views.py:56-58`) and V2 `{"detail": ...}` (`flobrain/api_support.py:27-35`, `vault/views.py:127`, `time_tracking/timer.py:175` adds `code`).

Recommendation: `{"detail", "code", "errors"?}` as in `03-CONTRACTS.md` section 1.1, because the V2 helpers already produce `detail` and the roadmap requires machine-readable error envelopes (16.2). PROPOSED; the OpenAPI file wins if it differs.

Decision: `{"detail", "code", "errors"?}` as in `03-CONTRACTS.md` section 1.1, built on `api_support`'s `detail`; the OpenAPI file wins if it ever arrives and differs (V3).

Note 2026-12-28: `flobrain/api_errors.py` arrived on `main` on 2026-12-18 with a different shape for validation errors (bare fields, no `detail` or `code`). The decision stands for Universal Memory routes; `api/envelope.py` builds on `api_errors.error_response`.

---

## ADR-009 Stages in scope and cycle length

Status: DECIDED 2026-12-14 (lead accepted the recommendation). Decider: M1. Deadline: day one.

Context: the lead's decisions section was empty. This pack schedules S0 to S4 and proposes dates in `02-TEAM-PLAN.md` section 5 with the S1 exit gate on 2027-01-08 because the second week is a holiday week.

Recommendation: confirm S0 to S4 as the cycle, S1 exit gate as the first hard date, S5 to S8 documented only.

Decision: S0 to S4 are this cycle; S5 to S8 documented only. Dates as in `02-TEAM-PLAN.md` section 5: scaffold 16 Dec, models 18 Dec, authz and jobs 22 Dec, paste-to-memory slice 30 Dec, S1 exit gate 8 Jan 2027.

---

## ADR-010 Feature flag for dark launch

Status: DECIDED 2026-12-14 (lead accepted the recommendation). Decider: M1. Deadline: scaffold PR.

Context: merges to `main` before the S1 exit gate would expose half-built routes. `MEMORY_RECALL_ENABLED` (`settings.py:362`) is a precedent for a kill switch.

Recommendation: `UM_ENABLED` (default `False`) read in `universal_memory/urls.py`; when false, `urlpatterns = []` so routes 404. Tests set it true via `override_settings`.

Decision: `UM_ENABLED` setting, default `False`, read in `universal_memory/urls.py`; when false `urlpatterns = []` so routes 404; tests set it true with `override_settings`; turned on in the environment at the S1 exit gate.

Correction 2026-12-28: `override_settings(UM_ENABLED=True)` alone does not work, because Django reads `urlpatterns` once, at import. API tests use `@override_settings(ROOT_URLCONF="universal_memory.urls_testing")`, which mounts the same `routes` list. Nothing else in the decision changes.

---

## ADR-011 Team deletion behaviour for organization spaces

Status: DECIDED 2026-12-14 (lead accepted the recommendation). Decider: M1 with M2. Deadline: before S1.1 PR.

Context: `03-CONTRACTS.md` 3.8. Roadmap S7.5 says organization-owned records may need to be preserved on membership changes; it does not say what happens when the organization itself is deleted.

Options: `CASCADE` (simple, matches `vault.VaultDocument.team` in `vault/models.py:19`) or `PROTECT` (forces an explicit orchestration before a team can be deleted).

Recommendation: `PROTECT` plus a documented admin procedure, because memory is user data with retention obligations. Accept `CASCADE` if the lead wants zero friction for team cleanup in this cycle.

Decision: `PROTECT` on `MemorySpace.owner_team`; deleting a Team with an organization memory space requires an explicit admin procedure (documented with S7.5), never a cascade.

---

## ADR-012 Manual memory creation path

Status: DECIDED 2026-12-14 (lead accepted the recommendation). Decider: M1 with M3. Deadline: before S1.5 PR.

Context: roadmap S1.3 lists "Manual memory creation" as an import method and principle D says candidates must not auto-commit "where user review or policy approval is required". A user typing a memory by hand is explicit and already reviewed.

Recommendation: `POST {p}/memories/` creates a `manual` job and one `explicit` candidate and approves it as the caller inside one transaction (`04-INTERFACES.md` section 2 `create_manual`). One write path; the event trail shows job, candidate and approval. PROPOSED.

Decision: `POST {p}/memories/` creates an `ImportJob(method="manual")`, one `MemoryCandidate(claim_type="explicit")`, and approves it as the caller in the same transaction through `MemoryDomainService.create_manual`; one write path, full event trail.

---

## VERIFY list (items this pack could not settle from evidence)

| # | Item | Who checks | How |
|---|---|---|---|
| V1 | Whether the multimodal worker returns strict JSON when asked (ADR-003) | M4 | call `/process` with a JSON-only prompt on the golden set; record the invalid rate |
| V2 | Whether the PRD defines organizations as Teams or as a separate entity (ADR-004) | M1 | read PRD v1.2 when available |
| V3 | Whether the OpenAPI file uses `Idempotency-Key` and the `{detail, code}` envelope (ADR-006, ADR-008) | M1, M3 | read the OpenAPI file when available |
| V4 | Closed: PRs target `main`, which already triggers `core-backend-ci.yml` | M4 | confirm the first PR shows a `Core Backend CI` run |
| V5 | Where quarantine objects live in production (local disk vs S3 bucket) | NEEDS DEVOPS | ask DevOps; `memory/tier_3.py` shows S3 is reachable from the app |
| V6 | Whether chroma on `/app/vector_db` is shared between web and celery containers in production (ADR-005) | NEEDS DEVOPS | check the deployment; `docker-compose.yml` mounts `.:/app` for both, which is local only |
| V7 | Whether the Flo Router and Buddies have a backend owner outside this team (S4.4 collaboration) | M1 | ask the lead; `brain/views.py` is the only candidate in this repo |
| V8 | Python 3.12 vs 3.11: all requirements install on 3.12 (verified 2026-12-14 on Windows), but CI is 3.11 | M4 | keep 3.11 as the reference |

---

## ADR-013 to ADR-022: the 18 December change requests

Source: `docs/features/universal-memory/changes-2026-12-18/`. Full reasoning and the mapping of all 52 changes: `00-shared/10-RETRIEVAL-PLAN.md`. Summaries here so this file stays the single index.

## ADR-013 One app, retrieval as a subpackage

Status: DECIDED 2026-12-23 (lead). Context: the guide proposes a second app `retrieval/`. The same four seats build it, so a second app would mean a second migrations folder and a second owner map for no gain. Decision: `universal_memory/retrieval/` (orchestrator, router, search, rerank, budget, history, embeddings, indexes, okf). Tables may use the `rt_` prefix.

## ADR-014 pgvector replaces ChromaDB (supersedes ADR-005)

Status: DECIDED 2026-12-23 (lead). Context: Chroma is a per-machine folder (V6), filters cannot live in SQL, and the new store has no code yet. Decision: Postgres with pgvector for every new index; image `pgvector/pgvector:pg15`; `CREATE EXTENSION IF NOT EXISTS vector` in a migration; 384-dim embeddings kept; generated `tsvector` with GIN; HNSW cosine. The legacy `memory/` app keeps Chroma until R12. `NEEDS DEVOPS` for staging, production and CI. Blocked until DevOps confirms: R3.

## ADR-015 One read path, legacy move, retirement date

Status: DECIDED 2026-12-23 (lead). Decision: from R9 the main chat recalls only through the gateway from the new store, behind `RETRIEVAL_V2` (default off). `um_import_legacy` moves `MemoryNode` rows once (skipping `is_excluded` and superseded rows; `content_hash` makes it repeatable; moved rows arrive `active`, `user_confirmed`, `data_class` D2, `category` "Other", since 2026-12-30). The old store is read-only from the moment the move starts. The old recall and app are removed in R12, two weeks after the flag is on in production.

## ADR-016 Retrieval before imports

Status: DECIDED 2026-12-23 (lead). Decision: order S1, then S4 realised as R1 to R9, then R10 and R11, then S2 and S3, then R12. Milestones in `10-RETRIEVAL-PLAN.md` section 5. The roadmap's S2 and S3 tasks are unchanged, only later.

## ADR-017 Data classes and buddy ceilings

Status: DECIDED 2026-12-23 (lead). Decision: `data_class` 0 to 3 (D0 public, D1 internal, D2 personal and the default, D3 regulated) on every memory, knowledge chunk and proposal. A buddy has a ceiling from the registry and receives nothing above it; a buddy reads nothing until the user opts in for that buddy; a FloBrain sign-in alone grants no memory access; `private_only` never reaches a buddy, a room or an external model; D3 is omitted and counted until a compliant model path exists; a proposal is stored at the buddy's class or higher. `sensitivity` stays for handling rules.

## ADR-018 Chat capture right after the S1 exit gate

Status: DECIDED 2026-12-23 (lead). Decision: `native_capture` import method, opt-in switch per user (default off), pause per chat, a user message of at least `MEMORY_CAPTURE_MIN_CHARS` queues an extraction job through the normal candidate review. Assistant claims always need review. Replaces the roadmap's "last task, no date" for S8.4. Lands in R11 (M8).

## ADR-019 Where embeddings run

Status: OPEN. Decider: model-service owner with M1. Default while open: `embed()` runs in-process with the 384-dim ONNX MiniLM model Chroma uses today, loaded without the Chroma client. Alternative: an `embed` capability on the model service. A new embedding model means a new column and a full re-index, never an overwrite.

## ADR-020 OKF knowledge files: location and content owner

Status: OPEN. Decider: platform owner. Blocks R10. Design default: `knowledge/` folder in this repo, one Markdown file per topic, front matter `type`, `title`, `tags`, `team`, `owner`, `data_class`, `review_by`; required `type`, `title`, `data_class`.

## ADR-021 Room-scoped memory space

Status: OPEN. `room` is reserved as a `MemorySpace.kind` and as a column in the access matrix; no room space is created this cycle. The room bot reads the room's team space only.

## ADR-022 Plan caps and D3 handling

Status: OPEN for product. Until decided: ceiling = model window minus answer room minus fixed prompt, then the caller's ceiling; D3 items omitted and counted; `AIModel` gets a `context_window` field (R8, additive).

---

## ADR-023 Account deletion when the user created a team with memories

Status: PROPOSED 2026-12-28. Decider: M1 with M2 and the owner of `users/` and `teams/`. Deadline: before `UM_ENABLED` is turned on in any shared environment.

Context: `Team.created_by` is `CASCADE`, so deleting an account already deletes every team that user created, for all its members. With ADR-011 the delete now fails instead when such a team has an organization space: `ProtectedError`, which `DeleteAccountView` (`users/views.py`) does not handle. Proved by `test_s1_1_models.py::test_team_with_memories_cannot_be_deleted`. No organization space can exist while the flag is off.

Options:

1. Hand the team over. Inside the account deletion transaction, `created_by` moves to another `lead`, else to the longest-standing `member`. A team with nobody else in it is deleted together with its space.
2. Refuse with 409 and name the teams. The user then has no way forward: `teams/views.py` has no endpoint to hand over or delete a team.
3. Return ADR-011 to `CASCADE`. One person leaving deletes the memories of everyone else in the team.

Recommendation: option 1. It keeps what belongs to the team, always lets a person delete their account, and also fixes the loss of teams that happens today. Open points: whether an `intern` may inherit a team when nobody else is left, and whether the new owner is told.

It changes `users/` or `teams/` (two approvals, `05-CONVENTIONS.md` section 6).

---

## ADR-024 Spaces: categories the user defines

Status: DECIDED 2026-12-30 (team update). Decision: a memory belongs to a category from a table the owner controls, not to one of nine fixed values. Personal owners start with seven. Extraction suggests a category, the review decides. All memories share one vector index, plus an index on owner and category.

Chosen by M1 where the update was silent: the model is called `MemoryCategory`, because `MemorySpace` already means the owner; teams start with no categories; deleting a category keeps its memories. Rules in `03-CONTRACTS.md` 3.9.

Open:

1. Which seat builds the endpoints to manage categories and to move a memory between them.
2. Whether "About me" and "Other" are fixed. M3 proposed that they can be neither renamed nor deleted, because retrieval (R8) should always search both. Today the database allows both, and a memory falls back to no category when "Other" is gone. Fixing them needs a marker column that does not depend on the name. Decider: M1.
3. Whether teams get starter categories (lead).

---

## VERIFY list, updated 2026-12-23

| # | Item | Status |
|---|---|---|
| V1 | Multimodal worker and strict JSON | Expanded by C21: the worker also caps replies at 256 tokens and returns HTTP 200 with the input echoed on failure. Both block extraction, plan and rerank. Now task R1 (`NEEDS MODEL SERVICE OWNER`). |
| V6 | Chroma topology | Closed by ADR-014: the new store is Postgres; Chroma stays only for the legacy app until R12. |
| V5 | Quarantine storage | Still open, `NEEDS DEVOPS`; now also file storage for C12. |
| V7 | Flo Router and Buddy owners | Partly answered: buddies are separate services calling the gateway over HTTP; the buddy registry (manifests, ceilings, call tokens) needs an owner (`NEEDS BUDDY PLATFORM OWNER`). |
