import json
import logging
import re
import time
from collections import deque
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.conf import settings
from django.utils import timezone

from flobrain.sanitize import clean_text
from users.jwt_utils import decode_token
from users.models import User

from .events import CLOSE_CODE_REMOVED, room_group_name
from .models import ChatRoom, ChatRoomMember, Message
from .tasks import generate_flobrain_response


logger = logging.getLogger(__name__)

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

    Client -> server frames: ``{"content": "..."}``.

    Server -> client frames:
        - ``{"event": "message.created", id, sender_id, sender_name,
          sender_type, content, created_at}``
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

        # Join the room's channel group.
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name,
        )

        await self.accept()

    async def disconnect(self, close_code):
        if getattr(self, "room_group_name", None) and self.user_id:
            await self.channel_layer.group_discard(
                self.room_group_name,
                self.channel_name,
            )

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

        message_content = content.get("content")

        if not isinstance(message_content, str):
            await self._send_error("Message content must be a string")
            return

        message_content = clean_text(message_content)

        if not message_content:
            await self._send_error("Message content cannot be empty")
            return

        if len(message_content) > settings.CHAT_MESSAGE_MAX_LENGTH:
            await self._send_error(
                f"Message is longer than {settings.CHAT_MESSAGE_MAX_LENGTH} characters"
            )
            return

        if self._rate_limited():
            await self._send_error("You are sending messages too fast. Slow down.")
            return

        # Membership can change while the socket is open; check every time.
        message_data = await self.create_message(
            self.room_id,
            self.user_id,
            message_content,
        )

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
        await self.send_json(event["payload"])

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
    def create_message(self, room_id, user_id, content):
        """
        Save a user message and return JSON-serializable message data,
        or None if the user is no longer a member of the room.
        """

        member = (
            ChatRoomMember.objects.select_related("user")
            .filter(room_id=room_id, user_id=user_id)
            .first()
        )
        if member is None:
            return None
        user = member.user

        message = Message.objects.create(
            room_id=room_id,
            sender=user,
            sender_type=Message.SENDER_USER,
            content=content,
        )
        # Keep room lists sorted by latest activity.
        ChatRoom.objects.filter(pk=room_id).update(updated_at=timezone.now())

        sender_name = (
            getattr(user, "full_name", None)
            or user.username
            or user.email
        )

        return {
            "event": "message.created",
            "id": message.id,
            "sender_id": str(user.id),
            "sender_name": sender_name,
            "sender_type": message.sender_type,
            "content": message.content,
            "created_at": message.created_at.isoformat(),
        }
