"""WebSocket for one meeting occurrence's waiting room.

Clients connect to ``/ws/meetings/<meeting_id>/waiting-room/?token=<jwt>&at=<occurrence_start>``.
The page still loads the snapshot with GET; this socket only forwards updates
made by POST/DELETE waiting-room calls.
"""
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from users.auth_security import user_for_token

from . import waiting
from .views import _match_occurrence, _parse_occurrence, _visible_meeting

CLOSE_CODE_UNAUTHENTICATED = 4401
CLOSE_CODE_NOT_ALLOWED = 4403


class WaitingRoomConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.meeting_id = self.scope["url_route"]["kwargs"]["meeting_id"]
        self.user_id = None
        self.group_name = None

        query = parse_qs(self.scope["query_string"].decode(errors="replace"))
        token = query.get("token", [None])[0]
        if not token:
            await self.close(code=CLOSE_CODE_UNAUTHENTICATED)
            return

        token_user, _payload = await database_sync_to_async(user_for_token)(
            token,
            "access",
        )
        if token_user is None:
            await self.close(code=CLOSE_CODE_UNAUTHENTICATED)
            return

        at_raw = query.get("at", [None])[0]
        occurrence_start = await database_sync_to_async(_resolve_occurrence)(
            token_user,
            self.meeting_id,
            at_raw,
        )
        if occurrence_start is None:
            await self.close(code=CLOSE_CODE_NOT_ALLOWED)
            return

        self.user_id = str(token_user.id)
        self.group_name = waiting.group_name(
            self.meeting_id,
            occurrence_start,
        )

        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name,
        )
        await self.accept()

    async def disconnect(self, close_code):
        if self.group_name:
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name,
            )

    async def receive_json(self, content, **kwargs):
        if isinstance(content, dict) and content.get("type") == "ping":
            await self.send_json({"event": "pong"})

    async def meeting_waiting_room(self, event):
        payload = dict(event["payload"])
        payload["participants"] = waiting.participants_for_user(
            payload.get("participants", []),
            self.user_id,
        )
        await self.send_json(payload)


def _resolve_occurrence(user, meeting_id, at_raw):
    event = _visible_meeting(meeting_id, user)
    if not event:
        return None

    at = _parse_occurrence(at_raw)
    if not at:
        return None

    try:
        match = _match_occurrence(event, at)
    except Exception:
        return None

    return match[0] if match else None
