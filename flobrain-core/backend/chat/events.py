"""
Room-group broadcasts used by the REST views (BE-14/15/16).

Every event goes to the ``chat_room_<id>`` group that ChatRoomConsumer
joins. Two kinds of group message exist:

- ``chat.event``: a JSON payload forwarded to every socket as-is
  (``{"event": "member.added", ...}``);
- ``chat.kick``: tells sockets to close. With ``user_id`` only that user's
  sockets close; without it every socket in the room closes.

Broadcasts run after the DB transaction commits, so clients never hear
about a change that was rolled back. A channel-layer outage is logged and
never fails the HTTP request: the database is the source of truth and
clients resync from the REST API.
"""
import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

logger = logging.getLogger(__name__)

CLOSE_CODE_REMOVED = 4403
CLOSE_CODE_ROOM_DELETED = 4404


def room_group_name(room_id):
    return f"chat_room_{room_id}"


def _send(room_id, message):
    layer = get_channel_layer()
    if layer is None:
        return
    try:
        async_to_sync(layer.group_send)(room_group_name(room_id), message)
    except Exception:  # pragma: no cover - depends on Redis availability
        logger.exception("Chat broadcast to room %s failed", room_id)


def broadcast_event(room_id, event, **payload):
    message = {"type": "chat.event", "payload": {"event": event, "room_id": room_id, **payload}}
    transaction.on_commit(lambda: _send(room_id, message))


def kick(room_id, *, user_id=None, code=CLOSE_CODE_REMOVED):
    message = {"type": "chat.kick", "user_id": str(user_id) if user_id else None, "code": code}
    transaction.on_commit(lambda: _send(room_id, message))


def broadcast_message(room_id, message):
    """Send a saved message to every socket in the room (as ``chat.message``)."""
    payload = {"type": "chat.message", "message": message}
    transaction.on_commit(lambda: _send(room_id, payload))
