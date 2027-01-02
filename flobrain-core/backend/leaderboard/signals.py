"""Award points when a task, time entry or masterclass is finished.

Receivers swallow their own errors so a ledger problem cannot roll back the
original write (same pattern as activity.signals).
"""
import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

from masterclasses.models import MasterclassAssignment
from tasks.models import Task
from time_tracking.models import TimeEntry

from .services import award_masterclass, award_task, award_time_entry

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Task)
def award_completed_task(sender, instance, **kwargs):
    try:
        award_task(instance)
    except Exception:
        logger.exception("Could not award leaderboard points for task %s", instance.pk)


@receiver(post_save, sender=TimeEntry)
def award_completed_time_entry(sender, instance, **kwargs):
    try:
        award_time_entry(instance)
    except Exception:
        logger.exception("Could not award leaderboard points for time entry %s", instance.pk)


@receiver(post_save, sender=MasterclassAssignment)
def award_completed_masterclass(sender, instance, **kwargs):
    try:
        award_masterclass(instance)
    except Exception:
        logger.exception(
            "Could not award leaderboard points for masterclass assignment %s",
            instance.pk,
        )
