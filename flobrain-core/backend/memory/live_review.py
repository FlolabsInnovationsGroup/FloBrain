"""One coalescing workflow review per source. SQL is the queue, Beat drains it."""
from datetime import timedelta
from hashlib import sha256
from uuid import uuid4

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.db.models.signals import post_save
from django.utils import timezone
from django.utils.module_loading import import_string

from .models import MemoryNode, ReviewReceipt


def register():
    post_save.connect(enqueue, sender=MemoryNode, dispatch_uid="memory.workflow.review")


def version(node):
    return sha256((str(node.owner_id) + "\0" + node.content).encode()).hexdigest()


def eligible(node):
    return (node.memory_type == "workflow" and not node.is_excluded
            and not node.superseded_by_id and node.owner_id not in ("", "system")
            and bool(node.content.strip()))


def enqueue(sender, instance, raw=False, **kwargs):
    if raw or not getattr(settings, "MEMORY_REVIEW_ENABLED", False):
        return
    if not eligible(instance):
        ReviewReceipt.objects.filter(pk=instance.pk).delete()
        return
    token = version(instance)
    row, created = ReviewReceipt.objects.get_or_create(node=instance, defaults={"version": token})
    if not created:
        ReviewReceipt.objects.filter(pk=instance.pk).exclude(version=token).update(
            version=token, state="queued", due=timezone.now(), lease=None,
            attempts=0, candidates=0, unresolved=0)


def evaluate(node):
    # Only deployment-owned code can provide trusted task identities, grants,
    # independent results and approved spans. Ignore user-editable metadata.
    path = getattr(settings, "MEMORY_REVIEW_PROVIDER", "")
    if not path:
        # Owner-local semantic triage only. Never infer canonical task IDs
        # or claim that an independent extraction pass took place.
        from .tier_2 import retrieve_memories
        hits = retrieve_memories(node.owner_id, node.content, limit=30, exclude_ids=[node.pk])
        count = MemoryNode.objects.filter(
            owner_id=node.owner_id, memory_type="workflow", is_excluded=False,
            superseded_by__isnull=True, pk__in=[key for key, _, _ in hits]
        ).exclude(pk=node.pk).count()
        return "awaiting_provider", count, 1
    provider = import_string(path)
    context = provider(node)
    if context is None:
        return "unavailable", 0, 1
    from .services import review_task_request
    result = review_task_request(owner_id=node.owner_id, query=node.content, **context)
    count = len(result["candidates"])
    gaps = len(result["unresolved"])
    if gaps or count:
        return "needs_review", count, gaps
    return "unverified", 0, 0


def run_one(pk):
    now = timezone.now()
    lease = uuid4()
    with transaction.atomic():
        row = ReviewReceipt.objects.filter(pk=pk, due__lte=now).first()
        if row is None:
            return False
        claimed = ReviewReceipt.objects.filter(pk=pk, due__lte=now, version=row.version,
                                                lease=row.lease).update(
            state="running", due=now + timedelta(minutes=10), lease=lease)
        if not claimed:
            return False
    current = ReviewReceipt.objects.filter(pk=pk, lease=lease, version=row.version)
    node = MemoryNode.objects.filter(pk=pk).first()
    if not node or not eligible(node):
        current.delete()
        return False
    if version(node) != row.version:
        enqueue(MemoryNode, node)
        return False
    try:
        state, count, gaps = evaluate(node)
        attempts = 0
        delay = 300 if state == "unavailable" else 3600
    except Exception:
        # Provider errors may contain private content. Keep only a retry count.
        attempts = min(row.attempts + 1, 10)
        state, count, gaps = "retry", 0, 1
        delay = min(60 * 2 ** attempts, 3600)
    fresh = MemoryNode.objects.filter(pk=pk).first()
    if not fresh or not eligible(fresh):
        current.delete()
        return False
    if version(fresh) != row.version:
        current.update(state="queued", lease=None, due=timezone.now(), version=version(fresh),
                       attempts=0, candidates=0, unresolved=0)
        return False
    return bool(current.update(state=state, lease=None, attempts=attempts, candidates=count,
                               unresolved=gaps, due=timezone.now() + timedelta(seconds=delay)))


@shared_task(name="flobrain.memory.review_due", ignore_result=True)
def review_due():
    if not getattr(settings, "MEMORY_REVIEW_ENABLED", False):
        return
    # Recover missed signals and bulk inserts. Only workflows are in scope.
    missing = MemoryNode.objects.filter(memory_type="workflow", is_excluded=False,
                                        superseded_by__isnull=True, review_receipt__isnull=True
                                        ).exclude(owner_id__in=["", "system"]).exclude(content="")
    for node in missing.order_by("pk")[:50]:
        enqueue(MemoryNode, node)
    due = ReviewReceipt.objects.filter(due__lte=timezone.now()).order_by("due")
    for pk in list(due.values_list("pk", flat=True)[:50]):
        run_one(pk)
