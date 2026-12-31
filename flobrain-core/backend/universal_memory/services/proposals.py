"""R11 (M3 part): a buddy suggests memories (03-CONTRACTS.md section 9.3, ``POST {p}/proposals/``).

Each call becomes one ``external_proposal`` job whose suggestions are candidates that need review, as for
an import. Nothing becomes a memory before the user approves it through M1's domain service. The buddy
cannot set owner, space, status or sensitivity; its rights come from the registry and are read again here.

Until M1 adds ``proposed_by_buddy`` and ``data_class`` to ``MemoryCandidate``, the buddy is kept on the job
(``input_ref`` ``buddy:<id>``) and the class to store at in ``policy_snapshot["data_class_floor"]``.
"""
from __future__ import annotations

from django.db import IntegrityError, transaction

from universal_memory.core.access.context import BUDDY, PERSONAL_DATA
from universal_memory.events.emit import record_event
from universal_memory.models import CanonicalMemory, ImportJob, MemoryCandidate, MemoryEvent, Provider
from universal_memory.models.memories import claim_hash
from universal_memory.services import authz, jobs
from universal_memory.services.ingestion import _policy, _replay, fingerprint
from users.models import User

OUTCOMES = ("approved", "applied", "skipped", "rejected", "conflicted", "failed")


def data_class_floor(ctx) -> int:
    """At the buddy's class or higher (C31); never below the personal class memories have by default."""
    return max(ctx.ceiling, PERSONAL_DATA)


def propose(ctx, claims: list[dict | None], *, purpose: str, idempotency_key: str | None = None):
    """``claims``: each checked claim, or None for one that failed its checks (counted ``rejected``).
    Returns ``(job, counts, created)``; ``created`` is False for an identical replay of the key."""
    if ctx.reader != BUDDY:
        raise authz.AccessDenied("Only a buddy proposes memories.")
    authz.require_scope(ctx, authz.PROPOSE)
    ctx = authz.recheck(ctx)  # today's grant, never more than the call had
    authz.require_scope(ctx, authz.PROPOSE)
    print_ = fingerprint({"claims": claims, "purpose": purpose, "space_id": str(ctx.space_id),
                          "buddy_id": ctx.buddy_id})
    if idempotency_key and (existing := _replay(idempotency_key, ctx.user_id, print_)):
        return existing, existing.counts.get("proposal", {}), False
    try:
        with transaction.atomic():
            job = _store(ctx, claims, purpose, idempotency_key, print_)
    except IntegrityError:  # the same key twice at once: the other request won
        if not idempotency_key or (existing := _replay(idempotency_key, ctx.user_id, print_)) is None:
            raise
        return existing, existing.counts.get("proposal", {}), False
    return job, job.counts["proposal"], True


def _store(ctx, claims, purpose, idempotency_key, print_) -> ImportJob:
    job = ImportJob.objects.create(
        space_id=ctx.space_id, created_by_id=ctx.user_id, method=ImportJob.Method.EXTERNAL_PROPOSAL,
        source_provider=Provider.OTHER, input_ref=f"buddy:{ctx.buddy_id}",
        policy_snapshot={**_policy(ctx, {"require_review": True}), "data_class_floor": data_class_floor(ctx)},
        idempotency_key=idempotency_key or None, request_fingerprint=print_,
    )
    record_event(job.space, MemoryEvent.Type.JOB_CREATED, actor=User.objects.get(pk=ctx.user_id), import_job=job,
                 request_id=ctx.request_id, payload={"method": job.method, "buddy_id": ctx.buddy_id,
                                                     "purpose": purpose, "has_idempotency_key": bool(idempotency_key)})
    counts = dict.fromkeys(OUTCOMES, 0)
    known = set(CanonicalMemory.objects.filter(space_id=ctx.space_id, status=CanonicalMemory.Status.ACTIVE)
                .values_list("content_hash", flat=True))
    saved = 0
    for claim in claims:
        if claim is None:
            counts["rejected"] += 1
            continue
        key = claim_hash(claim["kind"], claim["subject"], claim["predicate"], claim["value"])
        if key in known:  # the user has it already, or it came twice in this call
            counts["skipped"] += 1
            continue
        known.add(key)
        MemoryCandidate.objects.create(
            import_job=job, space_id=ctx.space_id, dedup_key=key, sensitivity=job.space.default_sensitivity,
            requires_review=True, claim_type=MemoryCandidate.ClaimType.INFERRED,
            recommended_action=MemoryCandidate.Action.REVIEW, **claim,
        )
        saved += 1

    def finish(job):
        job.progress = {"total": len(claims), "processed": len(claims), "succeeded": saved,
                        "skipped": counts["skipped"], "failed": counts["rejected"], "checkpoint": None}
        job.counts = {"candidates": saved, "proposal": counts}

    for state in ("validating", "parsing", "extracting"):
        jobs.move(job.id, state, actor=jobs.WORKER, request_id=ctx.request_id)
    if saved:
        jobs.move(job.id, "reconciling", actor=jobs.WORKER, request_id=ctx.request_id, before_save=finish,
                  reason_code="some_parts_failed" if counts["rejected"] else None)
        return jobs.move(job.id, "review_required", actor=jobs.WORKER, request_id=ctx.request_id)

    def nothing(job):
        finish(job)
        job.error = {"code": "nothing_to_review", "message": "No new memory to review.", "retryable": False}

    return jobs.move(job.id, "failed", actor=jobs.WORKER, request_id=ctx.request_id, before_save=nothing,
                     reason_code="nothing_to_review")
