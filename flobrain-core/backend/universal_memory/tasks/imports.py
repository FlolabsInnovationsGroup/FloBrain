"""``process_import_job`` (S1.3, S2.3, M3): created -> validating -> parsing -> extracting (batches) -> reconciling -> review_required.

The task carries ids only and rebuilds the caller's rights when it runs (``authz.from_job``),
and again just before any text leaves FloBrain (``authz.recheck``). Every state change goes
through ``jobs.move``. A job the owner cancelled meanwhile simply stops. Logs and events hold
ids, states and counts, never the text.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from universal_memory.adapters.base import AdapterError
from universal_memory.models import ImportJob, MemoryCategory, Sensitivity
from universal_memory.services import ai_service, authz, batches, jobs

logger = logging.getLogger(__name__)

# code -> (message for the user, may the user retry)
FAILURES = {
    "access_revoked": ("You no longer have access to this memory space.", False),
    "input_gone": ("The text is no longer stored. Please import it again.", False),
    "external_extraction_disabled": ("This space does not allow sending text to the AI service.", False),
    "private_only": ("Private-only text is never sent to the AI service.", False),
    "extraction_unavailable": ("The AI service is not available. Try again later.", True),
    "extraction_failed": ("The AI service could not read this text.", False),
    "archive_unavailable": ("Archive imports are not available yet.", False),
    "archive_unreadable": ("This archive could not be read.", False),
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


def _context(job, payload):
    try:
        ctx = authz.from_job(payload)
    except authz.AuthzError:
        return None
    return ctx if ctx.space_id == job.space_id else None


def run_import(job_id: str, payload: dict, *, one_batch: bool = False) -> bool:
    """Starts a ``created`` job, then reads its batches (S2.3). Returns True when batches remain:
    the Celery task runs one batch per call and queues the next; a direct call reads them all."""
    try:
        if not _start(job_id, payload):
            return False
        while True:
            more = run_batch(job_id, payload)
            if not more or one_batch:
                return more
    except _Stop:
        return False


def _start(job_id, payload) -> bool:
    """True when the job is (now) reading its batches."""
    job = ImportJob.objects.select_related("space").filter(id=job_id).first()
    if job is None or job.state not in (ImportJob.State.CREATED, ImportJob.State.EXTRACTING):
        return False  # running elsewhere, finished or cancelled
    if job.state == ImportJob.State.EXTRACTING:
        return True  # a run that died: go on at the checkpoint
    ctx = _context(job, payload)
    if ctx is None:
        _move(job.id, "validating", None)
        return _fail(job.id, "access_revoked", None) or False
    _move(job.id, "validating", ctx)
    if job.method == ImportJob.Method.PASTE and not job.input_text.strip():
        return _fail(job.id, "input_gone", ctx) or False
    if not job.policy_snapshot.get("allow_external_extraction", False):
        return _fail(job.id, "external_extraction_disabled", ctx) or False
    if job.space.default_sensitivity == Sensitivity.PRIVATE_ONLY:
        return _fail(job.id, "private_only", ctx) or False
    _move(job.id, "parsing", ctx)
    try:
        progress = batches.start(job, batches.source_for(job))
    except batches.SourceUnavailable:
        return _fail(job.id, "archive_unavailable", ctx) or False
    except AdapterError:
        return _fail(job.id, "archive_unreadable", ctx) or False

    def keep(job):
        job.progress = progress

    _move(job.id, "extracting", ctx, before_save=keep)
    return True


def run_batch(job_id, payload) -> bool:
    """One batch from the checkpoint. True when more remain."""
    job = ImportJob.objects.select_related("space").filter(id=job_id, state=ImportJob.State.EXTRACTING).first()
    if job is None:
        return False
    ctx = _context(job, payload)
    if ctx is None:
        return _fail(job.id, "access_revoked", None) or False
    seen = job.progress or {}
    source = batches.source_for(job)
    batch = [] if batches.done(seen) else batches.next_batch(source, seen)
    if not batch:  # every record read (or the source is shorter than counted)
        return _finish(job.id, ctx) or False
    try:
        authz.recheck(ctx)  # just before any text leaves FloBrain
    except authz.AuthzError:
        return _fail(job.id, "access_revoked", ctx) or False
    answer, retryable = None, True
    try:
        answer = ai_service.extract(
            [record for record, _ in batch],
            policy={"allow_external_extraction": True, "require_review": True,
                    "default_sensitivity": job.space.default_sensitivity},
            spaces=owner_spaces(job.space_id),
        )
    except ai_service.AIServiceError as exc:
        retryable = exc.retryable
    progress = batches.save_batch(job.id, seen, batch, answer, retryable=retryable, request_id=ctx.request_id)
    if progress is not None and batches.done(progress):
        return _finish(job.id, ctx) or False
    return True


def _finish(job_id, ctx) -> None:
    job = ImportJob.objects.get(id=job_id)
    progress = job.progress or {}
    if progress.get("failed") and not job.counts.get("candidates"):
        code = "extraction_unavailable" if progress.get("failed_retryable") else "extraction_failed"
        return _fail(job.id, code, ctx)

    def close_retry(job):
        job.progress = {name: value for name, value in (job.progress or {}).items() if name != "retry"}

    # S1.5 rule (approved 2026-12-31): what was found is always reviewed. The failures stay in
    # progress.failed, and the review ends the job as partially_completed.
    _move(job.id, "reconciling", ctx, before_save=close_retry,
          reason_code="some_parts_failed" if progress.get("failed") else None)
    _move(job.id, "review_required", ctx)


@shared_task(name="universal_memory.tasks.process_import_job", bind=True, ignore_result=True,
             acks_late=True, reject_on_worker_lost=True)
def process_import_job(self, job_id: str, payload: dict) -> None:
    """One batch per run. A worker that dies is replaced by the broker's redelivery; an error is retried
    with Celery's defaults, then the job fails as retryable, and its retry goes on at the checkpoint."""
    try:
        more = run_import(job_id, payload, one_batch=True)
    except Exception as exc:
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc) from None
        try:
            _fail(job_id, "extraction_unavailable", None)
        except _Stop:
            pass
        raise
    if more:
        process_import_job.delay(job_id, payload)


def job_payload_for(job: ImportJob) -> dict:
    """What ``dispatch`` would have queued: the creator, in the main chat, for the job's own space."""
    return {"user_id": str(job.created_by_id), "space_id": str(job.space_id), "reader": authz.MAIN_CHAT,
            "org_id": job.space.owner_team_id, "room_id": None, "buddy_id": None, "channel_id": None,
            "purpose": "", "request_id": ""}


def resume_stalled() -> int:
    """Imports that are ``created`` or ``extracting`` with no change for ``UM_IMPORT_STALL_MINUTES`` are
    queued again. Their worker died, and the broker hands a killed task out again only after its
    ``visibility_timeout`` and to a worker started after it (real worker test, 2026-12-31). The run starts at
    the checkpoint; a batch another run saves first is dropped. Returns how many were queued."""
    cutoff = timezone.now() - timedelta(minutes=settings.UM_IMPORT_STALL_MINUTES)
    stalled = ImportJob.objects.select_related("space").filter(
        state__in=(ImportJob.State.CREATED, ImportJob.State.EXTRACTING), updated_at__lt=cutoff)
    queued = 0
    for job in stalled:
        # Claim it, so that a second sweep (or a second scheduler) does not queue it too.
        if not ImportJob.objects.filter(id=job.id, state=job.state, updated_at=job.updated_at).update(
                updated_at=timezone.now()):
            continue
        process_import_job.delay(str(job.id), job_payload_for(job))
        queued += 1
        logger.info("import queued again", extra={"job_id": str(job.id), "state": job.state})
    return queued


@shared_task(name="universal_memory.tasks.resume_stalled_imports", ignore_result=True)
def resume_stalled_imports() -> None:
    resume_stalled()
