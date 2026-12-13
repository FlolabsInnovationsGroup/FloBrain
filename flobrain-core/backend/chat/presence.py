"""
Who is online in Flo-Chat.

Each open chat socket counts as one connection for its user, stored in the
Django cache (Redis in production: set CACHE_URL so every server process
shares it). The count expires PRESENCE_TTL_SECONDS after the last connect or
client ping, so a server crash can't leave someone "online" forever.
Clients should send {"type": "ping"} about every 30 seconds.
"""
from django.core.cache import cache

PRESENCE_TTL_SECONDS = 90


def _key(user_id):
    return f"chat:presence:{user_id}"


def connected(user_id):
    key = _key(user_id)
    if cache.add(key, 1, PRESENCE_TTL_SECONDS):
        return
    try:
        cache.incr(key)
    except ValueError:  # expired between add() and incr()
        cache.set(key, 1, PRESENCE_TTL_SECONDS)
    cache.touch(key, PRESENCE_TTL_SECONDS)


def disconnected(user_id):
    """Count one socket closed. Returns True if the user is still online."""
    key = _key(user_id)
    try:
        remaining = cache.decr(key)
    except ValueError:
        return False
    if remaining <= 0:
        cache.delete(key)
        return False
    return True


def heartbeat(user_id):
    key = _key(user_id)
    if not cache.touch(key, PRESENCE_TTL_SECONDS):
        cache.set(key, 1, PRESENCE_TTL_SECONDS)


def is_online(user_id):
    return (cache.get(_key(user_id)) or 0) > 0


def online_ids(user_ids):
    keys = {_key(uid): uid for uid in user_ids}
    values = cache.get_many(list(keys))
    return {keys[k] for k, v in values.items() if (v or 0) > 0}
