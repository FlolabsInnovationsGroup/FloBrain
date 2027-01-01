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

from users.auth_security import user_for_token
from users.models import User

from . import presence, typing_status
from .events import CLOSE_CODE_REMOVED, room_group_name
from .meeting_access import can_access_meeting_chat_room
from .messaging import (
    MessageRejected,
    NotAMember,
    clean_message_input,
    create_user_message,
)
from .models import ChatRoom, ChatRoomMember
from .serializers import display_name
from .tasks import generate_flobrain_response


logger = logging.getLogger(__name__)

PRESENCE_STEP_SECONDS = 0.5

CLOSE_CODE_UNAUTHENTICATED = 4401
_FRAME_OVERHEAD_BYTES = 1024
MEETING_MESSAGE_MAX_LENGTH = 2000


class ChatRoomConsumer(AsyncJsonWebsocketConsumer):
    """
    Handles real-time messaging inside a chat room.

    Authentication:
        Uses the existing FloBrain JWT access token.

    WebSocket URL:
        /ws/chat/<room_id>/?token=<access_token>

    Meeting rooms:
        - Access is limited to the meeting host and non-declined invitees.
        - Group messages are delivered to all room participants.
        - Personal messages are delivered only to sender and recipient.
        - Meeting messages are limited to 2,000 characters.
    """

    async def connect(self):
        self.room_id = self.scope["url_route"]["kwargs"]["room_id"]
        self.room_group_name = room_group_name(self.room_id)

        self.user_id = None
        self.presence_aware = False
        self._sent_at = deque()

        query_string = self.scope["query_string"].decode(
            errors="replace"
        )
        query_params = parse_qs(query_string)

        token = query_params.get("token", [None])[0]

        if not token:
            await self.close(code=CLOSE_CODE_UNAUTHENTICATED)
            return

        token_user, _payload = await database_sync_to_async(
            user_for_token
        )(token, "access")

        if token_user is None:
            await self.close(code=CLOSE_CODE_UNAUTHENTICATED)
            return

        user_id = str(token_user.id)

        user = await self.get_room_member(user_id)

        if not user:
            await self.close(code=CLOSE_CODE_REMOVED)
            return

        self.user_id = str(user.id)
        self.user_name = display_name(user)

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
            await self._presence_update(presence.disconnected)

    async def _presence_update(self, change, online=None):
        try:
            async with asyncio.timeout(PRESENCE_STEP_SECONDS):
                result = await sync_to_async(
                    change,
                    thread_sensitive=False,
                )(self.user_id)

                await self._broadcast_presence(
                    result if online is None else online
                )

        except Exception:
            logger.warning(
                "Presence update skipped for room %s",
                getattr(self, "room_id", "?"),
                exc_info=True,
            )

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
        except Exception:
            logger.exception(
                "Presence broadcast failed for room %s",
                self.room_id,
            )

    async def _typing(self, active):
        try:
            async with asyncio.timeout(PRESENCE_STEP_SECONDS):
                allowed = await sync_to_async(
                    typing_status.should_broadcast,
                    thread_sensitive=False,
                )(
                    self.room_id,
                    self.user_id,
                    active,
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

        except Exception:
            logger.warning(
                "Typing update skipped for room %s",
                self.room_id,
                exc_info=True,
            )

    async def receive(self, text_data=None, bytes_data=None, **kwargs):
        """Reject binary, oversized and non-JSON frames."""

        if text_data is None:
            await self._send_error(
                "Only JSON text frames are accepted"
            )
            return

        max_bytes = (
            settings.CHAT_MESSAGE_MAX_LENGTH * 6
            + _FRAME_OVERHEAD_BYTES
        )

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
        """Save and broadcast a message."""

        if not isinstance(content, dict):
            await self._send_error("Invalid message format")
            return

        if content.get("type") == "ping":
            self.presence_aware = True

            await sync_to_async(
                presence.heartbeat,
                thread_sensitive=False,
            )(self.user_id)

            await self.send_json({"event": "pong"})
            return

        if content.get("type") == "typing":
            await self._typing(
                content.get("active", True) is not False
            )
            return

        try:
            message_content, attachment_ids = clean_message_input(
                content.get("content"),
                content.get("attachment_ids"),
            )
        except MessageRejected as exc:
            await self._send_error(str(exc))
            return

        if self._rate_limited():
            await self._send_error(
                "You are sending messages too fast. Slow down."
            )
            return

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

        # Preserve existing @flobrain functionality for ordinary rooms.
        # Meeting chat should remain participant-to-participant chat.
        if not message_data.get("meeting_chat") and re.search(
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
                await self._send_error(
                    "FloBrain could not be reached right now."
                )

    # ---------------------------------------------------------
    # WebSocket group handlers
    # ---------------------------------------------------------

    async def chat_message(self, event):
        """Deliver messages only to users who are still authorized."""

        message = dict(event["message"])

        # Recheck meeting access before delivering any meeting message.
        if message.get("meeting_chat"):
            user = await self.get_room_member(self.user_id)

            if user is None:
                await self.close(code=CLOSE_CODE_REMOVED)
                return

        # Personal messages are visible only to sender and recipient.
        if (
            message.get("meeting_chat")
            and message.get("channel") == "personal"
        ):
            allowed_users = {
                str(message.get("sender_id")),
                str(message.get("recipient_id")),
            }

            if self.user_id not in allowed_users:
                return

        message.setdefault("event", "message.created")
        await self.send_json(message)

    async def chat_event(self, event):
        """Forward room events to connected clients."""

        payload = event["payload"]

        if payload.get("event") == "presence.updated":
            if not self.presence_aware:
                return

            if payload.get("user_id") == self.user_id:
                return

        if (
            payload.get("event") == "typing"
            and payload.get("user_id") == self.user_id
        ):
            return

        await self.send_json(payload)

    async def chat_kick(self, event):
        """Close targeted sockets when access is removed."""

        target = event.get("user_id")

        if target is None or target == self.user_id:
            await self.close(
                code=event.get("code") or CLOSE_CODE_REMOVED
            )

    # ---------------------------------------------------------
    # Helpers
    # ---------------------------------------------------------

    async def _send_error(self, message):
        await self.send_json(
            {
                "event": "error",
                "error": message,
            }
        )

    def _rate_limited(self):
        now = time.monotonic()
        window = settings.CHAT_RATE_LIMIT_WINDOW_SECONDS

        while (
            self._sent_at
            and now - self._sent_at[0] >= window
        ):
            self._sent_at.popleft()

        if len(self._sent_at) >= settings.CHAT_RATE_LIMIT_MESSAGES:
            return True

        self._sent_at.append(now)
        return False

    @database_sync_to_async
    def get_room_member(self, user_id):
        """Verify room membership and meeting invitation permissions."""

        try:
            user = User.objects.get(id=user_id)
        except (User.DoesNotExist, ValueError, TypeError):
            return None

        membership = (
            ChatRoomMember.objects
            .select_related("room", "room__meeting_event")
            .filter(
                room_id=self.room_id,
                user=user,
            )
            .first()
        )

        if membership is None:
            return None

        if not can_access_meeting_chat_room(
            membership.room,
            user,
        ):
            return None

        return user

    @database_sync_to_async
    def create_message(
        self,
        room_id,
        user_id,
        content,
        attachment_ids=None,
    ):
        """
        Save a message after rechecking membership and meeting access.

        For meeting rooms, WebSocket-created messages are group messages.
        Personal messages are sent through the meeting chat REST endpoint,
        which records the recipient and broadcasts selectively.
        """

        room = (
            ChatRoom.objects
            .select_related("meeting_event")
            .filter(pk=room_id)
            .first()
        )

        if room is None:
            return None

        try:
            user = User.objects.get(pk=user_id)
        except (User.DoesNotExist, ValueError, TypeError):
            return None

        if not can_access_meeting_chat_room(room, user):
            return None

        if (
            room.meeting_event_id
            and len(content) > MEETING_MESSAGE_MAX_LENGTH
        ):
            raise MessageRejected(
                "Meeting messages cannot exceed 2,000 characters"
            )

        try:
            message_data = create_user_message(
                room_id,
                user_id,
                content,
                attachment_ids or [],
            )
        except NotAMember:
            return None

        if message_data and room.meeting_event_id:
            message_data.update(
                {
                    "meeting_chat": True,
                    "channel": "group",
                    "recipient_id": None,
                    "text": message_data["content"],
                    "sent_at": message_data["created_at"],
                }
            )

        return message_data