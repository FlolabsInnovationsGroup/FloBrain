import asyncio
import json
import logging
import re
import time
from collections import deque
from urllib.parse import parse_qs

from asgiref.sync import sync_to_async
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.conf import settings

from users.jwt_utils import decode_token
from users.models import User

from . import presence, typing_status
from .events import CLOSE_CODE_REMOVED, room_group_name
from .messaging import MessageRejected, NotAMember, clean_message_input, create_user_message
from .models import ChatRoomMember
from .serializers import display_name
from .tasks import generate_flobrain_response


logger = logging.getLogger(__name__)

# Upper bound for presence work in connect/disconnect.
PRESENCE_STEP_SECONDS = 0.5

CLOSE_CODE_UNAUTHENTICATED = 4401
# Raw frame cap: the content limit plus room for JSON framing and escapes.
_FRAME_OVERHEAD_BYTES = 1024


class ChatRoomConsumer(AsyncJsonWebsocketConsumer):
    """
    Handles real-time messaging inside a chat room.

    Authentication:
        Uses the existing FloBrain JWT access token.

    WebSocket URL:
        /ws/chat/<room_id>/?token=<access_token>


    Client -> server frames:
        - ``{"content": "text", "attachment_ids": [1, 2]}`` send a message;
          ids come from ``POST /api/chat/rooms/<id>/attachments/`` and
          content may be empty when attachments are given
        - ``{"type": "ping"}`` keep presence alive (send right after
          connecting, then every ~30 s); answered with ``{"event": "pong"}``.
          Only sockets that have pinged receive ``presence.updated``.
        - ``{"type": "typing"}`` / ``{"type": "typing", "active": false}``
          the user started / stopped typing. Not stored, not answered and
          not counted against the message rate limit; relayed to the other
          sockets in the room at most once per TYPING_THROTTLE_SECONDS.

    Server -> client frames:
        - ``{"event": "presence.updated", room_id, user_id, online}``
        - ``{"event": "typing", room_id, user_id, name, active}`` (never
          sent back to the typist's own sockets; clients should expire it
          after a few seconds without a new one)
        - ``{"event": "message.created", id, sender_id, sender_name,
          sender_type, content, attachments, created_at}``
        - room events from the REST API (``member.added``,
          ``member.removed``, ``member.promoted``, ``room.updated``,
          ``room.deleted``, ``resource.added``, ``resource.removed``)
        - ``{"event": "error", "error": "..."}`` for rejected frames.

    Close codes: 4401 bad/missing token, 4403 not (or no longer) a member,
    4404 room deleted.
    """

    async def connect(self):
        self.room_id = self.scope["url_route"]["kwargs"]["room_id"]
        self.room_group_name = room_group_name(self.room_id)
        self.user_id = None
        self.presence_aware = False
        self._sent_at = deque()

        # Read the JWT access token from the query string.
        query_string = self.scope["query_string"].decode(errors="replace")
        query_params = parse_qs(query_string)
        token = query_params.get("token", [None])[0]

        if not token:
            await self.close(code=CLOSE_CODE_UNAUTHENTICATED)
            return

        # Validate the existing FloBrain JWT.
        payload = decode_token(token)

        if not payload or payload.get("type") != "access":
            await self.close(code=CLOSE_CODE_UNAUTHENTICATED)
            return

        user_id = payload.get("sub")

        if not user_id:
            await self.close(code=CLOSE_CODE_UNAUTHENTICATED)
            return

        # Verify that the user exists and belongs to this room.
        user = await self.get_room_member(user_id)

        if not user:
            await self.close(code=CLOSE_CODE_REMOVED)
            return

        self.user_id = str(user.id)
        self.user_name = display_name(user)

        # Join the room's channel group.
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name,
        )

        await self.accept()
        await self._presence_update(presence.connected, online=True)

    async def disconnect(self, close_code):
        if getattr(self, "room_group_name", None) and self.user_id:
            await self.channel_layer.group_discard(
                self.room_group_name,
                self.channel_name,
            )
            # Still online if another tab or room socket is open.
            await self._presence_update(presence.disconnected)

    async def _presence_update(self, change, online=None):
        """Record a presence change and tell the room, as best effort.

        Presence only touches the cache (no database), so it runs in a
        worker thread without waiting for the thread-sensitive executor,
        and the whole step is capped: a slow cache or channel layer must
        never delay connect/disconnect (Channels gives a closing consumer
        about a second before it cancels it, and a cancelled consumer can
        leave the Redis layer's receive lock in a broken state).
        """
        try:
            async with asyncio.timeout(PRESENCE_STEP_SECONDS):
                result = await sync_to_async(change, thread_sensitive=False)(self.user_id)
                await self._broadcast_presence(result if online is None else online)
        except Exception:  # timeouts and outages: presence is not critical
            logger.warning("Presence update skipped for room %s", getattr(self, "room_id", "?"), exc_info=True)

    async def _broadcast_presence(self, online):
        try:
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    "type": "chat.event",
                    "payload": {
                        "event": "presence.updated",
                        "room_id": int(self.room_id),
                        "user_id": self.user_id,
                        "online": online,
                    },
                },
            )
        except Exception:  # pragma: no cover - channel layer outage
            logger.exception("Presence broadcast failed for room %s", self.room_id)

    async def _typing(self, active):
        """Relay a typing start/stop to the room, throttled per user and room.

        Best effort like presence: a slow cache or channel layer only drops
        the indicator, it never delays the socket.
        """
        try:
            async with asyncio.timeout(PRESENCE_STEP_SECONDS):
                allowed = await sync_to_async(typing_status.should_broadcast, thread_sensitive=False)(
                    self.room_id, self.user_id, active
                )
                if not allowed:
                    return
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        "type": "chat.event",
                        "payload": {
                            "event": "typing",
                            "room_id": int(self.room_id),
                            "user_id": self.user_id,
                            "name": self.user_name,
                            "active": active,
                        },
                    },
                )
        except Exception:  # timeouts and outages: typing is not critical
            logger.warning("Typing update skipped for room %s", self.room_id, exc_info=True)

    async def receive(self, text_data=None, bytes_data=None, **kwargs):
        """Reject binary, oversized and non-JSON frames before parsing."""
        if text_data is None:
            await self._send_error("Only JSON text frames are accepted")
            return

        max_bytes = settings.CHAT_MESSAGE_MAX_LENGTH * 6 + _FRAME_OVERHEAD_BYTES
        if len(text_data.encode("utf-8", errors="replace")) > max_bytes:
            await self._send_error("Message is too large")
            return

        try:
            content = json.loads(text_data)
        except (ValueError, TypeError):
            await self._send_error("Invalid message format")
            return

        await self.receive_json(content, **kwargs)

    async def receive_json(self, content, **kwargs):
        """
        Receive a message from a connected user, save it to the database,
        and broadcast it to every socket in the room.
        """

        if not isinstance(content, dict):
            await self._send_error("Invalid message format")
            return

        if content.get("type") == "ping":
            self.presence_aware = True
            await sync_to_async(presence.heartbeat, thread_sensitive=False)(self.user_id)
            await self.send_json({"event": "pong"})
            return

        if content.get("type") == "typing":
            await self._typing(content.get("active", True) is not False)
            return

        try:
            message_content, attachment_ids = clean_message_input(
                content.get("content"), content.get("attachment_ids")
            )
        except MessageRejected as exc:
            await self._send_error(str(exc))
            return

        if self._rate_limited():
            await self._send_error("You are sending messages too fast. Slow down.")
            return

        # Membership can change while the socket is open; check every time.
        try:
            message_data = await self.create_message(
                self.room_id,
                self.user_id,
                message_content,
                attachment_ids,
            )
        except MessageRejected as exc:
            await self._send_error(str(exc))
            return

        if message_data is None:
            await self.close(code=CLOSE_CODE_REMOVED)
            return

        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "chat.message",
                "message": message_data,
            },
        )

        # Trigger FloBrain when explicitly mentioned.
        if re.search(
            r"(?<!\w)@flobrain\b",
            message_content,
            re.IGNORECASE,
        ):
            try:
                generate_flobrain_response.delay(
                    self.room_id,
                    self.user_id,
                )
            except Exception:
                logger.exception(
                    "Failed to queue FloBrain response for room %s",
                    self.room_id,
                )

                await self._send_error("FloBrain could not be reached right now.")

    # --- group handlers -------------------------------------------------

    async def chat_message(self, event):
        """Forward a new message (from a user or the FloBrain bot)."""
        message = dict(event["message"])
        message.setdefault("event", "message.created")
        await self.send_json(message)

    async def chat_event(self, event):
        """Forward a room event published by the REST API."""
        payload = event["payload"]
        # Presence is opt-in: only sockets that have pinged get it, so
        # clients that don't track presence never see these frames.
        if payload.get("event") == "presence.updated":
            if not self.presence_aware:
                return
            # A client knows its own state; with a real (Redis) layer our
            # own connect broadcast can arrive after the first ping.
            if payload.get("user_id") == self.user_id:
                return
        # Never echo someone's typing back to their own sockets.
        if payload.get("event") == "typing" and payload.get("user_id") == self.user_id:
            return
        await self.send_json(payload)

    async def chat_kick(self, event):
        """Close this socket if it's targeted (or if the whole room is)."""
        target = event.get("user_id")
        if target is None or target == self.user_id:
            await self.close(code=event.get("code") or CLOSE_CODE_REMOVED)

    # --- helpers ----------------------------------------------------------

    async def _send_error(self, message):
        # "error" is kept for clients written against the original consumer.
        await self.send_json({"event": "error", "error": message})

    def _rate_limited(self):
        now = time.monotonic()
        window = settings.CHAT_RATE_LIMIT_WINDOW_SECONDS
        while self._sent_at and now - self._sent_at[0] >= window:
            self._sent_at.popleft()
        if len(self._sent_at) >= settings.CHAT_RATE_LIMIT_MESSAGES:
            return True
        self._sent_at.append(now)
        return False

    @database_sync_to_async
    def get_room_member(self, user_id):
        """
        Check whether the user exists and is a member of the room.
        """

        try:
            user = User.objects.get(id=user_id)
        except (User.DoesNotExist, ValueError, TypeError, Exception):
            return None

        is_member = ChatRoomMember.objects.filter(
            room_id=self.room_id,
            user=user,
        ).exists()

        return user if is_member else None

    @database_sync_to_async
    def create_message(self, room_id, user_id, content, attachment_ids=None):
        """
        Save a user message (claiming its attachments) and return the
        ``message.created`` payload, or None if the user is no longer a
        member of the room. Raises MessageRejected for bad attachment ids.
        """
        try:
            return create_user_message(room_id, user_id, content, attachment_ids or [])
        except NotAMember:
            return None
