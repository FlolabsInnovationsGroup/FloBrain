"""R9 (M3 part): the one door out of memory for every reader (10-RETRIEVAL-PLAN.md section 7).

Main chat and room bot call ``request_context`` in-process; buddies call ``POST /api/v2/memory/context/``.
Scope check, route, search (widened when needed), rank, ceiling, budget, disclosure: in that order.
Every call writes one ``memory.disclosed`` event and one log line, ids and counts only.
"""
from __future__ import annotations

import logging
import time
import uuid
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace

from django.conf import settings

from universal_memory.core.access.context import MAIN_CHAT, SEARCH, AuthContext, require_scope
from universal_memory.events.emit import record_event
from universal_memory.models import MemoryEvent, MemorySpace
from universal_memory.retrieval import budget, orchestrator, router
from universal_memory.retrieval.budget import ModelInfo
from universal_memory.services import ai_service, authz
from users.models import User

logger = logging.getLogger("universal_memory.retrieval")


class SearchUnavailable(Exception):
    """No search engine is plugged in, or it is down: never answered as "nothing found"."""

    status, code = 503, "unavailable"


@dataclass(frozen=True)
class ChatRef:
    kind: str = "brain"  # "brain" | "room"
    chat_id: int | None = None
    files: tuple = ()  # attachment ids the platform passes; never from a buddy's own request


@dataclass(frozen=True)
class ContextPackage:
    request_id: str
    items: tuple[dict, ...]
    omitted: dict = field(default_factory=lambda: {"count": 0, "reasons": {}})
    token_estimate: int = 0
    disclosure_id: str = ""


Ranker = Callable[[str, Sequence], tuple[list, str | None]]
_engine: Callable[[], orchestrator.Search] | None = None  # tests plug a stand-in in here


def use_engine(factory: Callable[[], orchestrator.Search] | None) -> None:
    global _engine
    _engine = factory


def default_engine() -> orchestrator.Search:
    """M2's hybrid search when ``RETRIEVAL_V2`` is on; else none, and the call is refused as unavailable."""
    if _engine is not None:
        return _engine()
    if not settings.RETRIEVAL_V2:
        raise SearchUnavailable("No search engine.")
    from universal_memory.retrieval.engine import HybridEngine

    return HybridEngine()


def ai_rank(question: str, items: Sequence) -> tuple[list, str | None]:
    """M4's reranker. Text that may not leave is not sent at all; it keeps its place."""
    if len(items) < 2:
        return list(items), None
    sent = [{"key": item.key, "text": item.text if item.may_leave else "", "may_leave": item.may_leave}
            for item in items[: settings.RETRIEVAL_RERANK_TOP]]
    try:
        answer = ai_service.rank(question, sent)
    except ai_service.AIServiceError as exc:
        return list(items), exc.code
    by_key = {item.key: item for item in items}
    ordered = [by_key[key] for key in dict.fromkeys(answer["keys"]) if key in by_key]
    ordered += [item for item in items if item not in ordered]
    return ordered, answer.get("fallback")


def request_context(scope: AuthContext, question: str, model: ModelInfo, chat: ChatRef | None = None,
                    ceiling_tokens: int | None = None, *, engine: orchestrator.Search | None = None,
                    planner: router.Planner | None = None, ranker: Ranker = ai_rank,
                    plan_cap: int | None = None) -> ContextPackage:
    """Raises ``AuthzError`` (``ConsentRequired`` for a buddy that is off) before anything is read."""
    started = time.monotonic()
    request_id = scope.request_id or str(uuid.uuid4())
    try:
        require_scope(scope, SEARCH)
        if scope.user_id is not None:
            scope = authz.recheck(scope)  # today's rights, never more than the caller had
            require_scope(scope, SEARCH)
    except authz.AuthzError as exc:
        _disclose(scope, request_id, [], {"refused": exc.code}, {}, started)
        raise
    plan = router.route(replace(scope, request_id=request_id), question, planner=planner)
    if chat is not None:
        plan = replace(plan, chat_id=chat.chat_id, files=tuple(chat.files))
    found = orchestrator.search(engine or default_engine(), plan, scope)
    reasons: Counter = Counter()
    items = []
    for item in found.items:  # the SQL already filtered; this is the second lock on the door
        if item.data_class > scope.ceiling:
            reasons["over_ceiling"] += 1
        elif scope.reader != MAIN_CHAT and not item.may_leave:
            reasons["private"] += 1
        else:
            items.append(item)
    fallbacks = {}
    if (time.monotonic() - started) * 1000 < settings.RETRIEVAL_TIME_BUDGET_MS:
        items, fallbacks["rerank"] = ranker(plan.queries[0], items)
    else:
        fallbacks["rerank"] = "time_budget"
    limit = budget.ceiling(model, reader=scope.reader, plan_cap=plan_cap, caller_ceiling=ceiling_tokens)
    kept, used = budget.fit([item.text for item in items], limit)
    reasons["budget"] += len(items) - len(kept)
    items = [items[number] for number in kept]
    counts = {"widened": found.widened, "plan": plan.log_fields(), "ceiling": limit}
    disclosure_id = _disclose(scope, request_id, items, counts, {**fallbacks, "plan": plan.fallback}, started)
    reasons = {name: count for name, count in reasons.items() if count}
    return ContextPackage(request_id, tuple(_shape(item) for item in items),
                          {"count": sum(reasons.values()), "reasons": reasons}, used, disclosure_id)


def _shape(item) -> dict:
    source = dict(item.source or {})
    evidence = source.pop("evidence", [])
    shown = {"file": source.get("file_path"), "heading": source.get("heading_path")}
    return {"index": item.index, "id": item.row_id, "version": source.get("version"), "text": item.text,
            "score": round(float(item.score), 4), "data_class": item.data_class,
            "evidence_refs": [str(ref.get("id")) for ref in evidence if isinstance(ref, dict)],
            "source": {name: value for name, value in shown.items() if value is not None}}


def _disclose(scope: AuthContext, request_id: str, items: Sequence, counts: dict, fallbacks: dict,
              started: float) -> str:
    """``memory.disclosed`` in the reader's space (the website has none: log only). Ids and counts."""
    disclosure_id = str(uuid.uuid4())
    payload = {"disclosure_id": disclosure_id, "reader": scope.reader, "buddy_id": scope.buddy_id,
               "room_id": scope.room_id, "purpose": scope.purpose, "item_ids": [item.key for item in items],
               "fallbacks": {name: value for name, value in fallbacks.items() if value}, **counts}
    if scope.space_id is not None:
        space = MemorySpace.objects.get(id=scope.space_id)
        actor = User.objects.filter(id=scope.user_id).first() if scope.user_id else None
        record_event(space, MemoryEvent.Type.MEMORY_DISCLOSED, actor=actor, payload=payload,
                     request_id=request_id)
    logger.info("retrieval done", extra={"request_id": request_id, "disclosure": payload,
                                         "elapsed_ms": round((time.monotonic() - started) * 1000)})
    return disclosure_id
