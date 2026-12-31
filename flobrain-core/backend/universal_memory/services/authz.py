"""Who is asking, for FloBrain code (04-INTERFACES.md section 3).

The names the pack promises, built on seat M2's library in ``universal_memory.core``
and FloBrain's ``Directory``. Owner seat: M2; wired by M3.

The scoped querysets are the only way views and services get rows. Call
``require_scope`` first.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from universal_memory.core.access import resolve as _resolve
from universal_memory.core.access.context import (  # noqa: F401  (re-exported)
    ADMIN,
    ALL_SCOPES,
    APPROVE,
    DELETE,
    EXPORT,
    MAIN_CHAT,
    PROPOSE,
    READ,
    SEARCH,
    UPDATE,
    AccessDenied,
    AuthContext,
    AuthzError,
    ConsentRequired,
    NotAMember,
    NotAuthenticated,
    NotFound,
    ScopeDenied,
    require_scope,
)
from universal_memory.core.access.filters import VISIBLE_STATUSES
from universal_memory.core.directory import FloBrainDirectory
from universal_memory.models import CanonicalMemory, ImportJob, MemoryCandidate, MemoryEvent


def resolve_personal_space(user, *, purpose: str = "", request_id: str = "") -> AuthContext:
    return _resolve.resolve_personal_space(
        user.id, FloBrainDirectory(), purpose=purpose, request_id=request_id
    )


def resolve_org_space(user, org_id: int, *, purpose: str = "", request_id: str = "") -> AuthContext:
    """``NotAMember`` (404) for strangers and unknown teams alike."""
    return _resolve.resolve_org_space(
        user.id, org_id, FloBrainDirectory(), purpose=purpose, request_id=request_id
    )


def resolve_buddy(user, buddy_id: str, *, org_id: int | None = None, purpose: str = "",
                  request_id: str = "") -> AuthContext:
    """Until the buddy registry exists every buddy has no grant: memory is off (``ConsentRequired``)."""
    return _resolve.resolve_buddy(
        user.id, buddy_id, FloBrainDirectory(), org_id=org_id, purpose=purpose, request_id=request_id
    )


def job_payload(ctx: AuthContext) -> dict[str, Any]:
    """What a Celery task may carry: ids only, never rights."""
    return _resolve.job_payload(ctx)


def from_job(payload: Mapping[str, Any]) -> AuthContext:
    """The rights as they are when the task runs."""
    return _resolve.from_job(payload, FloBrainDirectory())


def recheck(ctx: AuthContext) -> AuthContext:
    """Today's rights, never more than ``ctx`` had. Call before a sensitive step."""
    return _resolve.recheck(ctx, FloBrainDirectory())


def _own(model, ctx: AuthContext):
    """Rows of this memory space, for the signed-in user's own screens only."""
    if ctx.reader != MAIN_CHAT or ctx.space_id is None:
        return model.objects.none()
    return model.objects.filter(space_id=ctx.space_id)


def jobs_qs(ctx: AuthContext):
    return _own(ImportJob, ctx)


def candidates_qs(ctx: AuthContext):
    return _own(MemoryCandidate, ctx)


def events_qs(ctx: AuthContext):
    return _own(MemoryEvent, ctx)


def memories_qs(ctx: AuthContext):
    """Revoked and deleted memories are never shown (as ``filters.own_records``)."""
    return _own(CanonicalMemory, ctx).filter(status__in=VISIBLE_STATUSES)
