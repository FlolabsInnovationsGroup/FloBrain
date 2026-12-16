"""
FloBrain -> Kimai synchronisation.

Design (from the Kimai architecture recommendation in Notion):
FloBrain UI -> FloBrain backend -> this adapter -> Kimai API -> Kimai.

- FloBrain is the source of truth. A failing Kimai never blocks or loses
  a timer action: the entry is flagged ``kimai_pending`` and a Celery
  task retries with exponential back-off.
- Sync is *state based*, not event replay. Each run compares a FloBrain
  entry with Kimai and fixes the difference, so running it twice is
  harmless (idempotent).
- Every TimeSegment (one uninterrupted stretch of work) is one Kimai
  timesheet. Pauses are the gaps between segments, so Kimai's totals
  match FloBrain's without a native Kimai pause feature.
- A crash after Kimai created a timesheet but before FloBrain stored its
  id would create a duplicate on retry. To avoid that, the description
  carries a reference (``[FloBrain #<segment id>]``) and the adapter
  looks for it before creating anything.
"""

from __future__ import annotations

import logging
import secrets
from datetime import timedelta

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone

from ..models import KimaiLink, KimaiTombstone, TimeEntry, TimeSegment
from .client import KimaiClient, KimaiError, KimaiNotFound, kimai_enabled, to_kimai_datetime

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 8
LOCK_SECONDS = 120
GLOBAL_KEY = "flobrain"


# ----------------------------------------------------------------------
# Scheduling (called by the timer code inside its transaction)
# ----------------------------------------------------------------------

def schedule_sync(entry_id: int) -> None:
    """Flag an entry for Kimai and queue a sync once the transaction commits."""

    if not kimai_enabled():
        return
    TimeEntry.objects.filter(pk=entry_id).update(
        kimai_pending=True,
        kimai_attempts=0,
        kimai_error="",
        kimai_next_attempt_at=None,
    )
    TimeSegment.objects.filter(entry_id=entry_id).update(kimai_dirty=True, revision=F("revision") + 1)
    transaction.on_commit(lambda: _enqueue_entry(entry_id))


def schedule_delete(entry: TimeEntry) -> None:
    """Remember the entry's Kimai timesheets before the entry is deleted."""

    if not kimai_enabled():
        return
    ids = [kid for kid in entry.segments.exclude(kimai_id=None).values_list("kimai_id", flat=True)]
    if not ids:
        return
    KimaiTombstone.objects.bulk_create(
        [KimaiTombstone(kimai_id=kid) for kid in ids],
        ignore_conflicts=True,
    )
    transaction.on_commit(_enqueue_tombstones)


def drop_segments(entry: TimeEntry, segments) -> None:
    """Delete segments (and later their Kimai timesheets)."""

    segments = list(segments)
    if kimai_enabled():
        KimaiTombstone.objects.bulk_create(
            [KimaiTombstone(kimai_id=s.kimai_id) for s in segments if s.kimai_id],
            ignore_conflicts=True,
        )
        transaction.on_commit(_enqueue_tombstones)
    TimeSegment.objects.filter(pk__in=[s.pk for s in segments]).delete()


def _enqueue_entry(entry_id):
    from ..tasks import sync_time_entry

    try:
        sync_time_entry.delay(entry_id)
    except Exception:  # broker down: the periodic sweep picks it up.
        logger.warning("Could not queue Kimai sync for entry %s", entry_id, exc_info=True)


def _enqueue_tombstones():
    from ..tasks import process_kimai_tombstones

    try:
        process_kimai_tombstones.delay()
    except Exception:
        logger.warning("Could not queue Kimai tombstone cleanup", exc_info=True)


# ----------------------------------------------------------------------
# Mapping FloBrain records to Kimai records
# ----------------------------------------------------------------------

def _locked(key):
    """Small cross-process lock so two workers don't create the same record."""

    lock_key = f"kimai-lock:{key}"
    if not cache.add(lock_key, "1", LOCK_SECONDS):
        raise KimaiError(f"{key} is being synced by another worker.")
    return lock_key


def _link(kind, local_id, create):
    """Return the Kimai id for (kind, local_id), creating it once if needed."""

    local_id = str(local_id)
    existing = KimaiLink.objects.filter(kind=kind, local_id=local_id).values_list("kimai_id", flat=True).first()
    if existing:
        return existing

    lock_key = _locked(f"{kind}:{local_id}")
    try:
        existing = KimaiLink.objects.filter(kind=kind, local_id=local_id).values_list("kimai_id", flat=True).first()
        if existing:
            return existing
        kimai_id = int(create()["id"])
        try:
            KimaiLink.objects.create(kind=kind, local_id=local_id, kimai_id=kimai_id)
        except IntegrityError:
            return KimaiLink.objects.get(kind=kind, local_id=local_id).kimai_id
        return kimai_id
    finally:
        cache.delete(lock_key)


def kimai_user_id(client: KimaiClient, user) -> int:
    def create():
        username = f"flobrain_{user.id.hex[:20]}"
        found = client.find_user(username)
        if found:
            return found
        return client.create_user(
            username=username,
            email=user.email,
            alias=(user.username or user.email.split("@")[0])[:60],
            # Members never log into Kimai; FloBrain acts for them with the
            # service token. The random password is never stored.
            password=secrets.token_urlsafe(32),
        )

    return _link(KimaiLink.KIND_USER, user.id, create)


def _customer_id(client, team):
    if team is None:
        return _link(KimaiLink.KIND_CUSTOMER, GLOBAL_KEY, lambda: client.create_customer("FloBrain"))
    return _link(KimaiLink.KIND_CUSTOMER, team.id, lambda: client.create_customer(team.name))


def _entry_team(entry):
    if entry.project_id and entry.project.team_id:
        return entry.project.team
    if entry.task_id and entry.task.board.team_id:
        return entry.task.board.team
    return None


def kimai_project_id(client: KimaiClient, entry: TimeEntry) -> int:
    if entry.project_id:
        project = entry.project
        customer = _customer_id(client, project.team)
        return _link(KimaiLink.KIND_PROJECT, project.id, lambda: client.create_project(project.name, customer))

    team = _entry_team(entry)
    customer = _customer_id(client, team)
    if team is None:
        return _link(KimaiLink.KIND_PROJECT, f"general:{GLOBAL_KEY}", lambda: client.create_project("General", customer))
    return _link(
        KimaiLink.KIND_PROJECT,
        f"general:team:{team.id}",
        lambda: client.create_project(f"{team.name} - General", customer),
    )


def kimai_activity_id(client: KimaiClient) -> int:
    from django.conf import settings

    configured = getattr(settings, "KIMAI_ACTIVITY_ID", None)
    if configured:
        return int(configured)
    return _link(KimaiLink.KIND_ACTIVITY, GLOBAL_KEY, lambda: client.create_activity("FloBrain work"))


def segment_marker(segment: TimeSegment) -> str:
    return f"[FloBrain #{segment.id}]"


def _description(entry: TimeEntry, segment: TimeSegment) -> str:
    parts = []
    title = entry.task.title if entry.task_id else entry.task_label
    if title:
        parts.append(title)
    if entry.description and entry.description != title:
        parts.append(entry.description)
    if entry.room_id:
        parts.append(f"Room: {entry.room.title}")
    text = " - ".join(parts)[:900]
    return f"{text} {segment_marker(segment)}".strip()


def _tags(entry: TimeEntry) -> str:
    tags = ["flobrain"]
    if entry.task_id:
        tags.append(f"task-{entry.task_id}")
    if entry.room_id:
        tags.append(f"room-{entry.room_id}")
    if entry.source == "manual":
        tags.append("manual")
    return ",".join(tags)


# ----------------------------------------------------------------------
# Sync
# ----------------------------------------------------------------------

def _ensure_segments(entry: TimeEntry):
    """Entries written by older code paths may have no segment yet."""

    segments = list(entry.segments.all())
    if segments:
        return segments
    if entry.status == TimeEntry.Status.RUNNING and entry.paused_at:
        end = entry.paused_at
    else:
        end = entry.end_time
    return [TimeSegment.objects.create(entry=entry, started_at=entry.start_time, ended_at=end)]


def sync_entry(entry_id: int, client: KimaiClient | None = None) -> str:
    """Bring Kimai in line with one FloBrain entry. Returns a status word."""

    if not kimai_enabled():
        return "disabled"

    try:
        lock_key = _locked(f"entry:{entry_id}")
    except KimaiError:
        return "locked"  # the Celery task retries shortly.

    try:
        entry = (
            TimeEntry.objects.select_related("user", "task__board__team", "project__team", "room")
            .filter(pk=entry_id)
            .first()
        )
        if entry is None:
            return "gone"

        client = client or KimaiClient()
        try:
            user_id = kimai_user_id(client, entry.user)
            project_id = kimai_project_id(client, entry)
            activity_id = kimai_activity_id(client)

            for segment in _ensure_segments(entry):
                if segment.kimai_id and not segment.kimai_dirty:
                    continue
                payload = {
                    "begin": to_kimai_datetime(segment.started_at),
                    "project": project_id,
                    "activity": activity_id,
                    "description": _description(entry, segment),
                    "tags": _tags(entry),
                    "user": user_id,
                }
                if segment.ended_at:
                    payload["end"] = to_kimai_datetime(segment.ended_at)

                if not segment.kimai_id:
                    found = client.find_timesheet_by_marker(
                        user_id, segment_marker(segment), segment.started_at - timedelta(days=1)
                    )
                    if found:
                        segment.kimai_id = int(found["id"])
                if segment.kimai_id:
                    try:
                        client.update_timesheet(segment.kimai_id, payload)
                    except KimaiNotFound:
                        # Deleted in Kimai by someone: recreate it.
                        segment.kimai_id = int(client.create_timesheet(payload)["id"])
                else:
                    segment.kimai_id = int(client.create_timesheet(payload)["id"])

                TimeSegment.objects.filter(pk=segment.pk).update(kimai_id=segment.kimai_id)
                # Only clear the flag if nothing changed the segment meanwhile.
                TimeSegment.objects.filter(pk=segment.pk, revision=segment.revision).update(kimai_dirty=False)
        except KimaiError as exc:
            _record_failure(entry, exc)
            return "failed"

        still_dirty = TimeSegment.objects.filter(entry_id=entry.pk, kimai_dirty=True).exists()
        TimeEntry.objects.filter(pk=entry.pk).update(
            kimai_pending=still_dirty,
            kimai_attempts=0,
            kimai_error="",
            kimai_next_attempt_at=None,
            kimai_synced_at=timezone.now(),
        )
        return "pending" if still_dirty else "synced"
    finally:
        cache.delete(lock_key)


def _record_failure(entry, exc: KimaiError):
    attempts = entry.kimai_attempts + 1
    # 1, 2, 4 ... 128 minutes; client errors (4xx) are not retried
    # automatically because the same request would fail again.
    give_up = attempts >= MAX_ATTEMPTS or not exc.retryable
    next_attempt = None if give_up else timezone.now() + timedelta(minutes=2 ** (attempts - 1))
    TimeEntry.objects.filter(pk=entry.pk).update(
        kimai_attempts=attempts,
        kimai_error=str(exc)[:500],
        kimai_next_attempt_at=next_attempt,
    )
    logger.warning("Kimai sync failed for entry %s (attempt %s): %s", entry.pk, attempts, exc)


def process_tombstones(client: KimaiClient | None = None, limit: int = 200) -> int:
    if not kimai_enabled():
        return 0
    client = client or KimaiClient()
    done = 0
    for tomb in KimaiTombstone.objects.order_by("created_at")[:limit]:
        try:
            client.delete_timesheet(tomb.kimai_id)
        except KimaiNotFound:
            pass
        except KimaiError as exc:
            KimaiTombstone.objects.filter(pk=tomb.pk).update(attempts=tomb.attempts + 1)
            if not exc.retryable or tomb.attempts + 1 >= MAX_ATTEMPTS:
                logger.error("Giving up deleting Kimai timesheet %s: %s", tomb.kimai_id, exc)
                tomb.delete()
            continue
        tomb.delete()
        done += 1
    return done


def _failed_q():
    return Q(kimai_pending=True, kimai_attempts__gt=0, kimai_next_attempt_at=None)


def due_entry_ids(limit: int = 200):
    """Pending entries whose next attempt is due (never the given-up ones)."""

    now = timezone.now()
    return list(
        TimeEntry.objects.filter(kimai_pending=True)
        .filter(Q(kimai_attempts=0) | Q(kimai_next_attempt_at__lte=now))
        .order_by("updated_at")
        .values_list("pk", flat=True)[:limit]
    )


def sync_status() -> dict:
    return {
        "enabled": kimai_enabled(),
        "pending": TimeEntry.objects.filter(kimai_pending=True, kimai_attempts=0).count(),
        "retrying": TimeEntry.objects.filter(kimai_pending=True, kimai_next_attempt_at__isnull=False).count(),
        "failed": TimeEntry.objects.filter(_failed_q()).count(),
        "deletions_pending": KimaiTombstone.objects.count(),
    }
