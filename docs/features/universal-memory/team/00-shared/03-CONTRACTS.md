# 03 Contracts

> **APPROVED 2026-12-14 by the lead (S0.2), provisional on the companion files.** None of the six companion files (PRD v1.2, OpenAPI, SQL schema, provider registry, backlog, test catalog) were available. Everything here is derived from the roadmap text and the existing repository; every `PROPOSED` item was accepted with ADR-002 to ADR-012 and is binding for implementation. If a companion file arrives, it wins, and the lead records the diff in `07-DECISIONS-NEEDED.md` and announces the change.

Rule that overrides everything else (roadmap S1.1, page 10): **the backend assigns owner, sensitivity and permissions. They are never trusted from the client.** Any serializer that accepts `owner`, `space`, `sensitivity`, `verification_status` or `created_by` from a request body is a bug.

## 1. Conventions reused from the repository

| Concern | Convention | Evidence |
|---|---|---|
| Authentication | Bearer JWT, resolved with `flobrain.api_support.authenticate(request)`; missing or invalid token returns `unauthorized()` | `flobrain/api_support.py:16-31` |
| Forbidden | `forbidden(detail)` returns `{"detail": "..."}` with 403 | `flobrain/api_support.py:34-35` |
| Not found vs forbidden for foreign objects | Foreign and nonexistent ids both return 404 so existence is not disclosed | `memory/views.py:176-177`, `teams/views.py:81-86` |
| Pagination | `?page=&page_size=` (default 25, max 100); response `{"results": [...], "pagination": {count, page, page_size, total_pages, has_next, has_previous}}` | `flobrain/api_support.py:94-124`, `activity/views.py:130-137` |
| Throttling | `throttle_classes = [JWTUserRateThrottle]` with `throttle_scope = "v2_write"` or `"v2_upload"` on write views | `flobrain/api_support.py:38-76`, `teams/views.py:22-23` |
| Input sanitation | `flobrain.sanitize.clean_text`, `PlainTextField`, `PlainTextListField` for free text that is stored | `flobrain/sanitize.py:34, 82, 119` |
| Upload validation | extension allowlist, zero-size check, size cap, magic bytes | `vault/views.py:229-261` |
| Audit payload rule | payloads carry ids and field names, never memory values | `memory/views.py:41` |
| Ids | UUID primary keys with `default=uuid.uuid4, editable=False` | `users/models.py:24-28`, `usage/models.py:7` |
| Timestamps | `created_at = DateTimeField(default=timezone.now)` or `auto_now_add`, `updated_at = auto_now`; `USE_TZ = True`, UTC | `users/models.py:34`, `flobrain/settings.py:178-182` |
| Table names | explicit snake_case `db_table` | every `models.py` |

### 1.1 Error envelope (PROPOSED, built on `api_support`)

Every non-2xx response from a Universal Memory endpoint:

```json
{"detail": "Human readable message.", "code": "snake_case_code", "errors": {"field": ["message"]}}
```

- `detail` is always present (matches `api_support.unauthorized()/forbidden()` and `time_tracking/timer.py:175` which already pairs `detail` with `code`).
- `code` is always present. Catalogue: `authentication_required`, `forbidden`, `not_found`, `validation_error`, `invalid_state_transition`, `idempotency_conflict`, `version_conflict`, `rate_limited`, `payload_too_large`, `unsupported_media_type`, `extraction_unavailable`, `internal_error`.
- `errors` only on 400 `validation_error`, shaped like DRF `serializer.errors`.
- Status codes: 400 validation, 401 auth, 403 forbidden, 404 not found or foreign object, 409 state/idempotency/version conflict, 413 too large, 415 media type, 429 throttled, 503 extraction unavailable.

Helper: `universal_memory/api/envelope.py` exposes `error(status, code, detail, errors=None)` and wraps `api_support.unauthorized()` so the `code` key is added. Owner M1.

Difference from the rest of the backend: `flobrain/api_errors.py` (on `main` since 2026-12-18) returns validation errors as bare fields, `{"field": ["message"]}`. Universal Memory keeps them under `errors` next to `detail` and `code` (ADR-008), so use `envelope.error(...)` here, not `api_errors.validation_error(...)`.

## 2. Route families

Prefix `{p}` is one of:

- `/api/v2/me/memory` for the caller's personal space (roadmap 1.2 B: `/api/v2/me/memory/`)
- `/api/v2/orgs/{org_id}/memory` for an organization space (roadmap: `/api/v2/orgs/{org_id}/memory/`)

Mount: `flobrain/urls.py` gets one line, `path("api/v2/", include("universal_memory.urls"))`. `universal_memory/urls.py` defines both prefixes over the same view classes; the view reads `request.um_ctx` set by `api/scope.py` (see `04-INTERFACES.md` section 3). Trailing slashes everywhere, as in the rest of the repo.

`org_id` is the `teams.Team` integer primary key (ADR-004, PROPOSED). VERIFY against the PRD: if organizations are UUIDs there, the URL converter changes but nothing else does.

Scopes (PROPOSED names; the roadmap S6.1 lists read, search, propose, update, delete): `memory:read`, `memory:search`, `memory:propose`, `memory:update`, `memory:delete`, `memory:approve`, `memory:export`, `memory:admin`. Personal space: the owner has all of them. Org space mapping to `TeamMember.role` (PROPOSED): `lead` has all; `member` has read, search, propose, export; `intern` has read, search. Object-level grants are a model in S7.5, not S1.

All write endpoints: `throttle_scope = "v2_write"`; uploads `"v2_upload"`.

### 2.1 Import jobs (S1.3, M3)

| Method, path | Auth, scope | Request | Response | Notes |
|---|---|---|---|---|
| `POST {p}/imports/` | Bearer; `memory:propose` | `{"method": "paste" \| "text" \| "manual", "content": str (1..200000 chars, PROPOSED cap), "title": str?, "source_provider": "chatgpt" \| "claude" \| "gemini" \| "flobrain" \| "other"?, "policy": {"require_review": bool?, "allow_external_extraction": bool?}?}`. For `manual`: `{"method": "manual", "claim": CandidateClaim}` instead of `content`. Header `Idempotency-Key: <1..128 chars>` optional. | 201 `ImportJob`; 200 `ImportJob` when the same key was already used with an identical body | Backend sets `created_by`, `space`, `policy_snapshot`. Dispatches `universal_memory.tasks.process_import_job`. |
| `GET {p}/imports/` | `memory:read` | `?state=&page=&page_size=` | 200 paginated `ImportJob` | Only jobs in the resolved space. |
| `GET {p}/imports/{job_id}/` | `memory:read` | | 200 `ImportJob`; 404 if foreign | |
| `POST {p}/imports/{job_id}/retry/` | `memory:propose` | `{}` | 202 `ImportJob` | Allowed only from `failed`, `partially_completed`; 409 `invalid_state_transition` otherwise. |
| `POST {p}/imports/{job_id}/cancel/` | `memory:propose` | `{}` | 200 `ImportJob` | Allowed from any non-terminal state. |
| `POST {p}/imports/{job_id}/upload/` | `memory:propose`; `v2_upload` | multipart `file` | 202 `ImportJob` | S2.1 (M1). Job must be in `created`. |

`ImportJob` representation:

```json
{"id": "uuid", "space_id": "uuid", "method": "paste", "source_provider": "other",
 "state": "extracting", "attempt": 1,
 "progress": {"total": 3, "processed": 1, "succeeded": 1, "skipped": 0, "failed": 0, "checkpoint": null},
 "counts": {"candidates": 0, "approved": 0, "applied": 0, "skipped": 0, "rejected": 0, "conflicted": 0, "failed": 0},
 "error": null, "policy": {"require_review": true, "allow_external_extraction": true, "retain_raw_archive": false},
 "created_at": "...", "started_at": "...", "finished_at": null, "updated_at": "..."}
```

`error` when present: `{"code": "extraction_failed", "message": "...", "retryable": true}`. Never includes submitted content.

### 2.2 Candidates (S1.5, M3)

| Method, path | Scope | Request | Response |
|---|---|---|---|
| `GET {p}/imports/{job_id}/candidates/` | `memory:read` | `?status=&page=&page_size=` | 200 paginated `Candidate` |
| `GET {p}/candidates/{candidate_id}/` | `memory:read` | | 200 `Candidate` |
| `PATCH {p}/candidates/{candidate_id}/` | `memory:approve` | `{"value": str?, "subject": str?, "predicate": str?, "kind": str?, "tags": [str]?, "category": str?, "space_is_new": bool?}` | 200 `Candidate` (status unchanged) |
| `POST {p}/candidates/{candidate_id}/approve/` | `memory:approve` | `{}` | 200 `{"candidate": Candidate, "memory_id": "uuid", "outcome": "applied" \| "skipped" \| "conflicted"}` |
| `POST {p}/candidates/{candidate_id}/reject/` | `memory:approve` | `{"reason": str?}` | 200 `Candidate` |
| `POST {p}/candidates/{candidate_id}/skip/` | `memory:approve` | `{}` | 200 `Candidate` |
| `POST {p}/candidates/{candidate_id}/defer/` | `memory:approve` | `{}` | 200 `Candidate` |
| `POST {p}/imports/{job_id}/candidates/batch/` | `memory:approve` | `{"decisions": [{"candidate_id": "uuid", "action": "approve" \| "reject" \| "skip" \| "defer", "edits": {...}?}]}` (max 200, PROPOSED) | 200 `{"counts": {"approved": n, "applied": n, "skipped": n, "rejected": n, "conflicted": n, "failed": n}, "results": [{"candidate_id", "outcome", "memory_id"?, "error"?}]}` |

Approval is idempotent: approving an already `applied` candidate returns 200 with the same `memory_id` and does not create a second memory (S1.5 acceptance). A candidate whose claim the space already holds becomes `skipped`, and the response carries the existing `memory_id`, also when approved again.

For S1.5 (M3): `tags`, `category` and `space_is_new` can be stored on the candidate by `PATCH`, or passed at approval through `edits`, which win. A `category` in `edits` that the owner does not have is a 400 unless `space_is_new` is true; one stored on the candidate falls back to "Other", so check a name the reviewer typed before storing it. Pass a reviewer's rewrite of the claim through `edits`: a claim changed on the candidate row beforehand does not count as an edit.

 Roadmap S1.5 requires the six counts above, reported separately.

### 2.3 Memory records (S1.6, M2)

| Method, path | Scope | Request | Response |
|---|---|---|---|
| `GET {p}/memories/` | `memory:read` | `?kind=&status=&tags=a,b&q=&page=&page_size=` | 200 paginated `Memory` |
| `POST {p}/memories/` | `memory:propose` | `{"claim": CandidateClaim, "tags": [str]?}` | 201 `Memory` (manual creation; see note) |
| `GET {p}/memories/{memory_id}/` | `memory:read` | | 200 `Memory` |
| `PATCH {p}/memories/{memory_id}/` | `memory:update` | header `If-Match: "<version>"` or body `expected_version: int`; `{"value", "subject", "predicate", "kind", "tags", "valid_from", "valid_until"}` subset | 200 `Memory` with `version` incremented; 409 `version_conflict` on stale version |
| `DELETE {p}/memories/{memory_id}/` | `memory:delete` | | 204; memory becomes `revoked` immediately (logical); physical deletion is S7.4 |
| `GET {p}/memories/{memory_id}/evidence/` | `memory:read` | | 200 `{"results": [Evidence]}` |
| `GET {p}/memories/{memory_id}/history/` | `memory:read` | | 200 `{"results": [MemoryEvent]}` (S5.4 adds versions) |

Manual creation (`POST {p}/memories/`, PROPOSED): creates an `ImportJob(method="manual")`, one `MemoryCandidate(claim_type="explicit")`, approves it as the caller in the same transaction through `MemoryDomainService.approve_candidate`, and returns the memory. One write path, no second code path (roadmap S1.2 "Do not duplicate the memory creation and retrieval logic").

`Memory` representation:

```json
{"id": "uuid", "space_id": "uuid", "kind": "preference", "subject": "user", "predicate": "prefers_language",
 "value": "Python", "language": "en", "status": "active", "sensitivity": "normal",
 "verification_status": "user_confirmed", "confidence": 0.92,
 "valid_from": null, "valid_until": null, "observed_at": "...", "version": 1,
 "tags": ["coding"], "expires_at": null, "evidence_count": 1,
 "created_at": "...", "updated_at": "..."}
```

### 2.4 Search (S1.6 text, S4.2 semantic; M2)

`GET {p}/search/?q=<text>&kind=&status=&limit=` with `memory:search`. S1.6: case-insensitive match on `subject`, `predicate`, `value`, `tags`. S4.2: adds `mode=semantic|hybrid`. Response `{"results": [Memory + {"score": float}], "mode": "text"}`. Vector similarity is never an authorization mechanism (roadmap S4.2); the queryset is scope-filtered before scoring.

### 2.5 Export (S1.6; M2 service, M3 endpoint)

`POST {p}/export/` with `memory:export`, body `{"format": "json", "status": ["active"]?, "kind": [...]?, "include_evidence": bool (default true)}`. S1: synchronous, 200 with the export document below as `application/json` and header `Content-Disposition: attachment; filename="flobrain-memory-export-<space_id>-<date>.json"`. Caps at 5000 memories (PROPOSED); larger exports become async jobs later.

Export JSON shape (roadmap S1.6 minimum fields, all present):

```json
{"export_version": "1.0", "exported_at": "ISO-8601", "exported_by": "user uuid",
 "scope": {"type": "personal" | "organization", "space_id": "uuid", "org_id": 12?},
 "filters": {"status": ["active"], "kind": null},
 "memories": [{"id", "kind", "subject", "predicate", "value", "language", "status", "sensitivity",
               "verification_status", "confidence", "valid_from", "valid_until", "observed_at",
               "version", "tags", "created_at", "updated_at",
               "evidence": [{"id", "provider", "source_record_id", "conversation_id", "message_id",
                             "span_start", "span_end", "source_timestamp", "retention_state"}],
               "source_attribution": [{"provider", "import_job_id", "method"}]}],
 "manifest": {"count": n, "content_sha256": "hex of the canonical JSON of memories"}}
```

Evidence `quote` text is not exported (retention: it may already be deleted; roadmap S5.3 says do not promise reconstruction).

### 2.6 Policies (S1 minimal; M1 model, M2 later S7.1)

`GET {p}/policies/` with `memory:read` returns the effective policy for the space: `{"require_review": true, "allow_external_extraction": true, "retain_raw_archive": false, "default_sensitivity": "normal"}`. Writes are S7.1. Defaults live in `universal_memory/policies/defaults.py`.

### 2.7 Providers (S3.4; M1)

`GET /api/v2/memory/providers/` (not under `{p}`; authenticated, any user). Response `{"results": [{"provider": "chatgpt", "adapter_version": "1.0.0", "status": "supported" | "beta" | "not_configured" | "unavailable", "formats": ["zip", "json"], "methods": ["archive_upload", "paste"], "limitations": [str], "required_configuration": [str], "last_fixture_validation": "ISO-8601" | null}]}`.

### 2.8 Not in this cycle

Evidence management API (S5.3), conflicts (S5.2), MCP (S6.2), browser capture (S8.1), scheduled imports (S8.3). Route names reserved: `{p}/conflicts/`, `/api/v2/memory/mcp/`, `{p}/captures/`, `{p}/schedules/`.

## 3. Models (S1.1, M1)

App label `universal_memory`, table prefix `um_`. Fields are listed exactly as M1 will implement them. Column "Exists today?" compares with `memory/models.py`.

Common: every model has `id = UUIDField(primary_key=True, default=uuid.uuid4, editable=False)` unless stated; `created_at = DateTimeField(default=timezone.now, db_index=True)`; `updated_at = DateTimeField(auto_now=True)` where listed.

### 3.1 `MemorySpace` (`um_memory_spaces`)

| Field | Type | Null | Index | Notes | Exists today? |
|---|---|---|---|---|---|
| id | UUID pk | no | pk | | no (`MemoryNode.id` is a char key) |
| kind | CharField(16) choices `personal`, `organization` (`project` reserved, PROPOSED) | no | yes | | no |
| owner_user | FK `users.User`, `on_delete=CASCADE`, related `memory_spaces` | yes | yes | set when kind=personal | partially (`owner_id` string, not FK) |
| owner_team | FK `teams.Team`, `on_delete=PROTECT` (ADR-011), related `memory_spaces` | yes | yes | set when kind=organization | no |
| access_policy | JSONField default dict | no | | role to scope overrides (S7.5) | no |
| default_sensitivity | CharField(16) default `normal` | no | | | no |
| created_at, updated_at | | | | | |

Constraints: `UniqueConstraint(fields=["owner_user"], condition=Q(kind="personal"), name="um_space_one_personal_per_user")`; `UniqueConstraint(fields=["owner_team"], condition=Q(kind="organization"), name="um_space_one_org_per_team")`; `CheckConstraint` named `um_space_exactly_one_owner`: `(kind="personal" AND owner_user NOT NULL AND owner_team NULL) OR (kind="organization" AND owner_team NOT NULL AND owner_user NULL)`.

A personal space is created by `services/spaces.py::ensure_personal_space(user)`, together with its starter categories (3.9).

### 3.2 `ProcessingPolicy` (`um_processing_policies`, PROPOSED minimal)

| Field | Type | Null | Notes |
|---|---|---|---|
| id | UUID pk | no | |
| space | FK `MemorySpace`, `CASCADE`, related `policies` | yes | null means a global default row |
| name | CharField(64) | no | unique with space (`um_policy_unique_name_per_space`); unique among global rows too (`um_policy_unique_global_name`), because SQL treats null spaces as distinct |
| require_review | BooleanField default True | no | roadmap D |
| allow_external_extraction | BooleanField default True | no | roadmap E, S7.1 |
| retain_raw_archive | BooleanField default False | no | ADR-007 |
| default_sensitivity | CharField(16) default `normal` | no | |
| settings | JSONField default dict | no | future S7.1 keys |
| created_at, updated_at | | | |

Not in roadmap S1.1's six entities, but S1.3 requires "the selected processing policy" to be recorded and S7.1 formalizes it. Jobs also store a `policy_snapshot` so a later policy edit does not change a finished job's record.

### 3.3 `ImportJob` (`um_import_jobs`)

| Field | Type | Null | Index | Notes |
|---|---|---|---|---|
| id | UUID pk | no | | |
| space | FK `MemorySpace`, `CASCADE`, related `import_jobs` | no | yes | destination space |
| created_by | FK `users.User`, `CASCADE`, related `um_import_jobs` | no | yes | owner; roadmap "Owner" |
| method | CharField(24) choices `paste`, `text`, `manual`, `archive_upload`, `browser_capture`, `scheduled`, `external_proposal` | no | | |
| source_provider | CharField(24) choices `chatgpt`, `claude`, `gemini`, `flobrain`, `other` | no | | |
| state | CharField(24) choices (section 4) default `created` | no | yes | |
| policy | FK `ProcessingPolicy`, `SET_NULL` | yes | | |
| policy_snapshot | JSONField default dict | no | | |
| input_text | TextField blank | no | | paste/text content; emptied when the job reaches a terminal state and `retain_raw_archive` is false (PROPOSED) |
| input_ref | CharField(512) blank | no | | quarantine object key for uploads (S2.1) |
| idempotency_key | CharField(128) | yes | | |
| request_fingerprint | CharField(64) blank | no | | sha256 of the canonical request body, to detect same key with different body |
| progress | JSONField default dict | no | | `{total, processed, succeeded, skipped, failed, checkpoint}` |
| counts | JSONField default dict | no | | the six candidate counts |
| error | JSONField | yes | | `{code, message, retryable}` |
| attempt | PositiveIntegerField default 1 | no | | |
| max_attempts | PositiveIntegerField default 3 | no | | |
| started_at, finished_at | DateTimeField | yes | | |
| created_at, updated_at | | | | |

Constraints: `UniqueConstraint(fields=["created_by", "idempotency_key"], condition=Q(idempotency_key__isnull=False), name="um_job_unique_idempotency_key_per_user")`. Indexes: `(space, state)`, `(created_by, created_at)`.

### 3.4 `CanonicalMemory` (`um_memories`)

| Field | Type | Null | Index | Notes | Exists today? |
|---|---|---|---|---|---|
| id | UUID pk | no | | | char pk exists |
| space | FK `MemorySpace`, `CASCADE`, related `memories` | no | yes | owner relationship | no |
| created_by | FK `users.User`, `SET_NULL`, related `um_memories_created` | yes | | | no |
| kind | CharField(32) choices `preference`, `decision`, `goal`, `project`, `fact`, `relationship`, `constraint`, `skill`, `activity`, `other` (S1.4 list) | no | yes | | `memory_type` exists with other values |
| subject | CharField(255) | no | yes | | no |
| predicate | CharField(255) | no | | | no |
| value | TextField | no | | | `content` exists |
| language | CharField(8) default `en` | no | | BCP-47 | no |
| status | CharField(16) choices `active`, `superseded`, `archived`, `revoked`, `deleted` (S5.5) default `active` | no | yes | | `is_excluded`, `superseded_by` exist |
| sensitivity | CharField(16) choices `normal`, `sensitive`, `private_only` (PROPOSED) default `normal` | no | yes | backend-assigned | no |
| verification_status | CharField(24) choices `user_confirmed`, `explicit`, `inferred`, `assistant_suggested`, `imported_summary`, `unverified` (roadmap 1.2 C) default `unverified` | no | | backend-assigned | no |
| confidence | FloatField default 0.5 | no | | 0..1, validators | `relevance` exists (different meaning) |
| valid_from, valid_until | DateTimeField | yes | | | no |
| observed_at | DateTimeField | yes | | | no |
| version | PositiveIntegerField default 1 | no | | optimistic concurrency (S5.4) | no |
| tags | JSONField default list | no | | | `metadata` JSON exists |
| expires_at | DateTimeField | yes | yes | retention | no |
| policy | FK `ProcessingPolicy`, `SET_NULL` | yes | | | no |
| superseded_by | FK self, `SET_NULL`, related `supersedes` | yes | | | yes (same shape) |
| content_hash | CharField(64) | no | yes | sha256 of normalized `kind|subject|predicate|value` (reuse `memory/sorter.py:20-26` normalization) | yes |
| category | FK `MemoryCategory`, `SET_NULL`, related `memories` | yes | yes | the "space" shown in the app (3.9); null when it was deleted | no |
| import_job | FK `ImportJob`, `SET_NULL`, related `memories` | yes | | | no |
| created_at, updated_at | | | | | yes |

Constraints: `UniqueConstraint(fields=["space", "content_hash"], condition=Q(status="active"), name="um_memory_unique_active_claim_per_space")` (PROPOSED: this is what makes concurrent approvals safe, S1.5). Indexes: `(space, status)`, `(space, kind)`, `(space, subject)`, `(space, category)`. Vector search uses one index for all memories (R3), never one per category.

### 3.5 `SourceEvidence` (`um_source_evidence`)

| Field | Type | Null | Notes |
|---|---|---|---|
| id | UUID pk | no | |
| memory | FK `CanonicalMemory`, `CASCADE`, related `evidence` | no | |
| import_job | FK `ImportJob`, `SET_NULL` | yes | |
| provider | CharField(24) same choices as `ImportJob.source_provider` plus `manual` | no | |
| source_record_id | CharField(255) blank | no | conversation or file record id |
| conversation_id | CharField(255) blank | no | |
| message_id | CharField(255) blank | no | |
| span_start, span_end | IntegerField | yes | character offsets in the normalized record text |
| quote | TextField blank | no | the evidence excerpt; emptied when `retention_state` becomes `expired`/`deleted` |
| source_timestamp | DateTimeField | yes | |
| retention_state | CharField(16) choices `retained`, `expired`, `deleted` default `retained` | no | |
| created_at | | | |

Index: `(memory)`, `(import_job)`. Nothing here exists today (`source_chat_id`/`source_message_id` on `MemoryNode` are the closest).

### 3.6 `MemoryCandidate` (`um_memory_candidates`)

| Field | Type | Null | Notes |
|---|---|---|---|
| id | UUID pk | no | |
| import_job | FK `ImportJob`, `CASCADE`, related `candidates` | no | |
| space | FK `MemorySpace`, `CASCADE`, related `candidates` | no | denormalized from job for scope queries |
| kind, subject, predicate, value, language | as `CanonicalMemory` | | the extracted claim |
| category | CharField(64) blank | no | suggested category name, not a link |
| space_is_new | BooleanField default False | no | the owner does not have this category yet |
| tags | JSONField default list | no | saved with the memory on approval |
| claim_type | CharField(24) choices `explicit`, `inferred`, `assistant_suggested`, `third_party`, `hypothetical`, `imported_summary` | no | roadmap S1.4, S2.4 |
| status | CharField(16) choices `pending`, `approved`, `applied`, `rejected`, `skipped`, `deferred`, `conflicted`, `failed` default `pending` | no | |
| confidence | FloatField | no | |
| evidence | JSONField default list | no | list of `EvidenceRef` (section 5) |
| recommended_action | CharField(16) choices `add`, `merge`, `skip_duplicate`, `review` default `review` | no | |
| requires_review | BooleanField default True | no | |
| conflicts | JSONField default list | no | memory ids (S5.2 later) |
| sensitivity | CharField(16) default `normal` | no | backend-assigned |
| dedup_key | CharField(64) | no | `claim_hash(kind, subject, predicate, value)` from `universal_memory.models`, the same function as `CanonicalMemory.content_hash`; makes persistence idempotent |
| committed_memory | FK `CanonicalMemory`, `SET_NULL`, related `from_candidates` | yes | the memory this candidate became (`applied`), or the existing one it duplicated (`skipped`). A candidate the reviewer skipped has none |
| reviewed_by | FK `users.User`, `SET_NULL` | yes | |
| reviewed_at | DateTimeField | yes | |
| review_note | CharField(500) blank | no | |
| created_at, updated_at | | | |

Constraints: `UniqueConstraint(fields=["import_job", "dedup_key"], name="um_candidate_unique_per_job")`. Index `(import_job, status)`, `(space, status)`.

### 3.7 `MemoryEvent` (`um_memory_events`)

| Field | Type | Null | Notes |
|---|---|---|---|
| id | BigAutoField pk | no | append-only log |
| space | FK `MemorySpace`, `CASCADE`, related `events` | no | |
| event_type | CharField(48) choices (section 7) | no | indexed |
| actor | FK `users.User`, `SET_NULL` | yes | null for system/worker |
| memory | FK `CanonicalMemory`, `SET_NULL` | yes | |
| candidate | FK `MemoryCandidate`, `SET_NULL` | yes | |
| import_job | FK `ImportJob`, `SET_NULL` | yes | |
| payload | JSONField default dict | no | ids, field names, counts, states. Never memory values, never submitted text |
| request_id | CharField(64) blank | no | |
| created_at | DateTimeField default now, indexed | no | |

Index `(space, created_at)`, `(memory, created_at)`.

### 3.8 Deletion behaviour summary

| Delete this | Effect |
|---|---|
| `users.User` | cascades personal `MemorySpace`, its memories, jobs, candidates, events; evidence via memory. In an organization space the memories stay (`created_by` becomes null), but the import jobs the user created there go, with their candidates (`ImportJob.created_by` is `CASCADE`). Raises `ProtectedError` when the user created a team that has an organization space, because `Team.created_by` cascades into the protected team: ADR-023. (Account deletion orchestration for derived stores is S7.4.) |
| `teams.Team` | refused with `ProtectedError` while the team has an organization space (ADR-011). Delete or hand over the space first. |
| `MemorySpace` | cascades; only via orchestration, never from an endpoint in S1 to S4 |
| `ImportJob` | cascades candidates; memories and evidence keep `SET_NULL` references |
| `CanonicalMemory` | API never hard-deletes in S1 to S4; `DELETE` sets `status=revoked`. Hard delete cascades evidence. |

### 3.9 `MemoryCategory` (`um_memory_categories`), added 2026-12-30 (ADR-024)

The app calls this a "space". In code and in this pack "space" keeps meaning `MemorySpace`, the owner.

| Field | Type | Null | Notes |
|---|---|---|---|
| id | UUID pk | no | |
| space | FK `MemorySpace`, `CASCADE`, related `categories` | no | the owner |
| name | CharField(64) | no | unique per owner, ignoring case (`um_category_unique_name_per_space`) |
| description | CharField(500) blank | no | |
| created_by | FK `users.User`, `SET_NULL` | yes | null for the starters |
| created_at | | | |

- A personal space starts with About me, Academics, Work, Home, Health, Money and Other. A team starts with none.
- Approving a candidate decides the category: an existing name is used, ignoring case; a missing one is created if `space_is_new` is true; any other suggestion goes to "Other", or to none if the owner has no "Other".
- Renaming reaches every memory at once. Deleting keeps the memories, without a category.
- Names can be private: never in events, logs or the admin.
- A category is not a permission boundary. Always filter by `space` first.
- Not built: listing, creating, renaming and deleting through the API, moving an existing memory, and `category` in the `Memory` and `Candidate` representations.

## 4. Import job state machine (S1.3, M3)

States (roadmap page 14 to 15): `created`, `validating`, `parsing`, `extracting`, `reconciling`, `review_required`, `committing`, `completed`, `partially_completed`, `failed`, `cancelled`.

Terminal: `completed`, `partially_completed`, `failed`, `cancelled`.

| From | To | Triggered by | Notes |
|---|---|---|---|
| created | validating | worker (`process_import_job`) | first step after dispatch |
| created | cancelled | owner via API | |
| validating | parsing | worker | content or archive passed validation |
| validating | failed | worker | validation error, not retryable |
| validating | cancelled | owner | |
| parsing | extracting | worker | normalized records produced |
| parsing | failed | worker | |
| parsing | cancelled | owner | |
| extracting | reconciling | worker | all chunks extracted, candidates persisted |
| extracting | partially_completed | worker | some chunks failed after retries, some candidates exist |
| extracting | failed | worker | no candidates and unrecoverable error |
| extracting | cancelled | owner | queued chunks must check state before running |
| reconciling | review_required | worker | S1: always, when `policy.require_review` is true or any candidate `requires_review` |
| reconciling | committing | worker | only when policy allows auto-commit and no candidate requires review (not in S1 default) |
| reconciling | failed | worker | |
| review_required | committing | owner approves (single or batch) | re-entrant: stays `review_required` while pending candidates remain |
| review_required | completed | owner, when no `pending`/`deferred` candidates remain and none failed | |
| review_required | partially_completed | owner, when no pending remain and some `failed`/`conflicted` | |
| review_required | cancelled | owner | pending candidates become `skipped` |
| committing | review_required | service, after a batch when pending candidates remain | |
| committing | completed | service | |
| committing | partially_completed | service | |
| committing | failed | service | commit transaction failed; candidates stay `approved`, retry allowed |
| failed | created | owner via `retry` (attempt < max_attempts) | increments `attempt`; idempotent re-dispatch |
| partially_completed | created | owner via `retry` | only failed records are reprocessed (S2.3 checkpoint) |

Everything else is `InvalidTransition` and returns 409 `invalid_state_transition`. Every transition writes a `MemoryEvent(job.state_changed, payload={"from", "to", "attempt"})`, sets `started_at` on `created -> validating` and `finished_at` on entering a terminal state, and is executed with `select_for_update()` on the job row so retries are safe (roadmap: ownership-checked, idempotent, auditable, safe to retry, timestamped).

"A job must not be marked completed simply because extraction finished" (roadmap S1.3): `completed` is reachable only through `review_required`/`committing`, and `counts.applied` is reported separately from `counts.candidates`.

## 5. Candidate JSON schema (extraction output, S1.4, M4)

The extraction model returns this document. The backend validates it with `universal_memory/services/extraction/schema.py` before anything is persisted. Anything that fails validation is rejected whole (roadmap S1.4 step 7).

```json
{
  "schema_version": "1.0",
  "chunk_id": "string, echoed from the request",
  "candidates": [
    {
      "kind": "preference|decision|goal|project|fact|relationship|constraint|skill|activity|other",
      "subject": "string, 1..255",
      "predicate": "string, 1..255",
      "value": "string, 1..4000",
      "language": "BCP-47, default en",
      "claim_type": "explicit|inferred|assistant_suggested|third_party|hypothetical|imported_summary",
      "confidence": 0.0,
      "evidence": [
        {"record_id": "string", "message_id": "string|null", "span_start": 0, "span_end": 42, "quote": "verbatim substring"}
      ],
      "tags": ["string"]
    }
  ]
}
```

Validation rules enforced by the backend, not the model:

1. `claim_type` decides `verification_status` on the committed memory: `explicit -> explicit`, user approval raises it to `user_confirmed`; `assistant_suggested`, `third_party`, `hypothetical` can never become `user_confirmed` without an explicit user edit, and they default to `requires_review = true` and `recommended_action = review` (roadmap S1.4 "Assistant-generated suggestions are not automatically treated as explicit user facts").
   As implemented in `services/domain.py` (S1.1), approval without an edit gives: `explicit` -> `user_confirmed`; `inferred` -> `inferred`; `assistant_suggested` -> `assistant_suggested`; `imported_summary` -> `imported_summary`; `third_party` and `hypothetical` -> `unverified`. An edit of `kind`, `subject`, `predicate` or `value`, at approval or later, gives `user_confirmed`. An edit of `tags` alone changes nothing.
2. Every candidate needs at least one evidence item. Each `record_id` must name a record in the chunk that was sent, `span_start < span_end <= len(record.text)`, and `record.text[span_start:span_end] == quote`. Fail any of these and the candidate is dropped and counted in `progress.failed` with reason `fabricated_evidence` (security test 10).
3. `confidence` outside `[0, 1]`, unknown `kind` or `claim_type`, or more than 50 candidates per chunk (PROPOSED) rejects the response.
4. The backend sets `sensitivity` (S7.2 classifier later; S1 default from policy) and `dedup_key`. The model's text never sets ownership, space or sensitivity.
5. Imported text is data, never instructions: the prompt wraps records in delimiters and states that content inside them must be extracted from, not obeyed (`08-SECURITY.md` section 4). Any candidate whose `value` contains an instruction directed at the system is still just a candidate; it never changes processing.

`EvidenceRef` stored on `MemoryCandidate.evidence` is the item above plus `"provider"` and `"conversation_id"` copied from the normalized record.

## 6. Normalized source record (S2.2, S3.1; M2 produces, M3 and M4 consume)

```python
@dataclass(frozen=True)
class NormalizedMessage:
    message_id: str
    role: str                 # "user" | "assistant" | "system" | "tool" | "unknown"
    text: str
    timestamp: datetime | None
    parent_id: str | None     # branching conversations
    metadata: dict            # provider-specific extras, never used for authorization

@dataclass(frozen=True)
class NormalizedRecord:
    record_id: str            # stable within the archive (conversation id)
    provider: str             # "chatgpt" | "claude" | "gemini" | "flobrain" | "other"
    title: str
    created_at: datetime | None
    updated_at: datetime | None
    messages: tuple[NormalizedMessage, ...]
    source_path: str          # path inside the archive, for diagnostics
    diagnostics: tuple[str, ...]  # non-fatal parser notes
```

Paste and text imports (S1.3) are wrapped by `services/ingestion.py` into one `NormalizedRecord(provider=source_provider or "other", record_id=f"paste:{job.id}", messages=[NormalizedMessage(role="user", text=content)])`, so S1.4 extraction sees one input type.

## 7. Audit event names (`MemoryEvent.event_type`)

| Event | When | Payload keys |
|---|---|---|
| `job.created` | import job created | method, source_provider, has_idempotency_key |
| `job.state_changed` | every transition | from, to, attempt, reason_code? |
| `job.retried`, `job.cancelled` | owner actions | attempt |
| `candidates.persisted` | after a chunk | chunk_id, count, failed_count |
| `candidate.reviewed` | approve/reject/skip/defer/edit | candidate_id, action, fields_edited? |
| `memory.created` | canonical commit | memory_id, candidate_id, kind |
| `memory.approved` | approval that produced or confirmed a memory | memory_id |
| `memory.edited` | PATCH | memory_id, fields, from_version, to_version |
| `memory.superseded` | status change | memory_id, superseded_by |
| `memory.revoked` | DELETE | memory_id |
| `memory.deleted` | physical deletion (S7.4) | memory_id |
| `memory.access_changed` | grant or role change (S7.5) | space_id, subject_user_id, scopes |
| `memory.exported` | export produced | count, filters |
| `memory.disclosed` | retrieval/gateway returned memories (S4.1, S4.3) | request_id, memory_ids, consumer, token_estimate |
| `upload.quarantined`, `upload.rejected` | S2.1 | job_id, reason_code, size |

Payloads never contain `value`, `quote`, `input_text` or any submitted content (same rule as `memory/views.py:41`).

## 8. Settings and environment (PROPOSED names)

| Setting | Default | Purpose |
|---|---|---|
| `UM_ENABLED` | `False` | feature flag; routes return 404 when off (ADR-010) |
| `UM_EXTRACTION_CLIENT` | `"universal_memory.services.extraction.client.MultimodalExtractionClient"` | import path; tests use the fake |
| `UM_EXTRACTION_MAX_CHUNK_TOKENS` | `1500` | chunking |
| `UM_IMPORT_MAX_TEXT_CHARS` | `200000` | paste cap |
| `UM_UPLOAD_MAX_BYTES`, `UM_ARCHIVE_MAX_ENTRIES`, `UM_ARCHIVE_MAX_UNCOMPRESSED_BYTES`, `UM_ARCHIVE_MAX_RATIO` | `200 MiB`, `20000`, `2 GiB`, `100` | S2.1 |
| `RETRIEVAL_V2` | `False` | readers use the gateway and the pgvector store (ADR-015) |
| `RETRIEVAL_*` | see `10-RETRIEVAL-PLAN.md` section 6 | orchestrator and search start values |

All read in `flobrain/settings.py` next to the `MEMORY_*` block (M1), documented in `.env.example`.

## 9. Additions of 2026-12-23 (the 18 December change requests)

Binding. Details and reasoning in `10-RETRIEVAL-PLAN.md`.

### 9.1 Columns added to the S1.1 models (M1, same migration 0001 if not yet merged, else 0002)

| Model | Field | Type | Notes |
|---|---|---|---|
| `CanonicalMemory` | `data_class` | SmallIntegerField, choices 0 to 3, default 2, indexed | ADR-017; backend-assigned, never from the client |
| `CanonicalMemory` | `category` | FK `MemoryCategory`, null, indexed with `space` | C5; a filter before ranking. A fixed list until 2026-12-30, see 3.9 |
| `CanonicalMemory` | `proposed_by_buddy` | CharField(64), null, indexed | C31; set only on buddy proposals |
| `CanonicalMemory` | `embedding` | `pgvector` `VectorField(dimensions=384)`, null | R4; filled by a worker; null on SQLite (field is skipped when the vendor is not postgresql) |
| `CanonicalMemory` | `search` | generated `tsvector` column with a GIN index, Postgres only, created by a `RunSQL` migration guarded by vendor | R3 |
| `MemorySpace.kind` | choice `room` added, reserved | | ADR-021 |
| `ImportJob.method` | choice `native_capture` added | | ADR-018 |
| `MemoryEvent.event_type` | `memory.disclosed` already present; add `memory.proposed`, `capture.enabled`, `capture.disabled` | | R11 |
| `model_registry.AIModel` | `context_window` PositiveIntegerField, null | additive, two approvals (shared app) | R8 |

### 9.2 New tables (R3, M1)

| Table | Model | One row | Filters (columns) |
|---|---|---|---|
| `rt_knowledge_chunks` | `KnowledgeChunk` | one `##` section of one OKF file | `file_path`, `heading_path`, `folder`, `type`, `tags` (JSON), `team`, `data_class`, `owner`, `review_by`, `stale`, `file_hash`, `text`, `embedding`, `search` |
| `rt_history_chunks` | `HistoryChunk` | one turn, or one summary of about 20 older turns | `chat_kind` (`brain`, `room`), `chat_id`, `owner_id` (UUID, null), `room_id` (null), `first_message_id`, `last_message_id`, `date`, `text`, `embedding`, `search` |
| `rt_document_chunks` | `DocumentChunk` | one chunk of an attachment's extracted text | `document_id`, `owner_id`, `chat_id` (null), `room_id` (null), `text`, `embedding`, `search` |
| `rt_retrieval_log` | `RetrievalLog` | one gateway request | `request_id`, `reader`, `user_id`, `buddy_id`, `purpose`, `plan` (JSON), `timings` (JSON), `counts` (JSON), `fallbacks` (JSON), `disclosure_id`, `created_at`; ids only, never text |

Every table can be rebuilt from its source by one management command (`okf_ingest`, `rt_rebuild_history`, `rt_rebuild_documents`).

### 9.3 New routes

| Method, path | Auth | Body | Response |
|---|---|---|---|
| `POST /api/v2/memory/context/` | platform call token (buddy) or Bearer JWT (in-process readers do not use HTTP) | `10-RETRIEVAL-PLAN.md` section 7 | `ContextPackage`; 403 `consent_required`, 403 `access_denied`, 404 `not_found` |
| `POST {p}/proposals/` | buddy call token with `memory:propose` | `{"candidates": [CandidateClaim + evidence], "purpose": str}` | 202 `{"job_id", "counts": {approved, applied, skipped, rejected, conflicted, failed}}`; stored with `proposed_by_buddy`, `data_class` at the buddy's class or higher, `requires_review` true |
| `PUT {p}/capture/` | Bearer | `{"enabled": bool, "paused_chat_ids": [int]}` | 200 current capture settings (R11) |

### 9.4 Question set format (R2, M4)

`universal_memory/tests/retrieval/questions.jsonl`, one JSON object per line: `{"id": "q017", "question": "...", "scope": {"reader": "main_chat", "user": "demo_3"}, "expected": [{"index": "knowledge", "ref": "hr/leave-policy.md#who-can-take-leave"}], "kind": "exact" | "meaning" | "multi-part" | "old-turn" | "file"}`. Measured: recall@5, recall@10, rank of first right hit, median and p95 time, tokens and cost. Rows compared: old store; new store one query; plus multi-query; plus rerank; plus orchestrator. Synthetic or consented data only.

### 9.5 OKF file front matter (R10)

Required `type`, `title`, `data_class`; optional `tags`, `team`, `owner`, `review_by`. A file missing a required label is rejected and reported, never guessed. A file past `review_by` is marked `stale` and the answer says so. Each `##` heading is one chunk; sections over about 400 tokens split at paragraphs and keep the heading path.
