"""``process_import_job`` (S1.3, M3): created -> validating -> parsing -> extracting -> reconciling -> review_required.

The task carries ids only and rebuilds the caller's rights when it runs (``authz.from_job``),
and again just before any text leaves FloBrain (``authz.recheck``). Every state change goes
through ``jobs.move``. A job the owner cancelled meanwhile simply stops. Logs and events hold
ids, states and counts, never the text.
"""
from __future__ import annotations

from celery import shared_task

from universal_memory.events.emit import record_event
from universal_memory.models import ImportJob, MemoryCategory, MemoryEvent, Sensitivity
from universal_memory.services import ai_service, authz, jobs
from universal_memory.services.candidates import persist_drafts
from universal_memory.services.ingestion import normalize_paste

# code -> (message for the user, may the user retry)
FAILURES = {
    "access_revoked": ("You no longer have access to this memory space.", False),
    "input_gone": ("The text is no longer stored. Please import it again.", False),
    "external_extraction_disabled": ("This space does not allow sending text to the AI service.", False),
    "private_only": ("Private-only text is never sent to the AI service.", False),
    "extraction_unavailable": ("The AI service is not available. Try again later.", True),
    "extraction_failed": ("The AI service could not read this text.", False),
}


MAX_SPACES = 100  # M4's limit per request (docs/memory/README.md)


def owner_spaces(space_id) -> list[dict]:
    """The owner's areas of life, as M4 expects them. An empty list means only "other"."""
    rows = MemoryCategory.objects.filter(space_id=space_id).order_by("created_at", "name")[:MAX_SPACES]
    return [{"key": row.name, "description": row.description} for row in rows]


class _Stop(Exception):
    """The job was cancelled or moved by someone else: nothing more to do."""


def _move(job_id, to, ctx, **options) -> ImportJob:
    try:
        return jobs.move(job_id, to, actor=jobs.WORKER, request_id=ctx.request_id if ctx else "", **options)
    except jobs.InvalidTransition:
        raise _Stop() from None


def _fail(job_id, code: str, ctx) -> None:
    message, retryable = FAILURES[code]

    def store(job):
        job.error = {"code": code, "message": message, "retryable": retryable}

    _move(job_id, "failed", ctx, reason_code=code, before_save=store)


def run_import(job_id: str, payload: dict) -> None:
    job = ImportJob.objects.select_related("space").filter(id=job_id, state=ImportJob.State.CREATED).first()
    if job is None:
        return  # already running, finished or cancelled
    try:
        try:
            ctx = authz.from_job(payload)
        except authz.AuthzError:
            ctx = None
        if ctx is None or ctx.space_id != job.space_id:
            _move(job.id, "validating", None)
            return _fail(job.id, "access_revoked", None)
        _move(job.id, "validating", ctx)
        if not job.input_text.strip():
            return _fail(job.id, "input_gone", ctx)
        if not job.policy_snapshot.get("allow_external_extraction", False):
            return _fail(job.id, "external_extraction_disabled", ctx)
        if job.space.default_sensitivity == Sensitivity.PRIVATE_ONLY:
            return _fail(job.id, "private_only", ctx)
        _move(job.id, "parsing", ctx)
        record = normalize_paste(job)
        _move(job.id, "extracting", ctx)
        try:
            authz.recheck(ctx)
        except authz.AuthzError:
            return _fail(job.id, "access_revoked", ctx)
        try:
            answer = ai_service.extract(
                [record],
                policy={"allow_external_extraction": True, "require_review": True,
                        "default_sensitivity": job.space.default_sensitivity},
                spaces=owner_spaces(job.space_id),
            )
        except ai_service.AIServiceError as exc:
            return _fail(job.id, "extraction_unavailable" if exc.retryable else "extraction_failed", ctx)
        _finish(job, record, answer, ctx)
    except _Stop:
        return


def _finish(job, record, answer, ctx) -> None:
    saved, rejected = persist_drafts(job, record, answer.get("drafts") or [])
    failed = [item for item in answer.get("failed") or [] if isinstance(item, dict)]
    failed_parts = len(failed)
    record_event(
        job.space, MemoryEvent.Type.CANDIDATES_PERSISTED, import_job=job, request_id=ctx.request_id,
        payload={"chunk_id": record.record_id, "count": saved, "failed_count": failed_parts + rejected},
    )

    def count(job):
        job.progress = {"total": 1, "processed": 1, "succeeded": int(not failed_parts), "skipped": 0,
                        "failed": int(bool(failed_parts)), "checkpoint": None}
        job.counts = {**(job.counts or {}), "candidates": saved}

    if failed_parts and not saved:
        retryable = any(item.get("retryable") is True for item in failed)
        return _fail(job.id, "extraction_unavailable" if retryable else "extraction_failed", ctx)
    # S1.5 rule (approved 2026-12-31): what was found is always reviewed. The failures stay in
    # progress.failed, and the review ends the job as partially_completed.
    _move(job.id, "reconciling", ctx, before_save=count,
          reason_code="some_parts_failed" if failed_parts else None)
    _move(job.id, "review_required", ctx)


@shared_task(name="universal_memory.tasks.process_import_job", bind=True, ignore_result=True)
def process_import_job(self, job_id: str, payload: dict) -> None:
    run_import(job_id, payload)
