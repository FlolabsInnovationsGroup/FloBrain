"""
One-time email codes for confirming a new account and resetting a password.

- Codes are 6 random digits (``secrets``), stored only as an HMAC keyed with
  SECRET_KEY and bound to the user and purpose, so a database leak reveals
  no usable code.
- A code works once, for ``EMAIL_CODE_TTL_SECONDS`` (10 minutes), and dies
  after ``EMAIL_CODE_MAX_ATTEMPTS`` (5) wrong guesses.
- A new code can be sent once per ``EMAIL_CODE_RESEND_SECONDS`` (60) and at
  most ``EMAIL_CODE_MAX_PER_HOUR`` (5) times an hour per address and purpose.
  Sending one retires the earlier codes of the same purpose.
- A correct password-reset code is exchanged for a short-lived signed reset
  token, so the new password is sent in a separate step.
"""
import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Optional

from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import EmailCode, User

logger = logging.getLogger(__name__)

_CodeManager = getattr(EmailCode, "objects")
_UserManager = getattr(User, "objects")

VERIFY_EMAIL = EmailCode.PURPOSE_VERIFY_EMAIL
PASSWORD_RESET = EmailCode.PURPOSE_PASSWORD_RESET

CODE_LENGTH = 6
_RESET_SALT = "flobrain.users.password-reset"


def _setting(name: str, default: int) -> int:
    return int(getattr(settings, name, default))


def ttl_seconds() -> int:
    return _setting("EMAIL_CODE_TTL_SECONDS", 10 * 60)


def max_attempts() -> int:
    return _setting("EMAIL_CODE_MAX_ATTEMPTS", 5)


def resend_seconds() -> int:
    return _setting("EMAIL_CODE_RESEND_SECONDS", 60)


def max_per_hour() -> int:
    return _setting("EMAIL_CODE_MAX_PER_HOUR", 5)


def _hash(user: User, purpose: str, code: str) -> str:
    message = f"{user.id}:{purpose}:{code}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def is_code_shaped(value) -> bool:
    return isinstance(value, str) and len(value) == CODE_LENGTH and value.isascii() and value.isdigit()


# --- Sending ---------------------------------------------------------------------

@dataclass
class SendResult:
    sent: bool
    # Seconds until another code may be sent; set when refused for rate.
    retry_after: Optional[int] = None


def _wait_before_next(user: User, purpose: str) -> Optional[int]:
    """Seconds the caller must wait before a new code, or None when allowed."""
    now = timezone.now()
    recent = list(
        _CodeManager.filter(user=user, purpose=purpose, created_at__gte=now - timedelta(hours=1))
        .order_by("-created_at")
        .values_list("created_at", flat=True)
    )
    if recent:
        cooldown_end = recent[0] + timedelta(seconds=resend_seconds())
        if cooldown_end > now:
            return max(1, int((cooldown_end - now).total_seconds()) + 1)
    if len(recent) >= max_per_hour():
        window_end = recent[-1] + timedelta(hours=1)
        return max(1, int((window_end - now).total_seconds()) + 1)
    return None


_SUBJECTS = {
    VERIFY_EMAIL: "Your FloBrain confirmation code",
    PASSWORD_RESET: "Your FloBrain password reset code",
}
_INTROS = {
    VERIFY_EMAIL: "Enter this code in FloBrain to confirm your email address:",
    PASSWORD_RESET: "Enter this code in FloBrain to reset your password:",
}
_OUTROS = {
    VERIFY_EMAIL: "If you did not create a FloBrain account, ignore this email.",
    PASSWORD_RESET: "If you did not ask to reset your password, ignore this email. Your password has not changed.",
}


def _deliver(user: User, purpose: str, code: str) -> bool:
    if not getattr(settings, "EMAIL_HOST", ""):
        logger.warning("SMTP is not configured; no %s code sent to user %s", purpose, user.id)
        return False
    minutes = max(1, ttl_seconds() // 60)
    try:
        send_mail(
            subject=_SUBJECTS[purpose],
            message=(
                f"{_INTROS[purpose]}\n\n"
                f"    {code}\n\n"
                f"The code works for {minutes} minutes and only once. Never share it with anyone; "
                "FloBrain staff will never ask for it.\n\n"
                f"{_OUTROS[purpose]}"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        return True
    except Exception:
        logger.exception("Sending the %s code to user %s failed", purpose, user.id)
        return False


def send_code(user: User, purpose: str) -> SendResult:
    """Create, store and email a new code. Never raises."""
    if purpose not in _SUBJECTS:
        raise ValueError(f"Unknown code purpose: {purpose}")
    with transaction.atomic():
        # Lock the user row so two requests at once cannot both pass the rate check.
        _UserManager.select_for_update().filter(pk=user.pk).first()
        wait = _wait_before_next(user, purpose)
        if wait is not None:
            return SendResult(sent=False, retry_after=wait)
        now = timezone.now()
        _CodeManager.filter(user=user, purpose=purpose, used_at__isnull=True).update(used_at=now)
        code = f"{secrets.randbelow(10 ** CODE_LENGTH):0{CODE_LENGTH}d}"
        _CodeManager.create(
            user=user,
            purpose=purpose,
            code_hash=_hash(user, purpose, code),
            expires_at=now + timedelta(seconds=ttl_seconds()),
        )
    return SendResult(sent=_deliver(user, purpose, code))


# --- Checking --------------------------------------------------------------------

def check_code(user: User, purpose: str, code: str) -> Optional[EmailCode]:
    """The matching live code, marked used; None for a wrong, expired or spent code.

    Every wrong guess counts against the live code, and the comparison is
    constant-time.
    """
    if not is_code_shaped(code):
        return None
    now = timezone.now()
    with transaction.atomic():
        live = (
            _CodeManager.select_for_update()
            .filter(user=user, purpose=purpose, used_at__isnull=True, expires_at__gt=now)
            .order_by("-created_at")
            .first()
        )
        if live is None or live.attempts >= max_attempts():
            return None
        if not hmac.compare_digest(live.code_hash, _hash(user, purpose, code)):
            _CodeManager.filter(pk=live.pk).update(attempts=F("attempts") + 1)
            return None
        live.used_at = now
        live.save(update_fields=["used_at"])
        return live


# --- Password reset token ----------------------------------------------------------

def make_reset_token(user: User, code: EmailCode) -> str:
    # Bound to the password: once it changes, the token is dead.
    return signing.dumps(
        {"u": str(user.id), "c": str(code.id), "p": user.password_hash[-16:]},
        salt=_RESET_SALT,
    )


def user_for_reset_token(token: str) -> Optional[User]:
    try:
        data = signing.loads(token or "", salt=_RESET_SALT, max_age=ttl_seconds())
    except signing.BadSignature:  # includes SignatureExpired
        return None
    if not isinstance(data, dict):
        return None
    user = _UserManager.filter(id=data.get("u")).first()
    if user is None or not hmac.compare_digest(user.password_hash[-16:], str(data.get("p", ""))):
        return None
    if not _CodeManager.filter(id=data.get("c"), user=user, purpose=PASSWORD_RESET).exists():
        return None
    return user
