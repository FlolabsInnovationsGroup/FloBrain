"""
Flo-Chat typing indicator throttle.

Typing frames are never stored. Each user's "started typing" (and, separately,
"stopped typing") broadcast in a room is limited to one per
TYPING_THROTTLE_SECONDS, using the shared Django cache so the limit holds
across server processes. Clients expire an indicator on their own after a few
seconds without a new event, so a dropped "stop" is harmless.
"""
from django.core.cache import cache

TYPING_THROTTLE_SECONDS = 2


def _key(room_id, user_id, active):
    return f"chat:typing:{room_id}:{user_id}:{'on' if active else 'off'}"


def should_broadcast(room_id, user_id, active):
    """True if this start/stop may be relayed now (and starts the window)."""
    return bool(cache.add(_key(room_id, user_id, active), 1, TYPING_THROTTLE_SECONDS))
