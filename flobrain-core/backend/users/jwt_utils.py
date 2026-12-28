"""
JWT creation and validation for auth (custom User model, not Django AUTH_USER_MODEL).

Every token carries:
- ``sid``: the sign-in session, shared by the access and refresh tokens of one
  sign-in. Sign-out revokes the session, so its access tokens stop working too.
- ``ver``: the user's ``token_version`` when issued. A password change bumps the
  version, which invalidates every earlier token of that user.
Tokens issued before these claims existed have neither; they are treated as
session-less and version 0, and are replaced on the next refresh.
"""
import secrets
import time
from typing import Optional

import jwt
from django.conf import settings

# Token lifetimes (seconds)
ACCESS_LIFETIME = 60 * 60  # 1 hour
REFRESH_LIFETIME = 7 * 24 * 60 * 60  # 7 days
ALGORITHM = "HS256"


def new_session_id() -> str:
    return secrets.token_urlsafe(16)


def _make_token(user_id: str, kind: str, lifetime: int, sid: Optional[str], version: int) -> str:
    now = int(time.time())
    payload = {
        "sub": user_id,
        "type": kind,
        "exp": now + lifetime,
        "iat": now,
        # Unique per token, so a rotated refresh token never equals its successor.
        "jti": secrets.token_urlsafe(12),
        "ver": int(version or 0),
    }
    if sid:
        payload["sid"] = sid
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def make_access_token(user_id: str, sid: Optional[str] = None, version: int = 0) -> str:
    return _make_token(user_id, "access", ACCESS_LIFETIME, sid, version)


def make_refresh_token(user_id: str, sid: Optional[str] = None, version: int = 0) -> str:
    return _make_token(user_id, "refresh", REFRESH_LIFETIME, sid, version)


def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[ALGORITHM],
        )
    except jwt.InvalidTokenError:
        return None
