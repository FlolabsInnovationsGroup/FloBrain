"""R6: which indexes, queries and spaces one question needs (10-RETRIEVAL-PLAN.md sections 3 and 6).

Rules run first, with no model. A planner (a model call, optional) may then drop indexes from the rules'
list and add rewrites of the question; it can never add an index, and anything it returns that does not fit
is thrown away for the rules' plan with one query. The plan's fields have the names of M2's ``SearchPlan``.
"""
from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from django.conf import settings

from universal_memory.core.access.context import BUDDY, MAIN_CHAT, ROOM_BOT, WEBSITE, AuthContext
from universal_memory.core.access.filters import DOCUMENTS, HISTORY, KNOWLEDGE, MEMORIES
from universal_memory.retrieval import spaces as space_picker

logger = logging.getLogger("universal_memory.retrieval")

RULE_INDEXES = {  # 10-RETRIEVAL-PLAN.md section 8, a row per reader
    MAIN_CHAT: (MEMORIES, KNOWLEDGE, HISTORY, DOCUMENTS),
    ROOM_BOT: (MEMORIES, KNOWLEDGE, HISTORY, DOCUMENTS),
    WEBSITE: (KNOWLEDGE,),
    BUDDY: (MEMORIES, KNOWLEDGE, DOCUMENTS),  # FloBrain passes a buddy the last turns itself
}
_QUOTED = re.compile(r"[\"“„«][^\"“”„«»]+[\"”“»]")
# As in M2's keyword search: a word with a digit is a code or an id (E-4471, CS50), unless it is a measure (3pm, 15kg).
_MEASURE = re.compile(r"[0-9]{1,4}(?:[.,:][0-9]+)?(?:[a-z]{1,2}|[%€$£°])?", re.IGNORECASE)

Planner = Callable[[str, tuple[str, ...], int], Mapping]  # (question, allowed indexes, most queries) -> plan


@dataclass(frozen=True)
class RoutePlan:
    indexes: tuple[str, ...]
    queries: tuple[str, ...]  # the question first; never logged
    spaces: tuple[str, ...] | None  # space names to search; None: every space the reader may see
    short: bool
    source: str  # "rules" | "planner"
    fallback: str | None = None  # why the planner's answer was not used
    files: tuple = ()  # M2's SearchPlan.files: ids the platform handed over in this call
    chat_id: int | None = None  # M2's SearchPlan.chat_id: old turns of this chat only

    def log_fields(self) -> dict:
        """What the log may hold: names and counts, never the user's words."""
        return {"indexes": list(self.indexes), "queries": len(self.queries), "short": self.short,
                "spaces": None if self.spaces is None else len(self.spaces), "source": self.source,
                "fallback": self.fallback}


def is_short(question: str) -> bool:
    words = [word.strip(".,;:!?()'’") for word in question.split()]
    has_code = any(any(ch.isdigit() for ch in word) and not _MEASURE.fullmatch(word) for word in words)
    return len(words) <= settings.RETRIEVAL_SHORT_LOOKUP_WORDS or has_code or bool(_QUOTED.search(question))


def route(ctx: AuthContext, question: str, *, planner: Planner | None = None) -> RoutePlan:
    question = " ".join(question.split())
    indexes = RULE_INDEXES.get(ctx.reader, ())
    spaces = space_picker.pick(ctx, question) if MEMORIES in indexes else None
    short = is_short(question)
    plan = RoutePlan(indexes, (question,), spaces, short, "rules")
    if planner is not None and not short:
        plan = _with_planner(plan, planner)
    logger.info("retrieval plan", extra={"request_id": ctx.request_id, "plan": plan.log_fields()})
    return plan


def _with_planner(plan: RoutePlan, planner: Planner) -> RoutePlan:
    limit = settings.RETRIEVAL_MAX_QUERIES
    try:
        answer = planner(plan.queries[0], plan.indexes, limit)
    except Exception as exc:  # noqa: BLE001 - the rules' plan always answers
        return _fallback(plan, "timeout" if isinstance(exc, TimeoutError) else "planner_error")
    if not isinstance(answer, Mapping):
        return _fallback(plan, "invalid_output")
    indexes, queries = answer.get("indexes"), answer.get("queries", [])
    if not isinstance(indexes, list) or not isinstance(queries, list) or not all(
            isinstance(item, str) for item in [*indexes, *queries]):
        return _fallback(plan, "invalid_output")
    kept = tuple(index for index in plan.indexes if index in indexes)  # drops only, in the rules' order
    rewrites = [" ".join(query.split()) for query in queries]
    queries = tuple(dict.fromkeys([plan.queries[0], *filter(None, rewrites)]))[:limit]
    if not kept:
        return _fallback(plan, "invalid_output")
    return RoutePlan(kept, queries, plan.spaces if MEMORIES in kept else None, plan.short, "planner")


def _fallback(plan: RoutePlan, reason: str) -> RoutePlan:
    return RoutePlan(plan.indexes, plan.queries[:1], plan.spaces, plan.short, "rules", reason)
