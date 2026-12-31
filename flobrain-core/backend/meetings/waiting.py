"""Waiting-room presence kept in the shared cache and pushed over Channels.

Each meeting occurrence has its own entry. Every participant carries a
``seen`` timestamp and the whole cache entry has a 60-second TTL, so a user
who closes the tab disappears on their own even if nobody else refreshes.
"""
import logging
from datetime import timezone as dt_timezone

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.core.cache import cache
from django.utils import timezone

from chat.serializers import initials
from users.display import public_name

logger = logging.getLogger(__name__)

WAITING_ROOM_TTL_SECONDS = 60


def cache_key(meeting_id, occurrence_start):
    stamp = occurrence_start.astimezone(dt_timezone.utc).isoformat()
    return f"meetings:waiting-room:{meeting_id}:{stamp}"


def group_name(meeting_id, occurrence_start):
    stamp = int(occurrence_start.astimezone(dt_timezone.utc).timestamp())
    return f"meeting_waiting_room_{meeting_id}_{stamp}"


def _active_state(raw, now_ts):
    if not isinstance(raw, dict):
        return {}

    active = {}
    for user_id, entry in raw.items():
        if not isinstance(entry, dict):
            continue
        try:
            seen = float(entry.get("seen", 0))
        except (TypeError, ValueError):
            continue
        if now_ts - seen >= WAITING_ROOM_TTL_SECONDS:
            continue
        active[str(user_id)] = {
            "id": str(user_id),
            "name": str(entry.get("name") or "User"),
            "initials": str(entry.get("initials") or "?"),
            "order": int(entry.get("order") or 0),
            "seen": seen,
        }
    return active


def _load_state(meeting_id, occurrence_start, now=None):
    now = now or timezone.now()
    now_ts = now.timestamp()
    key = cache_key(meeting_id, occurrence_start)
    raw = cache.get(key)
    state = _active_state(raw, now_ts)

    if raw is not None and state != raw:
        if state:
            cache.set(key, state, timeout=WAITING_ROOM_TTL_SECONDS)
        else:
            cache.delete(key)

    return state, now_ts


def _save_state(meeting_id, occurrence_start, state):
    key = cache_key(meeting_id, occurrence_start)
    if state:
        cache.set(key, state, timeout=WAITING_ROOM_TTL_SECONDS)
    else:
        cache.delete(key)


def mark_waiting(meeting_id, occurrence_start, user, now=None):
    """Add or refresh one user and return the active cache state."""
    state, now_ts = _load_state(meeting_id, occurrence_start, now)
    user_id = str(user.id)
    existing = state.get(user_id)
    name = public_name(user)
    state[user_id] = {
        "id": user_id,
        "name": name,
        "initials": initials(name),
        "order": existing["order"] if existing else max(
            (entry["order"] for entry in state.values()),
            default=0,
        ) + 1,
        "seen": now_ts,
    }
    _save_state(meeting_id, occurrence_start, state)
    return state


def clear_waiting(meeting_id, occurrence_start, user, now=None):
    """Remove one user from the waiting room."""
    state, _ = _load_state(meeting_id, occurrence_start, now)
    state.pop(str(user.id), None)
    _save_state(meeting_id, occurrence_start, state)
    return state


def active_participants(meeting_id, occurrence_start, now=None):
    state, _ = _load_state(meeting_id, occurrence_start, now)
    return [
        {
            "id": entry["id"],
            "name": entry["name"],
            "initials": entry["initials"],
        }
        for entry in sorted(
            state.values(),
            key=lambda item: (item["order"], item["id"]),
        )
    ]


def participants_for_user(participants, user_id):
    """Put the current user first and mark their row with ``is_you``."""
    current_id = str(user_id) if user_id is not None else None
    ordered = [
        person
        for person in participants
        if str(person.get("id")) == current_id
    ] + [
        person
        for person in participants
        if str(person.get("id")) != current_id
    ]

    return [
        {
            "id": str(person["id"]),
            "name": person["name"],
            "initials": person["initials"],
            "is_you": str(person["id"]) == current_id,
        }
        for person in ordered
    ]


def broadcast(meeting_id, occurrence_start, snapshot):
    """Push the updated waiting-room snapshot to sockets in this occurrence."""
    layer = get_channel_layer()
    if layer is None:
        return

    payload = {
        "event": "waiting_room.updated",
        "meeting_id": meeting_id,
        "occurrence_start": occurrence_start.isoformat(),
        **snapshot,
    }
    try:
        async_to_sync(layer.group_send)(
            group_name(meeting_id, occurrence_start),
            {
                "type": "meeting.waiting_room",
                "payload": payload,
            },
        )
    except Exception:  # pragma: no cover - depends on cache/channel outage
        logger.exception(
            "Waiting-room broadcast failed for meeting %s",
            meeting_id,
        )
