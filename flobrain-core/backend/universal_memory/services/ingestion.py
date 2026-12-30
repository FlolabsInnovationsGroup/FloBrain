"""Import intake (S1.3, M3): create, retry and cancel jobs; the request fingerprint.

The backend sets owner, space, ``created_by`` and the policy copy; the caller's
``AuthContext`` decides them, never the body. State changes go through
``jobs.move``. ``dispatch`` starts ``process_import_job`` once the save commits.
"""
from __future__ import annotations

import hashlib
import json
from uuid import UUID

from django.db import IntegrityError, transaction

from universal_memory.adapters.base import NormalizedMessage, NormalizedRecord
from universal_memory.events.emit import record_event
from universal_memory.models import ImportJob, MemoryCandidate, MemoryEvent, ProcessingPolicy
from universal_memory.policies.defaults import policy_snapshot
from universal_memory.services import authz, jobs
from universal_memory.services.domain import CandidateClaim, MemoryDomainService
from users.models import User


class IdempotencyConflict(Exception):
    """The key was used before with another body or space. Maps to 409."""

    code = "idempotency_conflict"


def fingerprint(body: dict) -> str:
    """SHA-256 hex of the validated request body, used with ``Idempotency-Key`` (ADR-006).

    Hash the serializer's ``validated_data``, not the raw bytes, so key order and
    JSON whitespace do not turn an identical replay into a 409.
    """
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def dispatch(job_id: UUID, ctx) -> None:
    """Queue ``process_import_job``. The task gets ids only and rebuilds the rights itself."""
    from universal_memory.tasks.imports import process_import_job

    process_import_job.delay(str(job_id), authz.job_payload(ctx))


def normalize_paste(job: ImportJob) -> NormalizedRecord:
    """Pasted or typed text as one record with one user message."""
    message = NormalizedMessage("1", "user", job.input_text, None, None, {})
    return NormalizedRecord(f"paste:{job.id}", job.source_provider, "", None, None, (message,), "", ())


def _policy(ctx, requested: dict) -> dict:
    """The space's policy, made stricter by the request, never looser.

    VERIFY: which ``ProcessingPolicy`` row applies to a space is not written down;
    the oldest row of the space is used, else the defaults.
    """
    policy = ProcessingPolicy.objects.filter(space_id=ctx.space_id).order_by("created_at").first()
    snapshot = policy_snapshot(policy)
    if requested.get("allow_external_extraction") is False:
        snapshot["allow_external_extraction"] = False
    if requested.get("require_review") is True:
        snapshot["require_review"] = True
    return snapshot


def _replay(key: str, user_id: UUID, print_: str):
    existing = ImportJob.objects.filter(created_by_id=user_id, idempotency_key=key).first()
    if existing is None:
        return None
    if existing.request_fingerprint != print_:
        raise IdempotencyConflict()
    return existing


def _manual(ctx, data: dict) -> ImportJob:
    claim = dict(data["claim"])
    tags = claim.pop("tags", [])
    memory_id = MemoryDomainService().create_manual(
        ctx, CandidateClaim(**claim), tags=tags, actor_id=ctx.user_id
    )
    candidate = (
        authz.candidates_qs(ctx)
        .filter(committed_memory_id=memory_id, import_job__method=ImportJob.Method.MANUAL,
                import_job__created_by_id=ctx.user_id)
        .select_related("import_job")
        .order_by("-created_at")
        .first()
    )
    return candidate.import_job


def create_import_job(ctx, data: dict, *, idempotency_key: str | None = None) -> tuple[ImportJob, bool]:
    """Returns ``(job, created)``; ``created`` is False for an identical replay of the key."""
    print_ = fingerprint({**data, "space_id": str(ctx.space_id)})
    if idempotency_key and (existing := _replay(idempotency_key, ctx.user_id, print_)):
        return existing, False
    try:
        with transaction.atomic():
            if data["method"] == ImportJob.Method.MANUAL:
                job = _manual(ctx, data)
            else:
                job = ImportJob.objects.create(
                    space_id=ctx.space_id,
                    created_by_id=ctx.user_id,
                    method=data["method"],
                    source_provider=data["source_provider"],
                    policy_snapshot=_policy(ctx, data.get("policy", {})),
                    input_text=data["content"],
                )
                record_event(
                    job.space, MemoryEvent.Type.JOB_CREATED,
                    actor=User.objects.get(pk=ctx.user_id), import_job=job, request_id=ctx.request_id,
                    payload={"method": job.method, "source_provider": job.source_provider,
                             "has_idempotency_key": bool(idempotency_key)},
                )
                transaction.on_commit(lambda: dispatch(job.id, ctx))
            job.idempotency_key = idempotency_key or None
            job.request_fingerprint = print_
            job.save(update_fields=["idempotency_key", "request_fingerprint", "updated_at"])
    except IntegrityError:
        # Two requests with the same key at once: the other one won.
        if not idempotency_key or (existing := _replay(idempotency_key, ctx.user_id, print_)) is None:
            raise
        return existing, False
    return job, True


def _owner_event(job: ImportJob, event_type: str, ctx) -> None:
    record_event(
        job.space, event_type, actor=User.objects.get(pk=ctx.user_id), import_job=job,
        payload={"attempt": job.attempt}, request_id=ctx.request_id,
    )


def get_job(ctx, job_id: UUID) -> ImportJob:
    job = authz.jobs_qs(ctx).filter(id=job_id).first()
    if job is None:
        raise authz.NotFound("Not found.")
    return job


def retry_job(ctx, job_id: UUID) -> ImportJob:
    """``failed`` (while ``attempt < max_attempts``) or ``partially_completed`` back to ``created``."""
    get_job(ctx, job_id)

    def next_attempt(job: ImportJob) -> None:
        if job.state == ImportJob.State.FAILED and job.attempt >= job.max_attempts:
            raise jobs.InvalidTransition(job.state, "created", jobs.OWNER)
        job.attempt += 1
        job.error = None
        job.finished_at = None

    with transaction.atomic():
        job = jobs.move(job_id, "created", actor=jobs.OWNER, actor_id=ctx.user_id,
                        request_id=ctx.request_id, before_save=next_attempt)
        _owner_event(job, MemoryEvent.Type.JOB_RETRIED, ctx)
        transaction.on_commit(lambda: dispatch(job.id, ctx))
    return job


def cancel_job(ctx, job_id: UUID) -> ImportJob:
    """From any state that is not final. Pending candidates of the job become ``skipped``."""
    get_job(ctx, job_id)

    def skip_pending(job: ImportJob) -> None:
        MemoryCandidate.objects.filter(
            import_job_id=job.id, space_id=job.space_id, status=MemoryCandidate.Status.PENDING
        ).update(status=MemoryCandidate.Status.SKIPPED)

    with transaction.atomic():
        job = jobs.move(job_id, "cancelled", actor=jobs.OWNER, actor_id=ctx.user_id,
                        request_id=ctx.request_id, before_save=skip_pending)
        _owner_event(job, MemoryEvent.Type.JOB_CANCELLED, ctx)
    return job
