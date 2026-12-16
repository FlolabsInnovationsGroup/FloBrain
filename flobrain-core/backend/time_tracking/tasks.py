"""Celery tasks that mirror FloBrain time entries to Kimai."""

import logging

from celery import shared_task

from .kimai import sync

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=5, ignore_result=True)
def sync_time_entry(self, entry_id):
    result = sync.sync_entry(int(entry_id))
    if result == "locked":
        # Another worker is syncing this entry; run again once it is done.
        raise self.retry(countdown=15)
    return result


@shared_task(ignore_result=True)
def sync_pending_time_entries():
    """Periodic sweep: retries due entries and pending Kimai deletions."""

    for entry_id in sync.due_entry_ids():
        sync.sync_entry(entry_id)
    sync.process_tombstones()


@shared_task(ignore_result=True)
def process_kimai_tombstones():
    sync.process_tombstones()
