"""
Account security helpers shared by the auth views and the WebSocket consumer.

- Email addresses are compared and stored lower-case (``normalize_email``).
- Tokens are issued per sign-in session and checked against sign-out,
  refresh-token reuse and password changes (``issue_tokens``, ``user_for_token``).
- Sign-in failures are counted per address; too many lock it for a while
  (``LoginLockout``). ``AuthRateThrottle`` limits auth requests per client IP.
- Email ownership is proven with a signed link (``send_verification_email``).
"""
import hashlib
import logging
from datetime import datetime, timedelta, timezone as dt_timezone
from typing import Optional
from urllib.parse import quote

from django.conf import settings
from django.core import signing
from django.core.cache import cache
from django.core.mail import send_mail
from django.utils import timezone
from rest_framework.throttling import SimpleRateThrottle

from .jwt_utils import decode_token, make_access_token, make_refresh_token, new_session_id
from .models import RevokedSession, User

logger = logging.getLogger(__name__)

_UserManager = getattr(User, "objects")


# --- Email -------------------------------------------------------------------

def normalize_email(value: str) -> str:
    return (value or "").strip().lower()


def find_user_by_email(email: str) -> Optional[User]:
    """Case-insensitive lookup (older rows may still be mixed-case)."""
    return _UserManager.filter(email__iexact=normalize_email(email)).first()


# --- Tokens ------------------------------------------------------------------

def issue_tokens(user: User, sid: Optional[str] = None) -> dict:
    """Access + refresh token for one sign-in session (a new one if ``sid`` is None)."""
    sid = sid or new_session_id()
    version = user.token_version
    return {
        "access_token": make_access_token(str(user.id), sid, version),
        "refresh_token": make_refresh_token(str(user.id), sid, version),
        "userId": str(user.id),
    }


def _expiry(payload: dict) -> datetime:
    exp = payload.get("exp")
    if exp is None:
        return timezone.now()
    return datetime.fromtimestamp(exp, tz=dt_timezone.utc)


def revoke_session(sid: Optional[str], until: datetime) -> None:
    """Refuse every token of session ``sid`` until ``until`` (its last token's expiry)."""
    if not sid:
        return
    session, created = RevokedSession.objects.get_or_create(sid=sid, defaults={"expires_at": until})
    if not created and session.expires_at < until:
        session.expires_at = until
        session.save(update_fields=["expires_at"])


def revoke_session_of(payload: dict) -> None:
    """Revoke the session a token belongs to, for as long as a refresh token could live."""
    from .jwt_utils import REFRESH_LIFETIME

    until = max(_expiry(payload), timezone.now() + timedelta(seconds=REFRESH_LIFETIME))
    revoke_session(payload.get("sid"), until)


def session_revoked(sid: Optional[str]) -> bool:
    return bool(sid) and RevokedSession.objects.filter(sid=sid).exists()


def user_for_token(token: str, kind: str) -> tuple[Optional[User], Optional[dict]]:
    """``(user, payload)`` when ``token`` is a live token of type ``kind``, else ``(None, None)``.

    Live means: valid signature and expiry, the user exists, the token's version
    matches the user's (no password change since), and its session is not revoked.
    """
    payload = decode_token(token or "")
    if not payload or payload.get("type") != kind:
        return None, None
    user_id = payload.get("sub")
    if not user_id:
        return None, None
    try:
        user = _UserManager.get(id=user_id)
    except (User.DoesNotExist, ValueError, AttributeError):
        return None, None
    except Exception:  # malformed id for the UUID field
        return None, None
    if int(payload.get("ver") or 0) != user.token_version:
        return None, None
    if session_revoked(payload.get("sid")):
        return None, None
    return user, payload


def revoke_all_tokens(user: User) -> None:
    """Invalidate every token issued to ``user`` so far (e.g. after a password change)."""
    _UserManager.filter(id=user.id).update(token_version=user.token_version + 1)
    user.token_version += 1


def refresh_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# --- Brute-force protection ----------------------------------------------------

class LoginLockout:
    """Counts failed sign-ins per email; ``LOGIN_MAX_FAILURES`` in the window locks it."""

    @staticmethod
    def _key(email: str) -> str:
        digest = hashlib.sha256(normalize_email(email).encode()).hexdigest()
        return f"auth:login-failures:{digest}"

    @staticmethod
    def window() -> int:
        return int(getattr(settings, "LOGIN_LOCKOUT_SECONDS", 15 * 60))

    @classmethod
    def is_locked(cls, email: str) -> bool:
        limit = int(getattr(settings, "LOGIN_MAX_FAILURES", 5))
        return (cache.get(cls._key(email)) or 0) >= limit

    @classmethod
    def record_failure(cls, email: str) -> None:
        key = cls._key(email)
        if cache.add(key, 1, timeout=cls.window()):
            return
        try:
            cache.incr(key)
        except ValueError:  # expired between add() and incr()
            cache.set(key, 1, timeout=cls.window())

    @classmethod
    def clear(cls, email: str) -> None:
        cache.delete(cls._key(email))


class AuthRateThrottle(SimpleRateThrottle):
    """Per client IP limit on register / sign-in / refresh / verification (scope "auth").

    The client IP comes from REMOTE_ADDR, or from X-Forwarded-For as far as
    REST_FRAMEWORK["NUM_PROXIES"] trusts it (1 behind the AWS load balancer).
    """

    scope = "auth"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


# --- Email verification ----------------------------------------------------------

_VERIFY_SALT = "flobrain.users.verify-email"


def make_verification_token(user: User) -> str:
    # Bound to the address: changing the email invalidates links sent to the old one.
    return signing.dumps({"u": str(user.id), "e": normalize_email(user.email)}, salt=_VERIFY_SALT)


def user_for_verification_token(token: str) -> Optional[User]:
    max_age = int(getattr(settings, "EMAIL_VERIFICATION_MAX_AGE_SECONDS", 48 * 3600))
    try:
        data = signing.loads(token or "", salt=_VERIFY_SALT, max_age=max_age)
    except signing.BadSignature:  # includes SignatureExpired
        return None
    if not isinstance(data, dict):
        return None
    user = _UserManager.filter(id=data.get("u")).first()
    if user is None or normalize_email(user.email) != data.get("e"):
        return None
    return user


def frontend_url() -> str:
    url = (getattr(settings, "FRONTEND_URL", "") or "").rstrip("/")
    if url:
        return url
    origins = list(getattr(settings, "CORS_ALLOWED_ORIGINS", []) or [])
    return (origins[0] if origins else "http://localhost:3000").rstrip("/")


def send_verification_email(user: User) -> bool:
    """Email the confirmation link. Never raises; returns whether it was sent."""
    if not getattr(settings, "EMAIL_HOST", ""):
        logger.warning("SMTP is not configured; no verification email sent to user %s", user.id)
        return False
    link = f"{frontend_url()}/verify-email?token={quote(make_verification_token(user))}"
    try:
        send_mail(
            subject="Confirm your FloBrain email address",
            message=(
                "Open this link to confirm your email address for FloBrain:\n\n"
                f"{link}\n\n"
                "The link works for 48 hours. If you did not create a FloBrain account, ignore this email."
            ),
            from_email=getattr(settings, "EMAIL_HOST_USER", "") or None,
            recipient_list=[user.email],
            fail_silently=False,
        )
        return True
    except Exception:
        logger.exception("Verification email to user %s failed", user.id)
        return False
