"""The search the gateway uses: M2's hybrid search over Django's database (R5 wired, M3 2026-12-31).

Switched on with ``RETRIEVAL_V2``, once M1's index migrations (``embedding`` and ``search`` columns,
``rt_*`` tables) are applied. Until M1's ``embed()`` (#441) is on ``main`` there are no vectors and the
search runs on keywords alone, which M2's code logs.
"""
from __future__ import annotations

from django.conf import settings

from universal_memory.core.access.context import AuthContext
from universal_memory.core.django_db import DjangoDatabase
from universal_memory.core.search.hybrid import HybridSearch, SearchPlan
from universal_memory.core.settings import MemorySettings
from universal_memory.retrieval.router import RoutePlan


def embed(texts: list[str]):
    from universal_memory.retrieval.embeddings import embed as m1_embed  # M1, R3; ImportError: keywords only

    return m1_embed(texts)


def memory_settings() -> MemorySettings:
    """M2's numbers, from FloBrain's settings (10-RETRIEVAL-PLAN.md section 6)."""
    return MemorySettings(
        search_k=settings.RETRIEVAL_K_PER_SEARCH, search_rrf_k=settings.RETRIEVAL_RRF_K,
        search_max_queries=settings.RETRIEVAL_MAX_QUERIES, rerank_top=settings.RETRIEVAL_RERANK_TOP,
    )


def search_plan(plan: RoutePlan) -> SearchPlan:
    return SearchPlan(plan.indexes, plan.queries, plan.spaces, tuple(plan.files), plan.chat_id)


class HybridEngine:
    """``orchestrator.Search`` over M2's ``HybridSearch``: run, merge, then load the texts under the same rules."""

    def __init__(self, db=None, embedder=embed):
        self._search = HybridSearch(db or DjangoDatabase(), embedder, memory_settings())

    def find(self, plan: RoutePlan, ctx: AuthContext):
        wanted = search_plan(plan)
        merged = self._search.merge(self._search.run(wanted, ctx))
        return self._search.load(merged, wanted, ctx)
