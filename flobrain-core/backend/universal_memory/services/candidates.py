"""Drafts from the AI service become ``MemoryCandidate`` rows (``03-CONTRACTS.md`` section 5).

Model output is data: each draft is checked field by field and every evidence quote
must be exactly the source text at its span, or the draft is dropped. Nothing in a
draft can set the space, job, status or sensitivity. Saving twice is harmless: one
row per ``(import_job, dedup_key)``.

M4's suggested area of life (``space``) is kept as ``category`` with ``space_is_new``
(M1's columns). It becomes a ``MemoryCategory`` only when the user approves (M1's domain service).
"""
from __future__ import annotations

from universal_memory.models import MemoryCandidate
from universal_memory.models.choices import MemoryKind
from universal_memory.models.memories import claim_hash
from universal_memory.services.domain import MAX_CATEGORY_CHARS, MAX_VALUE_CHARS

_TEXT_LIMITS = (("subject", 255), ("predicate", 255), ("value", MAX_VALUE_CHARS))
_ACTIONS = {MemoryCandidate.Action.ADD, MemoryCandidate.Action.REVIEW}
MAX_TAGS, MAX_TAG_CHARS = 20, 64  # PROPOSED, the same caps as manual claims


def _space(draft) -> tuple[str, bool]:
    """A bad or missing name becomes "" (M1's domain service then uses "Other")."""
    name = _text(draft.get("space"), MAX_CATEGORY_CHARS)
    name = " ".join(name.split()) if name else ""
    return name, bool(name) and draft.get("space_is_new") is True


def _tags(value) -> list[str]:
    if not isinstance(value, list):
        return []
    tags = [tag.strip() for tag in value if isinstance(tag, str) and tag.strip() and len(tag) <= MAX_TAG_CHARS]
    return list(dict.fromkeys(tags))[:MAX_TAGS]


def _text(value, limit: int) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() and len(value) <= limit else None


def _evidence(items, record, texts: dict[str, str]) -> list[dict] | None:
    if not isinstance(items, list) or not items:
        return None
    checked = []
    for item in items:
        if not isinstance(item, dict) or item.get("record_id") != record.record_id:
            return None
        start, end, text = item.get("span_start"), item.get("span_end"), texts.get(item.get("message_id"))
        if text is None or type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text):
            return None
        if text[start:end] != item.get("quote"):
            return None
        checked.append({
            "record_id": record.record_id, "message_id": item["message_id"], "conversation_id": record.record_id,
            "provider": record.provider, "span_start": start, "span_end": end, "quote": item["quote"],
        })
    return checked


def _claim(draft, record, texts) -> dict | None:
    if not isinstance(draft, dict):
        return None
    fields = {name: _text(draft.get(name), limit) for name, limit in _TEXT_LIMITS}
    confidence = draft.get("confidence")
    evidence = _evidence(draft.get("evidence"), record, texts)
    if (
        None in fields.values() or evidence is None
        or draft.get("kind") not in MemoryKind.values
        or draft.get("claim_type") not in MemoryCandidate.ClaimType.values
        or type(confidence) not in (int, float) or not 0 <= confidence <= 1
    ):
        return None
    language = draft.get("language")
    action = draft.get("recommended_action")
    category, space_is_new = _space(draft)
    return {
        "category": category, "space_is_new": space_is_new, "tags": _tags(draft.get("tags")),
        **fields, "kind": draft["kind"], "claim_type": draft["claim_type"], "confidence": float(confidence),
        "language": language if isinstance(language, str) and 0 < len(language) <= 8 else "en",
        "recommended_action": action if action in _ACTIONS else MemoryCandidate.Action.REVIEW,
        "evidence": evidence,
    }


def persist_drafts(job, record, drafts: list) -> tuple[int, int]:
    """Returns ``(saved, rejected)``. Drafts with the same claim are joined, evidence and all."""
    texts = {message.message_id: message.text for message in record.messages}
    joined: dict[str, dict] = {}
    rejected = 0
    for draft in drafts:
        claim = _claim(draft, record, texts)
        if claim is None:
            rejected += 1
            continue
        key = claim_hash(claim["kind"], claim["subject"], claim["predicate"], claim["value"])
        if key in joined:
            seen = joined[key]["evidence"]
            seen.extend(item for item in claim["evidence"] if item not in seen)
        else:
            joined[key] = claim
    sensitivity = job.space.default_sensitivity
    for key, claim in joined.items():
        MemoryCandidate.objects.get_or_create(
            import_job=job, dedup_key=key,
            defaults={**claim, "space_id": job.space_id, "sensitivity": sensitivity, "requires_review": True},
        )
    return len(joined), rejected
