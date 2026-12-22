"""Reads and imports for the memory gateway. Every function takes the owner; none trusts a client id."""
import logging
import uuid
from typing import Any, Dict, Iterable, List, Optional, Tuple

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from memory.models import MemoryNode
from memory.services import save_memory
from memory.sorter import content_hash_for
from memory.tier_2 import _eligible_rows, retrieve_memories
from memory.tier_3 import retrieve_from_cold_storage

from .importers import ParsedItem
from .models import MemoryImportLock
from .serializers import ImportItemSerializer, is_source

logger = logging.getLogger(__name__)

LIST_FIELDS = ("id", "name", "memory_type", "relevance", "metadata", "created_at")


class ArchiveUnavailable(Exception):
    """The memory's text is only in the cold archive, which can't be read now."""


class OwnerGone(Exception):
    """The account was deleted while its import was running."""


# --- Reads ------------------------------------------------------------------


def _unit(value: float) -> float:
    # Relevance grows past 1 each time chat saves the same text again.
    return min(1.0, max(0.0, float(value)))


def _metadata(node: MemoryNode) -> dict:
    return node.metadata if isinstance(node.metadata, dict) else {}


def serialize_memory(node: MemoryNode) -> Dict[str, Any]:
    source = _metadata(node).get("source")
    return {
        "id": node.id,
        "title": node.name,
        "type": node.memory_type,
        "importance": _unit(node.relevance),
        "source": source if is_source(source) else None,
        "created_at": node.created_at.isoformat(),
    }


def search_memories(owner_id: str, query: str, limit: int) -> List[Dict[str, Any]]:
    """Hybrid recall first, then memories that contain the whole query."""
    try:
        recalled = retrieve_memories(owner_id, query, limit=limit)
    except Exception as error:
        logger.warning("Hybrid recall failed (%s); using text match only", type(error).__name__)
        recalled = []

    # Re-read through the eligibility filter: an index hit alone is never enough.
    scores = {node_id: _unit(score) for node_id, _content, score in recalled}
    rows = {
        node.id: node
        for node in _eligible_rows(owner_id).filter(id__in=list(scores)).only(*LIST_FIELDS)
    }
    results = [
        {**serialize_memory(rows[node_id]), "score": score}
        for node_id, score in scores.items()
        if node_id in rows
    ][:limit]

    if len(results) < limit:
        # Recall drops anything below MEMORY_MIN_RELEVANCE, so scoring text matches
        # at that floor keeps the list ordered best first.
        floor = _unit(settings.MEMORY_MIN_RELEVANCE)
        matches = (
            _eligible_rows(owner_id, exclude_ids=list(rows))
            .filter(Q(name__icontains=query) | Q(content__icontains=query))
            .order_by("-created_at", "-id")
            .only(*LIST_FIELDS)
        )
        results += [
            {**serialize_memory(node), "score": floor} for node in matches[:limit - len(results)]
        ]
    return results


def list_memories(
    owner_id: str, limit: int, offset: int, source: Optional[str] = None
) -> Dict[str, Any]:
    rows = _eligible_rows(owner_id)
    if source:
        rows = rows.filter(metadata__source=source)
    total = rows.count()
    page = rows.order_by("-created_at", "-id").only(*LIST_FIELDS)[offset:offset + limit]
    end = offset + limit
    return {
        "results": [serialize_memory(node) for node in page],
        "total": total,
        "next_offset": end if end < total else None,
    }


def fetch_memory(owner_id: str, memory_id: str) -> Optional[Dict[str, Any]]:
    """The memory with its full text, or None. Raises ArchiveUnavailable."""
    if "\x00" in memory_id:  # PostgreSQL refuses NUL in a parameter
        return None
    node = _eligible_rows(owner_id).filter(id=memory_id).first()
    if node is None:
        return None
    content = node.content
    vault_uri = _metadata(node).get("vault_uri")
    if not content and vault_uri:
        restored = retrieve_from_cold_storage(vault_uri)
        content = (restored.get("metadata") or {}).get("raw_text", "")
        if not content:
            raise ArchiveUnavailable
    return {
        **serialize_memory(node),
        "content": content,
        "updated_at": node.updated_at.isoformat(),
    }


# --- Import -----------------------------------------------------------------


def validate_item(raw: Any) -> Tuple[Optional[Dict[str, Any]], str]:
    """Return (item, "") or (None, reason). The reason never repeats the item's text."""
    if not isinstance(raw, dict):
        return None, "Must be an object with a content field."
    # Assistants often send null for "not given".
    serializer = ImportItemSerializer(data={k: v for k, v in raw.items() if v is not None})
    if serializer.is_valid():
        return dict(serializer.validated_data), ""
    field, messages = next(iter(serializer.errors.items()))
    return None, f"{field}: {messages[0]}"


def preview_items(parsed: Iterable[ParsedItem]) -> Dict[str, Any]:
    """What an import would save, without saving. ``rejected`` counts over everything parsed."""
    items, rejected = [], []
    for index, entry in enumerate(parsed):
        item, reason = validate_item(entry.data)
        if item is None:
            rejected.append({"index": index, "reason": reason})
        else:
            items.append({"title": None, **item})
    return {"items": items, "count": len(items), "rejected": rejected}


def _live_hashes(owner_id: str, hashes: Iterable[str]) -> set:
    """Which hashes the owner already has in a memory that is not superseded."""
    return set(
        MemoryNode.objects.filter(
            owner_id=owner_id, content_hash__in=list(hashes), superseded_by__isnull=True
        ).values_list("content_hash", flat=True)
    )


def _save_if_new(owner_id: str, content_hash: str, data: Dict[str, Any]) -> bool:
    """Save unless the text is already there. True if a memory was created.

    save_memory raises the relevance of a duplicate, so the check comes first, under a
    per-user lock that makes check and save one step for concurrent imports. The lock is
    held for one item at a time. If the commit fails after indexing, the leftover vector
    can't be recalled (no row) and memory reconciliation removes it.
    """
    with transaction.atomic():
        locked = MemoryImportLock.objects.filter(user_id=owner_id).update(touched_at=timezone.now())
        if not locked:
            raise OwnerGone
        if _live_hashes(owner_id, [content_hash]):
            return False
        return not save_memory(owner_id, data).deduplicated


def import_items(owner_id: str, source: str, via: str, parsed: List[ParsedItem]) -> Dict[str, Any]:
    """Save the valid, new items and report on all of them. Existing memories never change."""
    batch_id = str(uuid.uuid4())
    imported_at = timezone.now().isoformat()
    created = duplicates = 0
    rejected = []

    valid = []
    for index, entry in enumerate(parsed):
        item, reason = validate_item(entry.data)
        if item is None:
            rejected.append({"index": index, "reason": reason})
        else:
            valid.append((index, item, entry.section, content_hash_for(item["content"])))

    seen = _live_hashes(owner_id, {content_hash for *_rest, content_hash in valid})
    if valid:
        MemoryImportLock.objects.get_or_create(user_id=owner_id)

    for index, item, section, content_hash in valid:
        if content_hash in seen:
            duplicates += 1
            continue
        metadata = {
            "source": source,
            "imported_via": via,
            "import_batch": batch_id,
            "imported_at": imported_at,
        }
        if section:
            metadata["section"] = section
        data = {
            "content": item["content"],
            "name": item.get("title", ""),
            "memory_type": item["type"],
            "importance": item["importance"],
            "metadata": metadata,
        }
        try:
            is_new = _save_if_new(owner_id, content_hash, data)
        except OwnerGone:
            raise
        except Exception as error:
            # The type only: a database error can quote the memory's text.
            logger.error("Import %s: item %d not saved (%s)", batch_id, index, type(error).__name__)
            rejected.append({"index": index, "reason": "Could not be saved. Please try again."})
            continue
        seen.add(content_hash)
        created += is_new
        duplicates += not is_new

    rejected.sort(key=lambda entry: entry["index"])
    logger.info(
        "Import %s for user %s: received=%d created=%d duplicates=%d rejected=%d",
        batch_id, owner_id, len(parsed), created, duplicates, len(rejected),
    )
    return {
        "batch_id": batch_id,
        "received": len(parsed),
        "created": created,
        "duplicates": duplicates,
        "rejected": rejected,
    }
