"""Which of the owner's spaces (areas of life) one question needs (the spaces change of 2026-12-30).

A space is picked when a word of the question matches a word of its name or description. "About me" and
"Other" are always searched. Too few hits there widens the search to every space (``orchestrator.search``).
"""
from __future__ import annotations

import re

from universal_memory.core.access.context import AuthContext
from universal_memory.models import MemoryCategory
from universal_memory.services.spaces import FALLBACK_CATEGORY

ALWAYS = ("About me", FALLBACK_CATEGORY)
_WORD = re.compile(r"[^\W_]+")
_IGNORED = frozenset("a an and are as at be by for from i in is it me my of on or the to was we what when where "
                     "which who why with you your anything everyday fits nowhere else".split())


def words(text: str) -> set[str]:
    """Lower case, without a plural s, without small words."""
    found = (word.lower() for word in _WORD.findall(text))
    return {word[:-1] if len(word) > 3 and word.endswith("s") else word for word in found if word not in _IGNORED}


def pick(ctx: AuthContext, question: str) -> tuple[str, ...]:
    """The spaces' names, as stored; "About me" and "Other" only when the owner has them."""
    if ctx.space_id is None:
        return ()
    asked = words(question)
    rows = MemoryCategory.objects.filter(space_id=ctx.space_id).order_by("created_at", "name")
    always = {name.lower() for name in ALWAYS}
    return tuple(row.name for row in rows
                 if row.name.lower() in always or asked & words(f"{row.name} {row.description}"))
