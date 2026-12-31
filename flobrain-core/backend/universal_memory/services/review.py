"""Candidate review (S1.5, M3): edit, approve, reject, skip, defer, and the job's end.

Approval goes through M1's ``MemoryDomainService``, the only writer of memories; this
module never creates one. A wording change made by the reviewer is passed to it as
``edits`` at approval, so the memory is marked as confirmed by the user (M1's STATE).

Every decision locks the job row first, so decisions on one job happen one at a time and
the job moves on exactly once. Rule approved 2026-12-31: the job stays ``review_required``
while candidates are ``pending`` or ``deferred``; then it ends ``completed``, or
``partially_completed`` if some parts failed in extraction or a candidate failed or conflicted.
"""
from __future__ import annotations

from uuid import UUID

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from universal_memory.events.emit import record_event
from universal_memory.models import ImportJob, MemoryCandidate, MemoryCategory, MemoryEvent
from universal_memory.services import authz, ingestion, jobs
from universal_memory.services.domain import InvalidCandidateState, InvalidClaim, MemoryDomainService
from users.models import User

_S = MemoryCandidate.Status
OPEN = (_S.PENDING, _S.DEFERRED)
TARGETS = {"reject": _S.REJECTED, "skip": _S.SKIPPED, "defer": _S.DEFERRED}
STORED_EDITS = ("tags", "category", "space_is_new")


class InvalidCandidateAction(Exception):
    """The candidate or its job is not in a state that allows this. Maps to 409."""

    code = "invalid_state_transition"


def get_candidate(ctx, candidate_id: UUID, *, lock: bool = False) -> MemoryCandidate:
    rows = authz.candidates_qs(ctx).select_related("import_job__space")
    if lock:
        rows = rows.select_for_update(of=("self",))
    candidate = rows.filter(id=candidate_id).first()
    if candidate is None:
        raise authz.NotFound("Not found.")
    return candidate


def list_candidates(ctx, job_id: UUID):
    ingestion.get_job(ctx, job_id)
    return authz.candidates_qs(ctx).filter(import_job_id=job_id).order_by("created_at", "id")


def _event(ctx, candidate, action: str, actor_id, fields=None) -> None:
    payload = {"candidate_id": str(candidate.id), "action": action}
    if fields:
        payload["fields_edited"] = sorted(fields)
    record_event(
        candidate.import_job.space, MemoryEvent.Type.CANDIDATE_REVIEWED, actor=User.objects.get(pk=actor_id),
        candidate=candidate, import_job=candidate.import_job, payload=payload, request_id=ctx.request_id,
    )


def _check_space(candidate, changes: dict) -> dict:
    """A typed name must be one of the owner's spaces unless it is marked new (as M1's approval checks)."""
    if "category" in changes:
        changes = {"space_is_new": False, **changes}
        known = MemoryCategory.objects.filter(space_id=candidate.space_id, name__iexact=changes["category"])
        if not changes["space_is_new"] and not known.exists():
            raise InvalidClaim({"category": ["No such space. Set space_is_new to create it."]})
    return changes


def edit(ctx, candidate_id: UUID, changes: dict, *, actor_id: UUID) -> MemoryCandidate:
    """Tags and the suggested space, kept on the candidate until it is decided."""
    with transaction.atomic():
        candidate = get_candidate(ctx, candidate_id, lock=True)
        if candidate.status not in OPEN:
            raise InvalidCandidateAction()
        changes = _check_space(candidate, changes)
        for name in STORED_EDITS:
            if name in changes:
                setattr(candidate, name, changes[name])
        candidate.save()
        _event(ctx, candidate, "edit", actor_id, changes)
    return candidate


def _counts(job_id) -> dict:
    by = MemoryCandidate.objects.filter(import_job_id=job_id).aggregate(
        candidates=Count("id"),
        **{name: Count("id", filter=Q(status=name)) for name in ("applied", "skipped", "rejected", "conflicted", "failed")},
        approved=Count("id", filter=Q(status=_S.APPROVED) | Q(committed_memory__isnull=False)),
    )
    return by


def _settle(job: ImportJob, actor: str, ctx, actor_id) -> None:
    """Update the counts; end the job when nothing is left to decide."""
    counts = _counts(job.id)
    remaining = MemoryCandidate.objects.filter(import_job_id=job.id, status__in=OPEN).exists()
    partial = bool((job.progress or {}).get("failed")) or counts["failed"] or counts["conflicted"]
    to = "partially_completed" if partial else "completed"
    if remaining:
        if actor == jobs.OWNER:
            ImportJob.objects.filter(id=job.id).update(counts={**(job.counts or {}), **counts})
            return
        to = "review_required"

    def store(row):
        row.counts = {**(row.counts or {}), **counts}

    jobs.move(job.id, to, actor=actor, actor_id=actor_id, request_id=ctx.request_id, before_save=store)


def _open_job(ctx, candidate) -> ImportJob:
    job = ImportJob.objects.select_for_update().get(id=candidate.import_job_id, space_id=ctx.space_id)
    if job.state != ImportJob.State.REVIEW_REQUIRED:
        raise InvalidCandidateAction()
    return job


def approve(ctx, candidate_id: UUID, *, actor_id: UUID, edits: dict | None = None):
    """Returns ``(candidate, CommitResult)``. Approving again returns the same memory."""
    authz.require_scope(ctx, authz.APPROVE)
    service = MemoryDomainService()
    with transaction.atomic():
        candidate = get_candidate(ctx, candidate_id)
        if candidate.committed_memory_id and candidate.status in (_S.APPLIED, _S.SKIPPED):
            return candidate, service.approve_candidate(ctx, candidate.id, actor_id=actor_id)
        job = _open_job(ctx, candidate)
        if edits:
            edits = _check_space(candidate, edits)
        jobs.move(job.id, "committing", actor=jobs.OWNER, actor_id=actor_id, request_id=ctx.request_id)
        result = service.approve_candidate(ctx, candidate.id, edits=edits or None, actor_id=actor_id)
        job.refresh_from_db()
        _settle(job, jobs.SERVICE, ctx, actor_id)
    candidate.refresh_from_db()
    return candidate, result


def decide(ctx, candidate_id: UUID, action: str, *, actor_id: UUID, reason: str = "") -> MemoryCandidate:
    """``reject``, ``skip`` or ``defer``. Repeating the same decision changes nothing."""
    authz.require_scope(ctx, authz.APPROVE)
    target = TARGETS[action]
    with transaction.atomic():
        candidate = get_candidate(ctx, candidate_id)
        if candidate.status == target:
            return candidate
        job = _open_job(ctx, candidate)
        candidate = get_candidate(ctx, candidate_id, lock=True)
        if candidate.status not in OPEN:
            raise InvalidCandidateAction()
        candidate.status = target
        candidate.reviewed_by_id = actor_id
        candidate.reviewed_at = timezone.now()
        if action == "reject":
            candidate.review_note = reason
        candidate.save()
        _event(ctx, candidate, action, actor_id)
        _settle(job, jobs.OWNER, ctx, actor_id)
    return candidate


MAX_BATCH = 200  # PROPOSED (03-CONTRACTS.md 2.2)
_OUTCOME = {"reject": "rejected", "skip": "skipped", "defer": "deferred"}
_ERRORS = (  # what one failed decision reports; never text from the request
    (authz.NotFound, "not_found"),
    (InvalidCandidateAction, "invalid_state_transition"),
    (InvalidCandidateState, "invalid_state_transition"),
    (InvalidClaim, "validation_error"),
)


def batch(ctx, job_id: UUID, decisions: list[dict], *, actor_id: UUID) -> dict:
    """Each decision on its own: one that fails is reported and the others still count."""
    authz.require_scope(ctx, authz.APPROVE)
    ingestion.get_job(ctx, job_id)
    counts = dict.fromkeys(("approved", "applied", "skipped", "rejected", "conflicted", "failed"), 0)
    results = []
    for decision in decisions:
        candidate_id, action = decision["candidate_id"], decision["action"]
        result = {"candidate_id": str(candidate_id)}
        try:
            with transaction.atomic():
                if not authz.candidates_qs(ctx).filter(id=candidate_id, import_job_id=job_id).exists():
                    raise authz.NotFound("Not found.")
                if action == "approve":
                    _, done = approve(ctx, candidate_id, actor_id=actor_id, edits=decision.get("edits"))
                    result |= {"outcome": done.outcome, "memory_id": str(done.memory_id)}
                    counts["approved"] += 1
                else:
                    decide(ctx, candidate_id, action, actor_id=actor_id, reason=decision.get("reason", ""))
                    result["outcome"] = _OUTCOME[action]
        except tuple(kind for kind, _ in _ERRORS) as exc:
            code = next(code for kind, code in _ERRORS if isinstance(exc, kind))
            result |= {"outcome": "failed", "error": code}
        if result["outcome"] in counts:
            counts[result["outcome"]] += 1
        results.append(result)
    return {"counts": counts, "results": results}
