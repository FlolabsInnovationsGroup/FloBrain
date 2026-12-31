"""R8: how much found text one answer may take (10-RETRIEVAL-PLAN.md sections 6 and 7, change 26 and 27)."""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from django.conf import settings

from universal_memory.core.access.context import WEBSITE


@dataclass(frozen=True)
class ModelInfo:
    model_id: str = ""
    window_tokens: int | None = None  # None: settings.RETRIEVAL_DEFAULT_MODEL_WINDOW
    fixed_prompt_tokens: int = 0  # the system prompt and the question


def tokens(text: str) -> int:
    return math.ceil(len(text) / settings.RETRIEVAL_CHARS_PER_TOKEN)


def ceiling(model: ModelInfo, *, reader: str, plan_cap: int | None = None, caller_ceiling: int | None = None) -> int:
    """The smallest of: the window minus answer room and fixed prompt, the plan's cap, the caller's ceiling.

    The website chat keeps one fixed cap. Never below zero. ``caller_ceiling`` is a limit, not a target.
    """
    window = model.window_tokens or settings.RETRIEVAL_DEFAULT_MODEL_WINDOW
    limits = [math.floor(window * (1 - settings.RETRIEVAL_ANSWER_ROOM)) - model.fixed_prompt_tokens]
    limits += [limit for limit in (plan_cap, caller_ceiling) if limit is not None]
    if reader == WEBSITE:
        limits.append(settings.RETRIEVAL_WEBSITE_MAX_TOKENS)
    return max(0, min(limits))


def fit(texts: Sequence[str], limit: int) -> tuple[list[int], int]:
    """Which items fit, best first, and the tokens they take. One that does not fit is skipped, and a smaller
    one after it may still go in."""
    kept, used = [], 0
    for number, text in enumerate(texts):
        size = tokens(text)
        if used + size <= limit:
            kept.append(number)
            used += size
    return kept, used
