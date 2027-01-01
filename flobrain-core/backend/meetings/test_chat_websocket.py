from datetime import date, datetime, time, timezone

from channels.testing import WebsocketCommunicator
from channels.db import database_sync_to_async
from django.test import TransactionTestCase

from channels.layers import get_channel_layer

from calendar_app.models import CalendarEvent, MeetingAttendee
from chat.events import room_group_name
from chat.models import ChatRoom, ChatRoomMember
from flobrain.asgi import application
from users.jwt_utils import make_access_token
from users.models import User

from chat.test_support import fresh_channel_layer, make_user


HEADERS = [
    (b"host", b"localhost"),
    (b"origin", b"http://localhost"),
]

TIMEOUT = 3


class MeetingChatWebSocketTests(TransactionTestCase):

    def setUp(self):
        fresh_channel_layer()

        self.host = make_user("meeting_host")
        self.invitee = make_user("meeting_invitee")
        self.other_invitee = make_user("meeting_other")
        self.outsider = make_user("meeting_outsider")

        self.event = CalendarEvent.objects.create(
            title="WebSocket Meeting",
            event_type="meeting",
            date=date(2026, 12, 30),
            start_time=time(10, 0),
            end_time=time(11, 0),
            timezone="UTC",
            owner=self.host,
        )

        MeetingAttendee.objects.create(
            event=self.event,
            user=self.invitee,
        )
        MeetingAttendee.objects.create(
            event=self.event,
            user=self.other_invitee,
        )

        self.occurrence_start = datetime(
            2026, 12, 30, 10, 0,
            tzinfo=timezone.utc,
        )

        self.room = ChatRoom.objects.create(
            title="WebSocket Meeting",
            kind=ChatRoom.KIND_GROUP,
            created_by=self.host,
            meeting_event=self.event,
            occurrence_start=self.occurrence_start,
        )

        ChatRoomMember.objects.bulk_create([
            ChatRoomMember(
                room=self.room,
                user=self.host,
                role=ChatRoomMember.ROLE_ADMIN,
            ),
            ChatRoomMember(
                room=self.room,
                user=self.invitee,
            ),
            ChatRoomMember(
                room=self.room,
                user=self.other_invitee,
            ),
            # Deliberately add an unauthorized room member.
            ChatRoomMember(
                room=self.room,
                user=self.outsider,
            ),
        ])

        self.connections = []

    def communicator(self, user):
        token = make_access_token(str(user.id))
        path = f"/ws/chat/{self.room.id}/?token={token}"

        communicator = WebsocketCommunicator(
            application,
            path,
            headers=HEADERS,
        )

        self.connections.append(communicator)
        return communicator

    async def connect(self, user):
        communicator = self.communicator(user)

        connected, code = await communicator.connect(timeout=TIMEOUT)

        self.assertTrue(
            connected,
            f"{user.username} could not connect: {code}",
        )

        return communicator

    async def close_all(self):
        for connection in self.connections:
            try:
                await connection.disconnect()
            except Exception:
                pass

    def test_group_message_reaches_all_meeting_participants(self):

        async def body():
            try:
                host = await self.connect(self.host)
                invitee = await self.connect(self.invitee)
                other = await self.connect(self.other_invitee)

                message = {
                    "event": "message.created",
                    "meeting_chat": True,
                    "channel": "group",
                    "sender_id": str(self.host.id),
                    "recipient_id": None,
                    "content": "Hello everyone!",
                }

                await get_channel_layer().group_send(
                    room_group_name(self.room.id),
                    {
                        "type": "chat.message",
                        "message": message,
                    },
                )

                for connection in (host, invitee, other):
                    received = await connection.receive_json_from(
                        timeout=TIMEOUT
                    )

                    self.assertEqual(
                        received["content"],
                        "Hello everyone!",
                    )

            finally:
                await self.close_all()

        from asgiref.sync import async_to_sync
        async_to_sync(body)()

    def test_personal_message_reaches_only_sender_and_recipient(self):

        async def body():
            try:
                host = await self.connect(self.host)
                invitee = await self.connect(self.invitee)
                other = await self.connect(self.other_invitee)

                message = {
                    "event": "message.created",
                    "meeting_chat": True,
                    "channel": "personal",
                    "sender_id": str(self.host.id),
                    "recipient_id": str(self.invitee.id),
                    "content": "Private discussion",
                }

                await get_channel_layer().group_send(
                    room_group_name(self.room.id),
                    {
                        "type": "chat.message",
                        "message": message,
                    },
                )

                host_message = await host.receive_json_from(
                    timeout=TIMEOUT
                )
                invitee_message = await invitee.receive_json_from(
                    timeout=TIMEOUT
                )

                self.assertEqual(
                    host_message["content"],
                    "Private discussion",
                )
                self.assertEqual(
                    invitee_message["content"],
                    "Private discussion",
                )

                self.assertTrue(
                    await other.receive_nothing(timeout=0.3),
                    "Personal message leaked to another participant",
                )

            finally:
                await self.close_all()

        from asgiref.sync import async_to_sync
        async_to_sync(body)()

    def test_non_invited_room_member_cannot_connect(self):

        async def body():
            communicator = self.communicator(self.outsider)

            connected, code = await communicator.connect(
                timeout=TIMEOUT
            )

            self.assertFalse(connected)
            self.assertEqual(code, 4403)

        from asgiref.sync import async_to_sync
        async_to_sync(body)()


    def test_group_message_from_api_reaches_connected_participants(self):
        async def body():
            try:
                host = await self.connect(self.host)
                invitee = await self.connect(self.invitee)

                def send_message():
                    from rest_framework.test import APIClient

                    client = APIClient()
                    client.credentials(
                        HTTP_AUTHORIZATION=(
                            f"Bearer {make_access_token(str(self.host.id))}"
                        )
                    )
                    return client.post(
                        f"/api/meetings/{self.event.id}/chat/",
                        {
                            "occurrence_start": self.occurrence_start.isoformat(),
                            "channel": "group",
                            "text": "Live group message",
                        },
                        format="json",
                    )

                response = await database_sync_to_async(send_message)()
                self.assertEqual(response.status_code, 201, response.content)

                for connection in (host, invitee):
                    message = await connection.receive_json_from(timeout=TIMEOUT)
                    self.assertEqual(message["text"], "Live group message")

            finally:
                await self.close_all()

        from asgiref.sync import async_to_sync
        async_to_sync(body)()

    def test_personal_message_from_api_reaches_only_two_participants(self):
        async def body():
            try:
                host = await self.connect(self.host)
                invitee = await self.connect(self.invitee)
                other = await self.connect(self.other_invitee)

                def send_message():
                    from rest_framework.test import APIClient

                    client = APIClient()
                    client.credentials(
                        HTTP_AUTHORIZATION=(
                            f"Bearer {make_access_token(str(self.host.id))}"
                        )
                    )
                    return client.post(
                        f"/api/meetings/{self.event.id}/chat/",
                        {
                            "occurrence_start": self.occurrence_start.isoformat(),
                            "channel": "personal",
                            "text": "Live private message",
                            "to_user_id": str(self.invitee.id),
                        },
                        format="json",
                    )

                response = await database_sync_to_async(send_message)()
                self.assertEqual(response.status_code, 201, response.content)

                for connection in (host, invitee):
                    message = await connection.receive_json_from(timeout=TIMEOUT)
                    self.assertEqual(message["text"], "Live private message")

                self.assertTrue(
                    await other.receive_nothing(timeout=0.5),
                    "Personal message leaked to another participant",
                )

            finally:
                await self.close_all()

        from asgiref.sync import async_to_sync
        async_to_sync(body)()
