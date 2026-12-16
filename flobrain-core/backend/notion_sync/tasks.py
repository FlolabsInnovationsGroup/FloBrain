import logging

from celery import shared_task

from .client import NotionError, is_configured
from .sync import SyncAlreadyRunning, run_sync

logger = logging.getLogger(__name__)


@shared_task(name="notion_sync.tasks.sync_notion", ignore_result=True)
def sync_notion(full=False):
    if not is_configured():
        logger.info("Notion sync skipped: NOTION_API_TOKEN is not set.")
        return None
    try:
        return run_sync(full=bool(full))
    except SyncAlreadyRunning:
        logger.info("Notion sync skipped: another sync is running.")
    except NotionError as exc:
        logger.warning("Notion sync failed: %s", exc)
    return None
