"""The only writer of canonical memories and their evidence (04-INTERFACES.md section 2).

Every method takes the caller's resolved AuthContext, checks the scope it needs
and only touches rows in ``ctx.space_id``. Exceptions name fields, never values.
Membership is not re-read from the database here: that is ``recheck()`` in
``services/authz.py`` (S1.2), which workers must call before they commit.
"""
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from django.db import IntegrityError, transaction
from django.utils import timezone

from universal_memory.events.emit import record_event
from universal_memory.models import (
    CanonicalMemory,
    ImportJob,
    MemoryCandidate,
    MemoryCategory,
    MemoryEvent,
    MemoryKind,
    MemorySpace,
    Provider,
    SourceEvidence,
    claim_hash,
)
from universal_memory.policies.defaults import policy_snapshot
from universal_memory.services.spaces import FALLBACK_CATEGORY
from users.models import User

MAX_VALUE_CHARS = 4000  # 03-CONTRACTS.md section 5
MAX_CATEGORY_CHARS = MemoryCategory._meta.get_field("name").max_length

CLAIM_FIELDS = ("kind", "subject", "predicate", "value")
APPROVAL_EDITS = frozenset({*CLAIM_FIELDS, "tags", "category", "space_is_new"})
MEMORY_CHANGES = frozenset({*CLAIM_FIELDS, "tags", "valid_from", "valid_until"})

_Candidate = MemoryCandidate.Status
_Memory = CanonicalMemory.Status
_Verification = CanonicalMemory.Verification

APPROVABLE = frozenset(
    {_Candidate.PENDING, _Candidate.APPROVED, _Candidate.DEFERRED, _Candidate.CONFLICTED, _Candidate.FAILED}
)

# What a claim counts as when it is approved without an edit. Only the user's own
# explicit statement, or a claim the user rewrote, becomes user_confirmed.
_VERIFICATION = {
    MemoryCandidate.ClaimType.EXPLICIT: _Verification.USER_CONFIRMED,
    MemoryCandidate.ClaimType.INFERRED: _Verification.INFERRED,
    MemoryCandidate.ClaimType.ASSISTANT_SUGGESTED: _Verification.ASSISTANT_SUGGESTED,
    MemoryCandidate.ClaimType.IMPORTED_SUMMARY: _Verification.IMPORTED_SUMMARY,
    MemoryCandidate.ClaimType.THIRD_PARTY: _Verification.UNVERIFIED,
    MemoryCandidate.ClaimType.HYPOTHETICAL: _Verification.UNVERIFIED,
}


class MemoryContext(Protocol):
    """The part of ``services.authz.AuthContext`` (S1.2) this service reads."""

    space_id: UUID
    scopes: frozenset[str]
    request_id: str


class DomainError(Exception):
    pass


class NotInScope(DomainError):
    """No such row in the caller's space. The API answers 404."""


class MissingScope(DomainError):
    """The caller lacks a scope. The API answers 403."""

    def __init__(self, scope: str):
        super().__init__(f"Missing scope {scope}.")
        self.scope = scope


class InvalidClaim(DomainError):
    """Bad claim, edit or evidence. ``errors`` is shaped like ``serializer.errors``."""

    def __init__(self, errors: dict[str, list[str]]):
        super().__init__(f"Invalid fields: {', '.join(sorted(errors))}.")
        self.errors = errors


class VersionConflict(DomainError):
    def __init__(self, current_version: int):
        super().__init__(f"The memory is at version {current_version}.")
        self.current_version = current_version


class InvalidCandidateState(DomainError):
    pass


class InvalidMemoryState(DomainError):
    pass


class DuplicateActiveClaim(DomainError):
    def __init__(self, existing_memory_id: UUID):
        super().__init__(f"Memory {existing_memory_id} already holds this claim.")
        self.existing_memory_id = existing_memory_id


@dataclass(frozen=True)
class CandidateClaim:
    kind: str
    subject: str
    predicate: str
    value: str
    language: str = "en"


@dataclass(frozen=True)
class CommitResult:
    memory_id: UUID
    outcome: str  # "applied" | "skipped" | "conflicted"
    created: bool  # False when no new memory was written


class MemoryDomainService:
    """All canonical writes. Each public method is one transaction."""

    @transaction.atomic
    def approve_candidate(
        self, ctx: MemoryContext, candidate_id: UUID, *, edits: dict | None = None, actor_id: UUID
    ) -> CommitResult:
        """Turn a candidate into a memory. Approving it again returns the same memory.

        A claim the space already holds is not stored twice: the candidate becomes
        ``skipped`` and the result points at the existing memory.

        ``edits`` may replace the claim fields, ``tags``, ``category`` (a name) and
        ``space_is_new``. See ``_category`` for where the memory ends up.
        """
        _require(ctx, "memory:approve")
        return self._approve(ctx, candidate_id, edits=edits or {}, actor_id=actor_id)

    @transaction.atomic
    def create_manual(
        self, ctx: MemoryContext, claim: CandidateClaim, *, tags: list[str], actor_id: UUID
    ) -> UUID:
        """Store a claim the user typed (ADR-012): job, explicit candidate and approval together.

        Needs ``memory:propose`` only, as the ADR says. Returns the existing
        memory's id when the space already holds the claim.
        """
        _require(ctx, "memory:propose")
        _validate({**asdict(claim), "tags": tags})
        space = _space(ctx)
        now = timezone.now()
        job = ImportJob.objects.create(
            space=space,
            created_by_id=actor_id,
            method=ImportJob.Method.MANUAL,
            source_provider=Provider.FLOBRAIN,
            state=ImportJob.State.COMPLETED,
            policy_snapshot=policy_snapshot(),
            started_at=now,
            finished_at=now,
        )
        _emit(
            ctx, space, MemoryEvent.Type.JOB_CREATED, actor_id, import_job=job,
            payload={"method": job.method, "source_provider": job.source_provider, "has_idempotency_key": False},
        )
        candidate = MemoryCandidate.objects.create(
            import_job=job,
            space=space,
            kind=claim.kind,
            subject=claim.subject,
            predicate=claim.predicate,
            value=claim.value,
            language=claim.language,
            claim_type=MemoryCandidate.ClaimType.EXPLICIT,
            confidence=1.0,
            sensitivity=space.default_sensitivity,
            dedup_key=claim_hash(claim.kind, claim.subject, claim.predicate, claim.value),
        )
        result = self._approve(ctx, candidate.id, edits={"tags": tags}, actor_id=actor_id)
        applied = result.outcome == "applied"
        job.counts = {
            "candidates": 1, "approved": 1, "applied": int(applied), "skipped": int(not applied),
            "rejected": 0, "conflicted": 0, "failed": 0,
        }
        job.save(update_fields=["counts", "updated_at"])
        return result.memory_id

    @transaction.atomic
    def update_memory(
        self, ctx: MemoryContext, memory_id: UUID, *, changes: dict, expected_version: int, actor_id: UUID
    ) -> CanonicalMemory:
        """Edit an active memory if ``expected_version`` is still current."""
        _require(ctx, "memory:update")
        memory = _lock_memory(ctx, memory_id)
        if memory.status != _Memory.ACTIVE:
            raise InvalidMemoryState("Only an active memory can be edited.")
        if memory.version != expected_version:
            raise VersionConflict(memory.version)
        _refuse_unknown(changes, MEMORY_CHANGES)
        _validate(changes)
        changed = sorted(name for name, new in changes.items() if getattr(memory, name) != new)
        if not changed:
            return memory
        for name in changed:
            setattr(memory, name, changes[name])
        if memory.valid_from and memory.valid_until and memory.valid_until <= memory.valid_from:
            raise InvalidClaim({"valid_until": ["Must be after valid_from."]})
        if set(changed) & set(CLAIM_FIELDS):
            memory.content_hash = claim_hash(memory.kind, memory.subject, memory.predicate, memory.value)
            memory.verification_status = _Verification.USER_CONFIRMED
            memory.embedding = None  # made from the old text
        memory.version += 1
        _save_unique(memory)
        _emit(
            ctx, memory.space, MemoryEvent.Type.MEMORY_EDITED, actor_id, memory=memory,
            payload={
                "memory_id": str(memory.id), "fields": changed,
                "from_version": expected_version, "to_version": memory.version,
            },
        )
        return memory

    @transaction.atomic
    def revoke_memory(self, ctx: MemoryContext, memory_id: UUID, *, actor_id: UUID) -> None:
        """Take a memory out of use at once. Revoking it again does nothing.

        The row stays (physical deletion is S7.4). Its vector is cleared here, and
        the database clears its search words when the status changes.
        """
        _require(ctx, "memory:delete")
        memory = _lock_memory(ctx, memory_id, include_gone=True)
        if memory.status in (_Memory.REVOKED, _Memory.DELETED):
            return
        memory.status = _Memory.REVOKED
        memory.embedding = None
        memory.save(update_fields=["status", "embedding", "updated_at"])
        _emit(
            ctx, memory.space, MemoryEvent.Type.MEMORY_REVOKED, actor_id, memory=memory,
            payload={"memory_id": str(memory.id)},
        )

    @transaction.atomic
    def supersede(self, ctx: MemoryContext, old_id: UUID, new_id: UUID, *, actor_id: UUID) -> None:
        """Replace one active memory by another active one. Repeating the call does nothing."""
        _require(ctx, "memory:update")
        if old_id == new_id:
            raise InvalidMemoryState("A memory cannot supersede itself.")
        # Always the same lock order, so two opposite calls cannot deadlock.
        locked = {pk: _lock_memory(ctx, pk) for pk in sorted((old_id, new_id))}
        old, new = locked[old_id], locked[new_id]
        if old.status == _Memory.SUPERSEDED and old.superseded_by_id == new.id:
            return
        if old.status != _Memory.ACTIVE or new.status != _Memory.ACTIVE:
            raise InvalidMemoryState("Both memories must be active.")
        old.status = _Memory.SUPERSEDED
        old.superseded_by = new
        old.embedding = None
        old.save(update_fields=["status", "superseded_by", "embedding", "updated_at"])
        _emit(
            ctx, old.space, MemoryEvent.Type.MEMORY_SUPERSEDED, actor_id, memory=old,
            payload={"memory_id": str(old.id), "superseded_by": str(new.id)},
        )

    def _approve(self, ctx, candidate_id, *, edits, actor_id) -> CommitResult:
        candidate = (
            MemoryCandidate.objects.select_for_update()
            .filter(space_id=ctx.space_id, id=candidate_id)
            .first()
        )
        if candidate is None:
            raise NotInScope("No such candidate.")
        if candidate.committed_memory_id and candidate.status in (_Candidate.APPLIED, _Candidate.SKIPPED):
            return CommitResult(candidate.committed_memory_id, str(candidate.status), created=False)
        if candidate.status not in APPROVABLE:
            raise InvalidCandidateState(f"A candidate that is {candidate.status} cannot be approved.")

        _refuse_unknown(edits, APPROVAL_EDITS)
        claim = {name: edits.get(name, getattr(candidate, name)) for name in CLAIM_FIELDS}
        tags = edits.get("tags", candidate.tags)
        _validate({**edits, **claim, "tags": tags})
        job = candidate.import_job
        rows = _evidence_rows(candidate, job)

        rewritten = any(claim[name] != getattr(candidate, name) for name in CLAIM_FIELDS)
        memory = CanonicalMemory(
            space_id=candidate.space_id,
            created_by_id=actor_id,
            **claim,
            language=candidate.language,
            sensitivity=candidate.sensitivity,
            verification_status=(
                _Verification.USER_CONFIRMED if rewritten else _VERIFICATION[candidate.claim_type]
            ),
            confidence=candidate.confidence,
            tags=tags,
            policy=job.policy,
            content_hash=claim_hash(**claim),
            import_job=job,
        )
        try:
            # Together, so a duplicate claim does not leave a new, empty category.
            with transaction.atomic():
                memory.category = _category(candidate, edits, actor_id)
                _save_unique(memory)
        except DuplicateActiveClaim as duplicate:
            self._close(candidate, _Candidate.SKIPPED, duplicate.existing_memory_id, actor_id)
            return CommitResult(duplicate.existing_memory_id, "skipped", created=False)

        for row in rows:
            row.memory = memory
        SourceEvidence.objects.bulk_create(rows)
        self._close(candidate, _Candidate.APPLIED, memory.id, actor_id)
        links = {"memory": memory, "candidate": candidate, "import_job": job}
        ids = {"memory_id": str(memory.id)}
        _emit(
            ctx, memory.space, MemoryEvent.Type.MEMORY_CREATED, actor_id, **links,
            payload={**ids, "candidate_id": str(candidate.id), "kind": memory.kind},
        )
        _emit(ctx, memory.space, MemoryEvent.Type.MEMORY_APPROVED, actor_id, **links, payload=ids)
        return CommitResult(memory.id, "applied", created=True)

    @staticmethod
    def _close(candidate, status, memory_id, actor_id) -> None:
        candidate.status = status
        candidate.committed_memory_id = memory_id
        candidate.reviewed_by_id = actor_id
        candidate.reviewed_at = timezone.now()
        candidate.save(
            update_fields=["status", "committed_memory", "reviewed_by", "reviewed_at", "updated_at"]
        )


def _require(ctx: MemoryContext, scope: str) -> None:
    if scope not in ctx.scopes:
        raise MissingScope(scope)


def _space(ctx: MemoryContext) -> MemorySpace:
    space = MemorySpace.objects.filter(id=ctx.space_id).first()
    if space is None:
        raise NotInScope("No such memory space.")
    return space


def _category(candidate: MemoryCandidate, edits: dict, actor_id: UUID) -> MemoryCategory | None:
    """The category an approved memory goes into.

    A missing one is created only when it is marked as new. Otherwise a name the
    reviewer typed is refused, and a suggested one falls back to "Other", or to
    none if the owner has no "Other".
    """
    typed = "category" in edits
    name = " ".join(edits.get("category", candidate.category).split())
    # The candidate's mark is about the candidate's own suggestion only.
    is_new = edits.get("space_is_new", candidate.space_is_new and not typed)
    owned = MemoryCategory.objects.filter(space_id=candidate.space_id)
    if name and is_new:
        return owned.get_or_create(
            space_id=candidate.space_id, name__iexact=name, defaults={"name": name, "created_by_id": actor_id}
        )[0]
    found = owned.filter(name__iexact=name).first()
    if found is None and typed:
        raise InvalidClaim({"category": ["No such category. Set space_is_new to create it."]})
    return found or owned.filter(name__iexact=FALLBACK_CATEGORY).first()


def _lock_memory(ctx: MemoryContext, memory_id: UUID, *, include_gone: bool = False) -> CanonicalMemory:
    """The memory, locked. Revoked and deleted ones count as missing unless asked for."""
    rows = CanonicalMemory.objects.select_for_update().filter(space_id=ctx.space_id, id=memory_id)
    if not include_gone:
        rows = rows.exclude(status__in=[_Memory.REVOKED, _Memory.DELETED])
    memory = rows.first()
    if memory is None:
        raise NotInScope("No such memory.")
    return memory


def _save_unique(memory: CanonicalMemory) -> None:
    """Save, turning the unique active claim constraint into DuplicateActiveClaim.

    The database decides, so two approvals of one claim at the same moment
    cannot both succeed. The savepoint keeps the outer transaction usable.
    """
    try:
        with transaction.atomic():
            memory.save()
    except IntegrityError:
        existing = (
            CanonicalMemory.objects.filter(
                space_id=memory.space_id, content_hash=memory.content_hash, status=_Memory.ACTIVE
            )
            .exclude(id=memory.id)
            .values_list("id", flat=True)
            .first()
        )
        if existing is None:
            raise
        raise DuplicateActiveClaim(existing) from None


def _refuse_unknown(changes: dict, allowed: frozenset[str]) -> None:
    unknown = set(changes) - allowed
    if unknown:
        raise InvalidClaim({name: ["This field cannot be changed."] for name in unknown})


def _validate(fields: dict) -> None:
    """Check whichever claim fields are present."""
    errors = {}
    if "kind" in fields and fields["kind"] not in MemoryKind.values:
        errors["kind"] = ["Unknown kind."]
    for name, limit in (
        ("subject", 255), ("predicate", 255), ("value", MAX_VALUE_CHARS), ("language", 8)
    ):
        if name in fields:
            text = fields[name]
            if not isinstance(text, str) or not text.strip() or len(text) > limit:
                errors[name] = [f"Must be text of 1 to {limit} characters."]
    if "category" in fields:
        name = fields["category"]
        if not isinstance(name, str) or not name.strip() or len(name) > MAX_CATEGORY_CHARS:
            errors["category"] = [f"Must be text of 1 to {MAX_CATEGORY_CHARS} characters."]
    if not isinstance(fields.get("space_is_new", False), bool):
        errors["space_is_new"] = ["Must be true or false."]
    if "tags" in fields:
        tags = fields["tags"]
        if not isinstance(tags, list) or not all(isinstance(tag, str) and tag.strip() for tag in tags):
            errors["tags"] = ["Must be a list of non-empty strings."]
    for name in ("valid_from", "valid_until"):
        moment = fields.get(name)
        if moment is not None and not (isinstance(moment, datetime) and timezone.is_aware(moment)):
            errors[name] = ["Must be a date and time with a time zone."]
    if errors:
        raise InvalidClaim(errors)


def _evidence_rows(candidate: MemoryCandidate, job: ImportJob) -> list[SourceEvidence]:
    """Unsaved evidence for a candidate; its EvidenceRefs are checked for shape.

    That a quote really occurs in the source is checked at extraction (S1.4),
    while the source text still exists.
    """
    if job.method == ImportJob.Method.MANUAL:
        return [SourceEvidence(import_job=job, provider=SourceEvidence.MANUAL)]
    refs = candidate.evidence
    if not isinstance(refs, list) or not refs or not all(_is_evidence_ref(ref) for ref in refs):
        raise InvalidClaim({"evidence": ["Needs at least one valid evidence reference."]})
    return [
        SourceEvidence(
            import_job=job,
            provider=ref.get("provider") or job.source_provider,
            source_record_id=ref["record_id"],
            conversation_id=ref.get("conversation_id") or "",
            message_id=ref.get("message_id") or "",
            span_start=ref["span_start"],
            span_end=ref["span_end"],
            quote=ref["quote"],
        )
        for ref in refs
    ]


def _is_evidence_ref(ref) -> bool:
    if not isinstance(ref, dict):
        return False
    start, end, quote = ref.get("span_start"), ref.get("span_end"), ref.get("quote")
    ids = [ref.get("record_id"), ref.get("conversation_id") or "", ref.get("message_id") or ""]
    return (
        type(start) is int
        and type(end) is int
        and 0 <= start < end
        and isinstance(quote, str)
        and len(quote) == end - start
        and all(isinstance(value, str) and len(value) <= 255 for value in ids)
        and bool(ids[0])
        and (ref.get("provider") or Provider.OTHER) in Provider.values
    )


def _emit(ctx: MemoryContext, space: MemorySpace, event_type: str, actor_id: UUID, **kwargs) -> None:
    actor = User.objects.get(pk=actor_id)
    record_event(space, event_type, actor=actor, request_id=ctx.request_id, **kwargs)
