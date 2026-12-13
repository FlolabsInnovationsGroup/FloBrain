"""
Timer session rules shared by every endpoint that writes time entries.

- One active session per member (running or paused); the database
  enforces it with ``time_entry_one_running_per_user``.
- A session is made of TimeSegments; pause closes the open segment and
  resume opens a new one. ``duration`` is the sum of worked time.
- Every change is queued for Kimai with ``schedule_sync``.
"""

from __future__ import annotations

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .kimai.sync import drop_segments, schedule_delete, schedule_sync
from .models import TimeEntry, TimeSegment

MAX_ENTRY_SECONDS = 24 * 60 * 60


class TimerError(Exception):
    def __init__(self, detail, status=400):
        super().__init__(detail)
        self.detail = detail
        self.status = status


def active_entry_for_update(user):
    return (
        TimeEntry.objects.select_for_update()
        .filter(user=user, status=TimeEntry.Status.RUNNING)
        .first()
    )


def open_session(entry: TimeEntry) -> TimeEntry:
    """Create the first segment of a newly started session and queue sync."""

    TimeSegment.objects.create(entry=entry, started_at=entry.start_time)
    schedule_sync(entry.pk)
    return entry


@transaction.atomic
def pause(user) -> TimeEntry:
    entry = active_entry_for_update(user)
    if entry is None:
        raise TimerError("No running timer to pause.", status=404)
    if entry.paused_at:
        raise TimerError("The timer is already paused.", status=409)

    now = max(timezone.now(), entry.start_time)
    entry.paused_at = now
    entry.save(update_fields=["paused_at", "updated_at"])
    _close_open_segment(entry, now)
    schedule_sync(entry.pk)
    return entry


@transaction.atomic
def resume(user) -> TimeEntry:
    entry = active_entry_for_update(user)
    if entry is None:
        raise TimerError("No paused timer to resume.", status=404)
    if not entry.paused_at:
        raise TimerError("The timer is not paused.", status=409)

    now = max(timezone.now(), entry.paused_at)
    entry.paused_seconds += int((now - entry.paused_at).total_seconds())
    entry.paused_at = None
    entry.save(update_fields=["paused_seconds", "paused_at", "updated_at"])
    TimeSegment.objects.create(entry=entry, started_at=now)
    schedule_sync(entry.pk)
    return entry


def stop_locked(entry: TimeEntry) -> TimeEntry:
    """Stop an active entry that the caller already locked."""

    now = max(timezone.now(), entry.start_time)
    if entry.paused_at:
        # Time since the pause is not work.
        entry.paused_seconds += int((now - entry.paused_at).total_seconds())
        entry.paused_at = None
    else:
        _close_open_segment(entry, now)

    entry.end_time = now
    entry.duration = entry.worked_seconds(now)
    entry.status = TimeEntry.Status.COMPLETED
    entry.save(update_fields=[
        "end_time", "duration", "status", "paused_at", "paused_seconds", "updated_at",
    ])
    # Entries written before segments existed get theirs from start/end.
    if not entry.segments.exists():
        TimeSegment.objects.create(entry=entry, started_at=entry.start_time, ended_at=now)
    schedule_sync(entry.pk)
    return entry


def _close_open_segment(entry, when):
    segment = entry.segments.filter(ended_at__isnull=True).order_by("-started_at").first()
    if segment is None:
        if not entry.segments.exists():
            TimeSegment.objects.create(entry=entry, started_at=entry.start_time, ended_at=when)
        return
    segment.ended_at = max(when, segment.started_at)
    segment.save(update_fields=["ended_at"])


def entry_changed(entry: TimeEntry) -> None:
    """Call after editing an entry's links or description."""

    schedule_sync(entry.pk)


def set_completed_range(entry: TimeEntry, start, end) -> None:
    """
    Replace a completed entry's time range (manual edit).

    Pauses inside the old range no longer apply, so the entry becomes one
    segment covering [start, end].
    """

    if end <= start:
        raise TimerError({"end_time": ["End time must be after the start time."]})
    if (end - start).total_seconds() > MAX_ENTRY_SECONDS:
        raise TimerError({"end_time": ["One entry cannot be longer than 24 hours."]})
    if end > timezone.now() + timedelta(minutes=1):
        raise TimerError({"end_time": ["You cannot log time in the future."]})
    ensure_no_overlap(entry.user, start, end, exclude_id=entry.pk)

    entry.start_time = start
    entry.end_time = end
    entry.paused_seconds = 0
    entry.duration = int((end - start).total_seconds())
    reset_segments(entry)


def reset_segments(entry: TimeEntry) -> None:
    """Make a completed entry one segment covering start_time..end_time."""

    start, end = entry.start_time, entry.end_time
    segments = list(entry.segments.order_by("started_at"))
    if segments:
        first, extra = segments[0], segments[1:]
        if extra:
            drop_segments(entry, extra)
        first.started_at, first.ended_at = start, end
        first.save(update_fields=["started_at", "ended_at"])
    else:
        TimeSegment.objects.create(entry=entry, started_at=start, ended_at=end)


def register_new(entry: TimeEntry) -> None:
    """Segments + Kimai sync for an entry created outside this module."""

    if entry.status == TimeEntry.Status.RUNNING:
        open_session(entry)
        return
    TimeSegment.objects.create(entry=entry, started_at=entry.start_time, ended_at=entry.end_time)
    schedule_sync(entry.pk)


def ensure_no_overlap(user, start, end, exclude_id=None):
    """A member cannot log two pieces of work at the same time."""

    clash = TimeEntry.objects.filter(user=user, start_time__lt=end).exclude(pk=exclude_id)
    clash = clash.filter(end_time__gt=start) | clash.filter(end_time__isnull=True)
    if clash.exists():
        raise TimerError(
            {"detail": "This overlaps with time you already logged.", "code": "overlap"},
            status=409,
        )


def create_manual(user, *, start, end, **fields) -> TimeEntry:
    if end <= start:
        raise TimerError({"end_time": ["End time must be after the start time."]})
    if (end - start).total_seconds() > MAX_ENTRY_SECONDS:
        raise TimerError({"end_time": ["One entry cannot be longer than 24 hours."]})
    if end > timezone.now() + timedelta(minutes=1):
        raise TimerError({"end_time": ["You cannot log time in the future."]})
    ensure_no_overlap(user, start, end)

    entry = TimeEntry.objects.create(
        user=user,
        start_time=start,
        end_time=end,
        duration=int((end - start).total_seconds()),
        status=TimeEntry.Status.COMPLETED,
        source="manual",
        **fields,
    )
    TimeSegment.objects.create(entry=entry, started_at=start, ended_at=end)
    schedule_sync(entry.pk)
    return entry


def delete_entry(entry: TimeEntry) -> None:
    schedule_delete(entry)
    entry.delete()
