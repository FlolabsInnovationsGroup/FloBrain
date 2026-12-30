# 04 Interfaces

Python-level seams between seats. Each seam names the module, the signature, the data types, the exceptions, the owner of each side, and how the consumer runs its tests before the provider lands. Signatures are DRAFT until S0.2 approval; after that, changing one requires an entry in `07-DECISIONS-NEEDED.md` and a PR that updates this file.

## 1. Module layout (S0.3, PROPOSED, adapted from roadmap page 7 to 8)

```
flobrain-core/backend/universal_memory/
  __init__.py  apps.py  admin.py  urls.py                  M1
  models/__init__.py spaces.py policies.py jobs.py memories.py evidence.py candidates.py events.py   M1
  migrations/                                              M1 (approves all)
  api/
    __init__.py  envelope.py  scope.py                     envelope M1, scope M2
    permissions.py                                         M2
    serializers/ common.py(M1) imports.py(M3) candidates.py(M3) memories.py(M2) export.py(M2) providers.py(M1)
    views/ imports.py(M3) candidates.py(M3) memories.py(M2) search.py(M2) export.py(M2) uploads.py(M1) providers.py(M1)
    routes/ imports.py(M3) candidates.py(M3) memories.py(M2) providers.py(M1)   each exports `urlpatterns`
  services/
    domain.py        M1   MemoryDomainService: the only writer of CanonicalMemory and SourceEvidence
    authz.py         M2   AuthContext, resolve_*, require_scope, scoped querysets
    ingestion.py     M3   create_import_job, normalize paste/text, dispatch
    jobs.py          M3   state machine
    review.py        M3   approve/reject/skip/defer/batch, calls domain
    queries.py       M2   S1.6 listing, filtering, text search
    export.py        M2   export document builder
    extraction/      M4   __init__ service.py chunking.py schema.py client.py prompts.py validation.py filters.py
    candidates.py    M4   persist_candidates (idempotent)
    pipeline.py      M4   S2.4 normalized records -> extraction
    storage/         M1   quarantine.py archives.py (S2.1)
    batches.py       M3   S2.3 checkpoints
    retrieval.py     M1   S4.1
    semantic.py      M2   S4.2
    gateway.py       M3   S4.3
  adapters/
    base.py          M1   BaseMemoryAdapter, Manifest, Capabilities (pinned here, day one)
    registry.py      M1   S3.1 / S3.4
    chatgpt.py       M2   claude.py M2   gemini.py M4
    fixtures/<provider>/  owner of the adapter
  policies/defaults.py M1
  retrieval/           (ADR-013) embeddings.py(M1) indexes/(M1) search.py(M2) router.py(M3) rerank.py(M4)
                       orchestrator.py(M3) budget.py(M3) history.py(M4) okf/ingest.py(M1) eval.py(M4)
  api/views/context.py M3   api/views/proposals.py M3   api/views/capture.py M4
  management/commands/ um_import_legacy.py(M1) okf_ingest.py(M1) rt_rebuild_history.py(M4) rt_rebuild_documents.py(M4)
  events/emit.py     M1   record_event
  tasks/__init__.py imports.py(M3) extraction.py(M4) batches.py(M3) indexing.py(M2)
  tests/             see 09-TEST-PLAN.md; fakes.py and factories.py are M4
```

Import dependency rules (roadmap S0.3 "Import dependency rules"):

- `api/*` imports `services/*`, never the other way.
- Only `services/domain.py` writes `CanonicalMemory`, `SourceEvidence` and `MemoryEvent(memory.*)`. Everything else calls it.
- `adapters/*` import nothing from `services/` or `models/` except the dataclasses in `adapters/base.py` and `services/extraction/types.py`.
- `services/extraction/*` imports no models except through `services/candidates.py`.
- Nothing in `universal_memory/` imports `memory.models`. Reuse from the old app is limited to `memory.testing`, `memory.context_assembler.count_tokens`, `memory.sorter.normalize_content` and the chroma client pattern copied (not imported) from `memory.tier_2`.

## 2. M1 to everyone: models and the memory domain service

Module: `universal_memory/services/domain.py`. Owner M1. Consumers M3 (review, manual creation), M2 (edit, revoke), M4 (candidate persistence reads only).

```python
from dataclasses import dataclass
from uuid import UUID

class DomainError(Exception): ...
class NotInScope(DomainError): ...          # object not in ctx.space
class VersionConflict(DomainError):         # stale expected_version
    def __init__(self, current_version: int): ...
class InvalidCandidateState(DomainError): ...
class DuplicateActiveClaim(DomainError):    # unique active claim constraint hit
    def __init__(self, existing_memory_id: UUID): ...
class MissingScope(DomainError):            # ctx.scopes lacks the scope -> 403
    def __init__(self, scope: str): ...
class InvalidClaim(DomainError):            # bad claim, edit or evidence -> 400, errors as in serializer.errors
    def __init__(self, errors: dict[str, list[str]]): ...
class InvalidMemoryState(DomainError): ...  # not active, or superseded by itself -> 409

@dataclass(frozen=True)
class CandidateClaim:
    kind: str
    subject: str        # 1..255
    predicate: str      # 1..255
    value: str          # 1..4000
    language: str = "en"

@dataclass(frozen=True)
class CommitResult:
    memory_id: UUID
    outcome: str          # "applied" | "skipped" | "conflicted"
    created: bool         # False when an identical active memory already existed

class MemoryDomainService:
    """All canonical writes. Every method takes the AuthContext resolved by M2 and re-checks it."""

    def approve_candidate(self, ctx: "AuthContext", candidate_id: UUID, *, edits: dict | None = None,
                          actor_id: UUID) -> CommitResult: ...
    # Scope memory:approve. edits: kind, subject, predicate, value, tags, category (a name), space_is_new;
    # anything else is InvalidClaim, and so is an unknown category without space_is_new (03-CONTRACTS.md 3.9).
    # transactional: locks candidate, validates evidence refs, applies edits, creates CanonicalMemory +
    # SourceEvidence rows, sets candidate.status="applied", committed_memory, emits memory.created/approved.
    # Idempotent: an already-applied candidate returns CommitResult(created=False, outcome="applied").
    # Raises NotInScope, InvalidCandidateState. DuplicateActiveClaim is caught internally -> outcome "skipped".

    def create_manual(self, ctx: "AuthContext", claim: "CandidateClaim", *, tags: list[str], actor_id: UUID) -> UUID: ...
    # Scope memory:propose (ADR-012). Returns the existing memory's id when the space already holds the claim.
    # The memory goes into the category "Other".
    # creates ImportJob(method="manual") + candidate(claim_type="explicit") + approve_candidate in one transaction.

    def update_memory(self, ctx: "AuthContext", memory_id: UUID, *, changes: dict, expected_version: int,
                      actor_id: UUID) -> "CanonicalMemory": ...
    # Scope memory:update. changes: kind, subject, predicate, value, tags, valid_from, valid_until.
    # select_for_update; raises VersionConflict(current) if expected_version != row.version; version += 1; emits memory.edited.
    # Raises DuplicateActiveClaim when the edit equals another active memory. No change -> no new version, no event.

    def revoke_memory(self, ctx: "AuthContext", memory_id: UUID, *, actor_id: UUID) -> None: ...
    # Scope memory:delete. status -> revoked, emits memory.revoked. Repeating it does nothing.
    # Index removal is not implemented: there is no index yet, S4.2 adds it here.

    def supersede(self, ctx: "AuthContext", old_id: UUID, new_id: UUID, *, actor_id: UUID) -> None: ...
    # Scope memory:update. Both must be active, else InvalidMemoryState.
```

The service checks `ctx.scopes` and filters by `ctx.space_id`; it does not re-read membership. Workers call `recheck()` (section 3) before they call it. It reads only `space_id`, `scopes` and `request_id` from the context.

Also from M1: `universal_memory/events/emit.py::record_event(space, event_type: str, *, actor=None, memory=None, candidate=None, import_job=None, payload: dict | None = None, request_id: str = "") -> MemoryEvent`. It raises `ValueError` on an unknown `event_type`, on a row from another space, and on payload keys named `value`, `quote`, `content`, `input_text` at any depth. It checks key names only: never put text under another key.

And: `universal_memory/models/__init__.py::claim_hash(kind, subject, predicate, value) -> str` for `content_hash` and `dedup_key`; `universal_memory/policies/defaults.py::policy_snapshot(policy=None) -> dict` for `ImportJob.policy_snapshot`.

And: `universal_memory/services/spaces.py::ensure_personal_space(user) -> MemorySpace`, which creates the personal space with its seven starter categories on first use and is safe to call on every request.

Stub strategy for consumers before M1 lands: `tests/fakes.py::FakeDomainService` with the same methods backed by dicts, returning `CommitResult`. M3's review tests inject it; M4 does not call the domain service.

## 3. M2 to M3 (and everyone): authorization context

Module: `universal_memory/services/authz.py` and `universal_memory/api/scope.py`. Owner M2. Consumers: every view (M1, M3, M2), every service that takes `ctx`.

```python
from dataclasses import dataclass, field
from uuid import UUID

Scope = str  # "memory:read" | "memory:search" | "memory:propose" | "memory:update" | "memory:delete"
             # | "memory:approve" | "memory:export" | "memory:admin"

class AuthzError(Exception): ...
class NotAuthenticated(AuthzError): ...
class NotAMember(AuthzError): ...        # -> 404 at the API edge (do not disclose existence)
class ScopeDenied(AuthzError):           # -> 403
    def __init__(self, scope: Scope): ...

@dataclass(frozen=True)
class AuthContext:
    user_id: UUID
    space_id: UUID
    space_kind: str            # "personal" | "organization"
    org_id: int | None         # teams.Team pk when organization
    role: str | None           # TeamMember.role when organization, None for personal
    scopes: frozenset[Scope]
    request_id: str = ""

def resolve_personal_space(user) -> AuthContext: ...
# calls M1's ensure_personal_space(user), which creates the space on first use (allowed here and only here)

def resolve_org_space(user, org_id: int) -> AuthContext: ...
# Team must exist and user must be a current TeamMember, else NotAMember. Space get_or_create for the team.
# scopes from role mapping in 03-CONTRACTS.md section 2 plus MemorySpace.access_policy overrides.

def require_scope(ctx: AuthContext, scope: Scope) -> None: ...   # raises ScopeDenied

def recheck(ctx: AuthContext) -> AuthContext: ...
# Re-resolve membership from the database (roadmap S1.2: re-check on sensitive operations; S1.2 acceptance
# "Access revocation takes effect on subsequent operations"). Workers call this before committing.

# scope-aware querysets: the only way views and services obtain rows
def memories_qs(ctx: AuthContext): ...       # CanonicalMemory.objects.filter(space_id=ctx.space_id)
def jobs_qs(ctx: AuthContext): ...           # ImportJob.objects.filter(space_id=ctx.space_id)
def candidates_qs(ctx: AuthContext): ...     # MemoryCandidate.objects.filter(space_id=ctx.space_id)
def events_qs(ctx: AuthContext): ...
```

`api/scope.py`:

```python
def resolve_from_request(request, *, org_id: int | None) -> AuthContext: ...
# authenticate(request) -> NotAuthenticated; then resolve_personal_space or resolve_org_space.

class UMContextMixin:
    """APIView mixin: sets self.ctx before dispatch, maps AuthzError to the envelope (401/404/403)."""
    required_scope: Scope | None = None
```

Workers: Celery payloads carry `user_id`, `space_id`, `org_id` and the task rebuilds the context with `recheck()`; a job never carries a cached permission (roadmap S1.2 "Background jobs cannot bypass the original scope").

Stub strategy before M2 lands: `tests/fakes.py::make_ctx(user_id=..., space_id=..., scopes=ALL_SCOPES)` builds an `AuthContext` directly. Views under test receive it through `UMContextMixin` patched with `tests/fakes.py::StaticScopeMixin`. M3 uses this from day one. The in-memory `FakeSpaceRepository` lets M2 test `resolve_org_space` logic before `MemorySpace` exists.

## 4. M3 to M4: extraction request

Module: `universal_memory/services/extraction/service.py` and `universal_memory/tasks/extraction.py`. Provider M4, consumer M3 (`tasks/imports.py` dispatches extraction after `parsing`).

```python
# services/extraction/types.py (M4)
@dataclass(frozen=True)
class ExtractionPolicy:
    allow_external_extraction: bool
    require_review: bool
    default_sensitivity: str
    max_chunk_tokens: int

@dataclass(frozen=True)
class EvidenceDraft:
    record_id: str
    message_id: str | None
    span_start: int
    span_end: int
    quote: str
    provider: str
    conversation_id: str

@dataclass(frozen=True)
class CandidateDraft:
    kind: str
    subject: str
    predicate: str
    value: str
    language: str
    claim_type: str
    confidence: float
    evidence: tuple[EvidenceDraft, ...]
    tags: tuple[str, ...]
    category: str                # "" or a name of 1..64 characters (03-CONTRACTS.md 3.9)
    space_is_new: bool
    requires_review: bool
    recommended_action: str      # "add" | "review" (dedup/merge are S5)
    dedup_key: str

@dataclass(frozen=True)
class ExtractionOutcome:
    drafts: tuple[CandidateDraft, ...]
    chunks_total: int
    chunks_failed: int
    rejected_candidates: int      # schema or evidence failures
    diagnostics: tuple[str, ...]

class ExtractionError(Exception): ...
class ExtractionUnavailable(ExtractionError): ...   # model endpoint down/timeouts after retries -> job retryable
class ExtractionRejected(ExtractionError): ...      # every chunk returned invalid output -> job failed, not retryable

# services/extraction/service.py (M4)
class ExtractionService:
    def __init__(self, client: "ExtractionModelClient | None" = None, *, chunker=None, validator=None): ...
    def extract(self, records: Sequence[NormalizedRecord], policy: ExtractionPolicy) -> ExtractionOutcome: ...
    # chunk -> prompt -> client.complete_json -> schema validate -> evidence verify -> CandidateDraft
```

Celery task (M4): name `universal_memory.tasks.extract_import_job`, payload `{"job_id": str, "user_id": str, "space_id": str, "org_id": int | None, "attempt": int}`. It loads the records (from `ImportJob.input_text` for S1, from S2.3 batches later), calls `ExtractionService.extract`, then `persist_candidates` (section 5), then calls M3's `jobs.transition(job, "reconciling" | "partially_completed" | "failed")`. M3's `tasks/imports.py::process_import_job` runs `validating -> parsing` and then enqueues `extract_import_job`.

Model client (M4):

```python
class ExtractionModelClient(Protocol):
    def complete_json(self, *, system: str, user: str, schema: dict, timeout_s: int) -> dict: ...
    # raises ExtractionUnavailable on transport errors, ValueError on non-JSON

class MultimodalExtractionClient:   # wraps brain.llm.get_llm_adapter().generate([...]) and json-parses generated_response
class FakeExtractionClient:         # tests: returns canned documents keyed by chunk content hash, or raises on demand
```

Stub strategy before M4 lands: M3 patches `universal_memory.tasks.imports.enqueue_extraction` to a no-op in its state-machine tests and asserts the job stops at `parsing -> extracting` with the right payload.

## 5. M4 to M3: candidate persistence and failure semantics

Module: `universal_memory/services/candidates.py`. Owner M4. Consumer M3 (review reads candidates, exit gate).

```python
@dataclass(frozen=True)
class PersistReport:
    created: int
    duplicates: int        # same dedup_key already in this job
    failed: int

def persist_candidates(job: ImportJob, drafts: Sequence[CandidateDraft], *, chunk_id: str) -> PersistReport: ...
```

Rules:

1. Runs in one `transaction.atomic()` per chunk. `bulk_create(..., ignore_conflicts=True)` on `(import_job, dedup_key)` makes re-runs idempotent.
2. `space` is copied from `job.space`; `sensitivity` from `job.policy_snapshot.default_sensitivity` (S7.2 later replaces this); `status="pending"`.
3. Never touches `ImportJob.state`. It updates `progress` counters only via `F()` expressions and emits `candidates.persisted`. State transitions belong to M3's `jobs.transition`.
4. A chunk that fails to persist raises; the task catches it, increments `progress.failed`, continues with the next chunk, and ends in `partially_completed` if any candidates exist, else `failed`. The job is never left in `extracting` with no owner: the task's `finally` block transitions it (roadmap S1.4 "Extraction failures do not corrupt the import job").

Stub: M3's review tests create `MemoryCandidate` rows with `tests/factories.py::candidate(job, **overrides)` (M4 owns the factory; day one version is a plain `objects.create` wrapper that M3 may write first and M4 adopts).

Added 2026-12-30: copy `tags`, `category` and `space_is_new` from the draft to the candidate. The AI service sends the name as `space`; it is stored as `category`. It comes from a model that read imported text, so treat it as data: cut or drop anything over 64 characters (Postgres refuses it), and set `space_is_new` only when none of the owner's `space.categories` has that name.

## 6. M2 (adapters) to M3 (batch processing) and M4 (pipeline): normalized records and `BaseMemoryAdapter`

Module: `universal_memory/adapters/base.py`. Pinned by M1 on day one (S3.1 formalizes registry and versioning later). Implemented by M2 (chatgpt, claude) and M4 (gemini). Consumed by M3 (`services/batches.py`) and M4 (`services/pipeline.py`).

```python
@dataclass(frozen=True)
class Capabilities:
    provider: str
    adapter_version: str              # semver
    formats: tuple[str, ...]          # "zip", "json", "md"
    methods: tuple[str, ...]          # "archive_upload", "paste"
    limitations: tuple[str, ...]
    required_configuration: tuple[str, ...]

@dataclass(frozen=True)
class ArchiveManifest:
    provider: str
    root: str                         # quarantine directory, already safely extracted by services/storage (M1)
    entries: tuple[str, ...]          # relative paths, validated: no "..", no absolute, no symlinks
    detected_files: dict[str, str]    # logical name -> relative path, e.g. {"conversations": "conversations.json"}
    diagnostics: tuple[str, ...]

@dataclass(frozen=True)
class Checkpoint:
    last_record_id: str | None
    position: int                     # records already yielded

class AdapterError(Exception): ...
class UnsupportedFormat(AdapterError): ...   # detect() negative or validate() failed with a clear diagnostic

class BaseMemoryAdapter(ABC):
    provider: str
    version: str

    @abstractmethod
    def detect(self, entries: Sequence[str], peek: Callable[[str, int], bytes]) -> bool: ...
    # entries are relative paths; peek(path, n) returns the first n bytes. Must not read whole files.

    @abstractmethod
    def validate(self, manifest: ArchiveManifest) -> ArchiveManifest: ...
    # fills detected_files, raises UnsupportedFormat with diagnostics.

    @abstractmethod
    def enumerate_records(self, manifest: ArchiveManifest, checkpoint: Checkpoint | None = None
                          ) -> Iterator[tuple[NormalizedRecord, Checkpoint]]: ...
    # yields in a stable order; resuming from a checkpoint never re-yields a record before it (S2.3).

    @abstractmethod
    def capabilities(self) -> Capabilities: ...
```

`NormalizedRecord` and `NormalizedMessage` are defined in `03-CONTRACTS.md` section 6 and live in `adapters/base.py`.

Registry (M1, S3.1/S3.4): `adapters/registry.py::get_adapter(provider: str) -> BaseMemoryAdapter`, `register(adapter_cls)`, `all_capabilities() -> list[Capabilities]`, `detect_provider(entries, peek) -> str | None`.

Stub strategy: `tests/fakes.py::InMemoryAdapter(records: list[NormalizedRecord])` implements the interface over a list, so M3 builds `services/batches.py` (S2.3) and M4 builds `services/pipeline.py` (S2.4) before any real archive parser exists. M2 tests the real adapters against fixtures in `adapters/fixtures/chatgpt/` (synthetic data only, never a real person's export).

## 7. M3 to M2: export endpoint over M2's service

`services/export.py` (M2): `build_export(ctx: AuthContext, *, status: list[str] | None, kind: list[str] | None, include_evidence: bool) -> dict` returns the document in `03-CONTRACTS.md` section 2.5 and emits `memory.exported`. `api/views/export.py` is also M2's; M3 only wires the route include. No stub needed: M2 owns both sides and S1.6 depends on S1.5 anyway.

## 8. Retrieval seams (revised 2026-12-23; realises S4.1 to S4.4 through R3 to R9)

The original section said the caller passes `max_results` and `token_budget`. Superseded: the caller passes the model and an optional ceiling; the orchestrator sets every number (C1).

```python
# services/authz.py (M2): AuthContext gains
reader: str              # "main_chat" | "room_bot" | "website" | "buddy"
room_id: int | None
buddy_id: str | None
purpose: str
ceiling: int             # 0..3 = D0..D3
memory_on: bool          # the user's opt-in for this buddy
def scope_from_request(request) -> AuthContext: ...        # main chat
def scope_from_call_token(token) -> AuthContext: ...       # buddies
def scope_for_room_bot(room) -> AuthContext: ...
def scope_for_website(channel) -> AuthContext: ...

# retrieval/embeddings.py (M1)
def embed(texts: list[str]) -> list[list[float]]: ...      # 384 numbers per text; the one place to swap the model

# retrieval/search.py (M2)
@dataclass(frozen=True)
class Hit: key: str; index: str; query: str; kind: str; rank: int; score: float; row_id: str
def vector_search(index: str, query: str, scope: AuthContext, k: int) -> list[Hit]: ...
def keyword_search(index: str, query: str, scope: AuthContext, k: int) -> list[Hit]: ...
def run(plan: "Plan", scope: AuthContext) -> list[list[Hit]]: ...
def rrf(lists: list[list[Hit]], k: int = settings.RETRIEVAL_RRF_K) -> list[Hit]: ...

# retrieval/router.py (M3)
@dataclass(frozen=True)
class Plan: indexes: tuple[str, ...]; queries: tuple[str, ...]; needs_history: bool
def allowed_indexes(scope: AuthContext, chat: "ChatRef | None") -> list[str]: ...   # rules only
def plan(question: str, scope: AuthContext, chat: "ChatRef | None") -> Plan: ...  # one model call, validated JSON, falls back to rules + one query

# retrieval/rerank.py (M4)
def order(question: str, candidates: list[Hit]) -> list[Hit]: ...   # 0..1 scores, 2.5 s limit, keeps merge order on failure

# retrieval/budget.py (M3)
def ceiling(model: "ModelInfo", scope: AuthContext, ceiling_tokens: int | None) -> int: ...

# retrieval/history.py (M4)
def assemble(chat: "ChatRef", question: str, ceiling: int, plan: Plan) -> "HistoryBundle": ...

# retrieval/orchestrator.py (M3)
def build_context(question: str, scope: AuthContext, model: "ModelInfo", chat: "ChatRef | None" = None,
                  ceiling_tokens: int | None = None) -> "ContextPackage": ...

# services/gateway.py (M3)
class ContextGateway:
    def request_context(self, scope: AuthContext, question: str, model: "ModelInfo", chat: "ChatRef | None" = None,
                        ceiling_tokens: int | None = None) -> "ContextPackage": ...
    # checks consent and ceiling, calls build_context, writes memory.disclosed + RetrievalLog, returns the package of 10-RETRIEVAL-PLAN.md section 7
```

Fakes (M4, `tests/fakes.py`): `FakeEmbed` (deterministic hashed bag of words, 384 dims), `FakePlanClient`, `FakeRerankClient`, `FakeGateway`. Every retrieval test uses them; no test calls a provider.

### 8 (original text, kept for reference)

Pinned later (S4), listed so names are reserved: `services/retrieval.py::RetrievalService.retrieve(ctx, query: RetrievalQuery) -> RetrievalResult` where `RetrievalQuery(text, intent, filters, max_results, token_budget, policy)` and `RetrievalResult(items: list[RetrievedMemory], omitted: int, omission_reasons: dict, token_estimate: int, disclosure_id: UUID)`. `services/semantic.py::SemanticIndex.search(ctx, text, k) -> list[tuple[UUID, float]]` (M2) is a ranking input only; `RetrievalService` re-joins every id to `memories_qs(ctx)` before returning anything (same rule as `memory/tier_2.py:199-201`).

## 9. Feature flag and test fakes

- `UM_ENABLED` (ADR-010): `universal_memory/urls.py` returns an empty `urlpatterns` when false, so the feature is dark on `main` until the S1 exit gate. API tests use `@override_settings(ROOT_URLCONF="universal_memory.urls_testing")`; overriding `UM_ENABLED` alone still gives 404 (ADR-010). New includes go in `routes`, not `urlpatterns`.
- `tests/fakes.py` (M4 owns the file; each seat adds its own fake in a PR M4 reviews within a day): `FakeDomainService`, `make_ctx`, `StaticScopeMixin`, `FakeSpaceRepository`, `FakeExtractionClient`, `InMemoryAdapter`, `FakeQuarantine`.
- `tests/factories.py` (M4): `user()`, `team(with_members=...)`, `space()`, `job()`, `candidate()`, `memory()`, `evidence()`. Plain functions over `objects.create`; no factory library (none in `requirements.txt`).
- Settings override used by every test module that touches extraction: `@override_settings(UM_EXTRACTION_CLIENT="universal_memory.tests.fakes.FakeExtractionClient")`.
