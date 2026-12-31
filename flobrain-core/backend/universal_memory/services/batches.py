"""S2.3 (M3): an import read in batches, with a checkpoint after each one (roadmap pages 22 and 23).

A batch is read from the job's source starting at the checkpoint, sent to the AI service, and its
candidates are saved together with the new checkpoint and counts, in one transaction under the job's
lock. A worker that dies loses one batch at most; the next run starts at the checkpoint, and a batch
already saved by another run is dropped. Candidates are unique per claim and job, so nothing doubles.

``progress``: ``total``, ``processed``, ``succeeded``, ``skipped``, ``failed``, ``checkpoint``
(``{last_record_id, position}``), ``failed_records`` (ids only) and, while failed records are read
again after a retry, ``retry`` (``{records, position}``).
"""
from __future__ import annotations

from collections.abc import Callable, Iterator
from itertools import islice

from django.conf import settings
from django.db import transaction

from universal_memory.adapters.base import ArchiveManifest, BaseMemoryAdapter, Checkpoint, NormalizedRecord
from universal_memory.events.emit import record_event
from universal_memory.models import ImportJob, MemoryCandidate, MemoryEvent
from universal_memory.services.candidates import persist_drafts


class SourceUnavailable(Exception):
    """The job's records cannot be read (archives: until M1's upload and M2's readers exist)."""


class PasteSource:
    """Pasted text: one record."""

    def __init__(self, job: ImportJob):
        from universal_memory.services.ingestion import normalize_paste

        self._record = normalize_paste(job)

    def enumerate(self, checkpoint: Checkpoint | None) -> Iterator[tuple[NormalizedRecord, Checkpoint]]:
        if checkpoint is None or checkpoint.position < 1:
            yield self._record, Checkpoint(self._record.record_id, 1)


class AdapterSource:
    """A provider archive, through the pinned adapter contract (04-INTERFACES.md section 6)."""

    def __init__(self, adapter: BaseMemoryAdapter, manifest: ArchiveManifest):
        self._adapter, self._manifest = adapter, manifest

    def enumerate(self, checkpoint: Checkpoint | None) -> Iterator[tuple[NormalizedRecord, Checkpoint]]:
        return self._adapter.enumerate_records(self._manifest, checkpoint)


Source = PasteSource | AdapterSource
_SOURCES: dict[str, Callable[[ImportJob], Source]] = {ImportJob.Method.PASTE: PasteSource}


def register_source(method: str, factory: Callable[[ImportJob], Source]) -> None:
    """Where S2.1 (upload, manifest) and S2.2 (adapters) plug in: ``archive_upload`` -> ``AdapterSource``."""
    _SOURCES[method] = factory


def source_for(job: ImportJob) -> Source:
    factory = _SOURCES.get(job.method)
    if factory is None:
        raise SourceUnavailable(job.method)
    return factory(job)


def _checkpoint(progress: dict) -> Checkpoint | None:
    saved = progress.get("checkpoint")
    return Checkpoint(saved.get("last_record_id"), int(saved.get("position", 0))) if saved else None


def start(job: ImportJob, source: Source) -> dict:
    """The progress to run with. A new job counts its records once; a job retried after the whole source was
    read reads its failed records again; a job stopped half way goes on at its checkpoint."""
    progress = dict(job.progress or {})
    if "total" not in progress or progress.get("checkpoint") is None and not progress.get("processed"):
        progress = {"total": sum(1 for _ in source.enumerate(None)), "processed": 0, "succeeded": 0,
                    "skipped": 0, "failed": 0, "checkpoint": None, "failed_records": []}
    elif (_checkpoint(progress) or Checkpoint(None, 0)).position >= progress["total"] and progress["failed_records"]:
        progress["retry"] = {"records": list(progress["failed_records"]), "position": 0}
    return progress


def done(progress: dict) -> bool:
    retry = progress.get("retry")
    if retry:
        return retry["position"] >= len(retry["records"])
    return (_checkpoint(progress) or Checkpoint(None, 0)).position >= progress["total"]


def next_batch(source: Source, progress: dict) -> list[tuple[NormalizedRecord, Checkpoint]]:
    size = settings.UM_IMPORT_BATCH_SIZE
    retry = progress.get("retry")
    if retry:  # the failed records, in source order
        wanted = set(retry["records"])
        matching = (item for item in source.enumerate(None) if item[0].record_id in wanted)
        return list(islice(matching, retry["position"], retry["position"] + size))
    return list(islice(source.enumerate(_checkpoint(progress)), size))


def save_batch(job_id, seen: dict, batch: list, answer: dict | None, *, retryable: bool = True,
               request_id: str = "") -> dict | None:
    """Candidates, counts and checkpoint at once. ``answer`` None: the AI call failed (``retryable`` says if
    trying again can help) and every record of the batch failed. Returns the new progress, or None when the job
    moved on or another run saved this batch first."""
    with transaction.atomic():
        job = ImportJob.objects.select_for_update().select_related("space").get(id=job_id)
        if job.state != ImportJob.State.EXTRACTING or (job.progress or {}) != seen:
            return None
        progress = {**seen, "failed_records": list(seen.get("failed_records") or [])}
        failed_ids, saved, rejected = _failed_ids(batch, answer), 0, 0
        if failed_ids:
            named = [item for item in (answer or {}).get("failed") or [] if isinstance(item, dict)]
            again = retryable if answer is None else any(item.get("retryable") is True for item in named)
            progress["failed_retryable"] = bool(seen.get("failed_retryable")) or again
        drafts = _by_record(answer)
        in_batch = {record.record_id for record, _ in batch}
        rejected = sum(len(found) for record_id, found in drafts.items() if record_id not in in_batch)
        for record, _ in batch:
            if not any(message.text.strip() for message in record.messages):
                outcome = "skipped"
            else:
                count, refused = persist_drafts(job, record, drafts.get(record.record_id, []))
                saved, rejected = saved + count, rejected + refused
                outcome = "failed" if record.record_id in failed_ids else "succeeded"
            _count(progress, record.record_id, outcome)
        if progress.get("retry"):
            progress["retry"] = {**progress["retry"], "position": progress["retry"]["position"] + len(batch)}
        else:
            last = batch[-1][1]
            progress["checkpoint"] = {"last_record_id": last.last_record_id, "position": last.position}
        job.progress = progress
        job.counts = {**(job.counts or {}), "candidates": MemoryCandidate.objects.filter(import_job=job).count()}
        job.save(update_fields=["progress", "counts", "updated_at"])
        record_event(job.space, MemoryEvent.Type.CANDIDATES_PERSISTED, import_job=job, request_id=request_id,
                     payload={"chunk_id": f"batch:{len(batch)}@{progress['processed']}", "count": saved,
                              "failed_count": len(failed_ids) + rejected})
        return progress


def _count(progress: dict, record_id: str, outcome: str) -> None:
    """A record read again after a retry moves from failed to its new outcome; others are counted once."""
    if progress.get("retry"):
        if outcome != "failed":
            progress["failed"] -= 1
            progress[outcome] += 1
            progress["failed_records"].remove(record_id)
        return
    progress["processed"] += 1
    progress[outcome] += 1
    if outcome == "failed":
        progress["failed_records"].append(record_id)


def _failed_ids(batch: list, answer: dict | None) -> set[str]:
    """M4 names each conversation it could not read. A failure it does not name, or no answer at all,
    counts for the whole batch, so that a retry reads it again rather than losing it."""
    ids = {record.record_id for record, _ in batch}
    if answer is None:
        return ids
    failed = [item for item in answer.get("failed") or [] if isinstance(item, dict)]
    named = {item.get("conversation_id") for item in failed}
    return ids if failed and not named <= ids else named & ids


def _by_record(answer: dict | None) -> dict[str, list]:
    drafts: dict[str, list] = {}
    for draft in (answer or {}).get("drafts") or []:
        evidence = draft.get("evidence") if isinstance(draft, dict) else None
        record_id = evidence[0].get("record_id") if isinstance(evidence, list) and evidence and isinstance(
            evidence[0], dict) else None
        drafts.setdefault(str(record_id), []).append(draft)
    return drafts
