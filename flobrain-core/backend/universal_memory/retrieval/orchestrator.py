"""R8 (M3 part): one search round for a routed question, widened when the chosen spaces hold too little.

``Search`` is the plug for M2's hybrid search (run, merge, load); the access conditions stay inside its SQL.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any, Protocol

from django.conf import settings

from universal_memory.core.access.context import AuthContext
from universal_memory.core.access.filters import MEMORIES
from universal_memory.retrieval.router import RoutePlan


class Item(Protocol):
    """What M2's ``Found`` holds."""
    key: str
    index: str
    row_id: str
    score: float
    text: str
    data_class: int
    may_leave: bool
    source: Any


class Search(Protocol):
    def find(self, plan: RoutePlan, ctx: AuthContext) -> Sequence[Item]:
        """Best first. Raises ``AuthzError`` before anything is read; a database error is raised, never empty."""


@dataclass(frozen=True)
class Round:
    items: tuple[Item, ...]
    widened: bool


def search(engine: Search, plan: RoutePlan, ctx: AuthContext) -> Round:
    """The plan's search; then, with fewer memory hits than ``RETRIEVAL_SPACE_WIDEN_MIN_HITS`` in the chosen
    spaces, the memories of every space this reader may see. Hits already found keep their place."""
    items = list(engine.find(plan, ctx))
    hits = sum(1 for item in items if item.index == MEMORIES)
    if plan.spaces is None or MEMORIES not in plan.indexes or hits >= settings.RETRIEVAL_SPACE_WIDEN_MIN_HITS:
        return Round(tuple(items), False)
    seen = {item.key for item in items}
    wider = engine.find(replace(plan, indexes=(MEMORIES,), spaces=None), ctx)
    items += [item for item in wider if item.key not in seen]
    return Round(tuple(items), True)
