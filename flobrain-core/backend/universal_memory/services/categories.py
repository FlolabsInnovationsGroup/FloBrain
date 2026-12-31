"""The owner's spaces (areas of life, ``MemoryCategory``) for the app: list and rename (M3, 2026-12-31).

Memories point at their space's row, so renaming the row moves every memory at once and
touches none of them. "About me" and "Other" keep their names: M1's approval falls back to
"Other" by name, and chat search always includes both (the spaces change).
Creating a space happens only at approval (M1). Deleting and merging are not built.
"""
from __future__ import annotations

from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Count, Q

from universal_memory.models import CanonicalMemory, MemoryCategory
from universal_memory.services import authz
from universal_memory.services.domain import InvalidClaim
from universal_memory.services.spaces import FALLBACK_CATEGORY

FIXED_NAMES = frozenset({"about me", FALLBACK_CATEGORY.lower()})
_VISIBLE = Q(memories__status__in=(CanonicalMemory.Status.ACTIVE, CanonicalMemory.Status.SUPERSEDED,
                                   CanonicalMemory.Status.ARCHIVED))


def _own(ctx):
    if ctx.reader != authz.MAIN_CHAT or ctx.space_id is None:
        return MemoryCategory.objects.none()
    return MemoryCategory.objects.filter(space_id=ctx.space_id)


def list_spaces(ctx):
    authz.require_scope(ctx, authz.READ)
    return _own(ctx).annotate(memory_count=Count("memories", filter=_VISIBLE)).order_by("created_at", "name")


def rename(ctx, category_id: UUID, *, name: str | None = None, description: str | None = None) -> MemoryCategory:
    """``memory:admin``: the owner of a personal space, a team's lead."""
    authz.require_scope(ctx, authz.ADMIN)
    with transaction.atomic():
        category = _own(ctx).select_for_update().filter(id=category_id).first()
        if category is None:
            raise authz.NotFound("Not found.")
        if name is not None:
            name = " ".join(name.split())
            if category.name.lower() in FIXED_NAMES and name.lower() != category.name.lower():
                raise InvalidClaim({"name": ["This space keeps its name."]})
            if _own(ctx).filter(name__iexact=name).exclude(id=category.id).exists():
                raise InvalidClaim({"name": ["You already have a space with this name."]})
            category.name = name
        if description is not None:
            category.description = description
        try:
            with transaction.atomic():
                category.save()
        except IntegrityError:  # the same name, made at the same moment
            raise InvalidClaim({"name": ["You already have a space with this name."]}) from None
    return category
