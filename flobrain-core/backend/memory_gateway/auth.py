"""Who is calling: a memory access token (``fbm_...``) or the website's user JWT."""
from dataclasses import dataclass
from datetime import timedelta
from typing import Optional

from django.db.models import Q
from django.utils import timezone

from flobrain.api_support import JWTUserRateThrottle, authenticate
from users.models import User

from .models import TOKEN_SCHEME, MemoryAccessToken, hash_token, password_mark

LAST_USED_INTERVAL = timedelta(minutes=1)
_UNRESOLVED = object()


@dataclass(frozen=True)
class Caller:
    user: User
    token: Optional[MemoryAccessToken] = None

    @property
    def owner_id(self) -> str:
        return str(self.user.id)

    @property
    def can_write(self) -> bool:
        return self.token is None or self.token.can_write


def _bearer_credential(request) -> str:
    header = request.META.get("HTTP_AUTHORIZATION") or ""
    return header[7:].strip() if header.startswith("Bearer ") else ""


def _caller_from_access_token(credential: str) -> Optional[Caller]:
    token = (
        MemoryAccessToken.objects.active()
        .select_related("user")
        .filter(token_hash=hash_token(credential))
        .first()
    )
    if token is None or token.password_mark != password_mark(token.user):
        return None
    now = timezone.now()
    # Conditional update: at most one write a minute, however many requests arrive.
    MemoryAccessToken.objects.filter(pk=token.pk).filter(
        Q(last_used_at__isnull=True) | Q(last_used_at__lte=now - LAST_USED_INTERVAL)
    ).update(last_used_at=now)
    return Caller(user=token.user, token=token)


def resolve_caller(request) -> Optional[Caller]:
    """The caller of a gateway endpoint (cached on the request), or None for a 401."""
    caller = getattr(request, "_memory_gateway_caller", _UNRESOLVED)
    if caller is _UNRESOLVED:
        credential = _bearer_credential(request)
        if credential.startswith(TOKEN_SCHEME):
            caller = _caller_from_access_token(credential)
        else:
            user = authenticate(request)
            caller = Caller(user=user) if user else None
        request._memory_gateway_caller = caller
    return caller


class GatewayThrottle(JWTUserRateThrottle):
    """The shared write limits, keyed on the user behind either kind of credential."""

    def get_cache_key(self, request, view):
        caller = resolve_caller(request)
        ident = f"user:{caller.user.id}" if caller else f"ip:{self.get_ident(request)}"
        return self.cache_format % {"scope": self.scope, "ident": ident}
