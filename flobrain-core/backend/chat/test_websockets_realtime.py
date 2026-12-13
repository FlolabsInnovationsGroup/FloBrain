"""
Real-time behaviour of /ws/chat/<room_id>/ with several connected clients:
delivery between members, membership changes over REST reaching open
sockets, and the consumer's input hardening.
"""
from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.test import TransactionTestCase, override_settings

from flobrain.asgi import application
from users.jwt_utils import make_access_token, make_refresh_token

from .events import CLOSE_CODE_REMOVED, CLOSE_CODE_ROOM_DELETED
from .models import ChatRoom, ChatRoomMember, Message
from .test_support import client_for, fresh_channel_layer, make_room, make_user

HEADERS = [(b"host", b"localhost"), (b"origin", b"http://localhost")]
TIMEOUT = 3


def run(coro_fn):
    """Run an async test body synchronously."""
    return async_to_sync(coro_fn)()


class RealtimeChatTests(TransactionTestCase):

    def setUp(self):
        fresh_channel_layer()
        self.alice = make_user("Alice")  # admin
        self.bob = make_user("Bob")
        self.carol = make_user("Carol")  # not a member initially
        self.room = make_room(self.alice, self.bob, title="Realtime")
        self._open = []

    def communicator(self, user=None, token=None, room=None):
        room = room or self.room
        token = token or (make_access_token(str(user.id)) if user else None)
        path = f"/ws/chat/{room.id}/"
        if token:
            path += f"?token={token}"
        comm = WebsocketCommunicator(application, path, headers=HEADERS)
        self._open.append(comm)
        return comm

    async def connect(self, user, room=None):
        comm = self.communicator(user, room=room)
        connected, code = await comm.connect(timeout=TIMEOUT)
        self.assertTrue(connected, f"{user.username} could not connect: {code}")
        return comm

    async def close_all(self):
        for comm in self._open:
            try:
                await comm.disconnect()
            except Exception:
                pass

    async def expect_closed(self, comm, code):
        output = await comm.receive_output(timeout=TIMEOUT)
        self.assertEqual(output["type"], "websocket.close")
        self.assertEqual(output.get("code"), code)

    async def rest(self, user, method, url, body=None):
        def call():
            client = client_for(user)
            return getattr(client, method)(url, body, format="json") if body is not None \
                else getattr(client, method)(url)
        return await database_sync_to_async(call)()

    # --- delivery -----------------------------------------------------------

    def test_message_from_a_reaches_b_in_real_time(self):
        async def body():
            try:
                a = await self.connect(self.alice)
                b = await self.connect(self.bob)
                await a.send_json_to({"content": "Hello Bob!"})
                got_b = await b.receive_json_from(timeout=TIMEOUT)
                got_a = await a.receive_json_from(timeout=TIMEOUT)
                for got in (got_a, got_b):
                    self.assertEqual(got["event"], "message.created")
                    self.assertEqual(got["content"], "Hello Bob!")
                    self.assertEqual(got["sender_id"], str(self.alice.id))
                    for key in ("id", "sender_name", "sender_type", "created_at"):
                        self.assertIn(key, got)

                await b.send_json_to({"content": "Hi Alice"})
                self.assertEqual((await a.receive_json_from(timeout=TIMEOUT))["content"], "Hi Alice")
                self.assertEqual((await b.receive_json_from(timeout=TIMEOUT))["content"], "Hi Alice")
            finally:
                await self.close_all()
        run(body)
        self.assertEqual(Message.objects.filter(room=self.room).count(), 2)

    def test_messages_do_not_leak_across_rooms(self):
        other = make_room(self.carol, title="Other")

        async def body():
            try:
                a = await self.connect(self.alice)
                c = await self.connect(self.carol, room=other)
                await a.send_json_to({"content": "room one only"})
                await a.receive_json_from(timeout=TIMEOUT)
                self.assertTrue(await c.receive_nothing(timeout=0.5))
            finally:
                await self.close_all()
        run(body)

    def test_new_message_bumps_room_updated_at(self):
        before = ChatRoom.objects.get(pk=self.room.pk).updated_at

        async def body():
            try:
                a = await self.connect(self.alice)
                await a.send_json_to({"content": "bump"})
                await a.receive_json_from(timeout=TIMEOUT)
            finally:
                await self.close_all()
        run(body)
        self.assertGreater(ChatRoom.objects.get(pk=self.room.pk).updated_at, before)

    # --- auth -----------------------------------------------------------------

    def test_refresh_token_is_rejected(self):
        async def body():
            comm = self.communicator(token=make_refresh_token(str(self.alice.id)))
            connected, code = await comm.connect(timeout=TIMEOUT)
            self.assertFalse(connected)
            self.assertEqual(code, 4401)
        run(body)

    def test_garbage_token_is_rejected(self):
        async def body():
            comm = self.communicator(token="not.a.jwt")
            connected, code = await comm.connect(timeout=TIMEOUT)
            self.assertFalse(connected)
            self.assertEqual(code, 4401)
        run(body)

    def test_outsider_is_rejected_with_4403(self):
        async def body():
            comm = self.communicator(self.carol)
            connected, code = await comm.connect(timeout=TIMEOUT)
            self.assertFalse(connected)
            self.assertEqual(code, 4403)
        run(body)

    # --- membership changes over REST reach open sockets ------------------------

    def test_added_member_can_connect_and_others_are_notified(self):
        async def body():
            try:
                a = await self.connect(self.alice)
                response = await self.rest(
                    self.alice, "post", f"/api/chat/rooms/{self.room.id}/members/",
                    {"user_ids": [str(self.carol.id)]},
                )
                self.assertEqual(response.status_code, 200)
                event = await a.receive_json_from(timeout=TIMEOUT)
                self.assertEqual(event["event"], "member.added")
                self.assertEqual(event["member"]["user_id"], str(self.carol.id))

                c = await self.connect(self.carol)
                await c.send_json_to({"content": "I'm in"})
                self.assertEqual((await a.receive_json_from(timeout=TIMEOUT))["content"], "I'm in")
            finally:
                await self.close_all()
        run(body)

    def test_removed_member_socket_is_closed_and_cannot_reconnect(self):
        async def body():
            try:
                a = await self.connect(self.alice)
                b = await self.connect(self.bob)
                response = await self.rest(
                    self.alice, "delete", f"/api/chat/rooms/{self.room.id}/members/{self.bob.id}/"
                )
                self.assertEqual(response.status_code, 204)

                event = await a.receive_json_from(timeout=TIMEOUT)
                self.assertEqual(event["event"], "member.removed")
                self.assertEqual(event["member"]["user_id"], str(self.bob.id))

                # Bob also sees the removal event, then his socket closes.
                self.assertEqual((await b.receive_json_from(timeout=TIMEOUT))["event"], "member.removed")
                await self.expect_closed(b, CLOSE_CODE_REMOVED)

                # Alice's socket stays open.
                await a.send_json_to({"content": "still here"})
                self.assertEqual((await a.receive_json_from(timeout=TIMEOUT))["content"], "still here")

                again = self.communicator(self.bob)
                connected, code = await again.connect(timeout=TIMEOUT)
                self.assertFalse(connected)
                self.assertEqual(code, 4403)
            finally:
                await self.close_all()
        run(body)

    def test_member_removed_without_broadcast_cannot_send(self):
        """Membership is rechecked on every message, not just at connect."""
        async def body():
            try:
                b = await self.connect(self.bob)
                await database_sync_to_async(
                    ChatRoomMember.objects.filter(room=self.room, user=self.bob).delete
                )()
                await b.send_json_to({"content": "sneaky"})
                await self.expect_closed(b, CLOSE_CODE_REMOVED)
            finally:
                await self.close_all()
        run(body)
        self.assertFalse(Message.objects.filter(content="sneaky").exists())

    def test_room_deleted_closes_all_sockets(self):
        async def body():
            try:
                a = await self.connect(self.alice)
                b = await self.connect(self.bob)
                response = await self.rest(self.alice, "delete", f"/api/chat/rooms/{self.room.id}/")
                self.assertEqual(response.status_code, 204)
                for comm in (a, b):
                    self.assertEqual((await comm.receive_json_from(timeout=TIMEOUT))["event"], "room.deleted")
                    await self.expect_closed(comm, CLOSE_CODE_ROOM_DELETED)
            finally:
                await self.close_all()
        run(body)

    def test_rename_is_broadcast(self):
        async def body():
            try:
                b = await self.connect(self.bob)
                await self.rest(
                    self.alice, "patch", f"/api/chat/rooms/{self.room.id}/", {"title": "<i>Renamed</i>"}
                )
                event = await b.receive_json_from(timeout=TIMEOUT)
                self.assertEqual(event, {"event": "room.updated", "room_id": self.room.id, "title": "Renamed"})
            finally:
                await self.close_all()
        run(body)

    # --- input hardening -----------------------------------------------------------

    def test_html_is_stripped_from_messages(self):
        async def body():
            try:
                a = await self.connect(self.alice)
                await a.send_json_to({"content": "<img src=x onerror=alert(1)>hi <script>steal()</script>there"})
                got = await a.receive_json_from(timeout=TIMEOUT)
                self.assertEqual(got["content"], "hi there")
            finally:
                await self.close_all()
        run(body)
        self.assertTrue(Message.objects.filter(content="hi there").exists())

    def test_empty_and_markup_only_messages_are_rejected(self):
        async def body():
            try:
                a = await self.connect(self.alice)
                for content in ("", "   ", "<script>x()</script>", "<b></b>"):
                    await a.send_json_to({"content": content})
                    got = await a.receive_json_from(timeout=TIMEOUT)
                    self.assertEqual(got["event"], "error")
            finally:
                await self.close_all()
        run(body)
        self.assertFalse(Message.objects.exists())

    def test_bad_frames_are_rejected_without_closing(self):
        async def body():
            try:
                a = await self.connect(self.alice)
                await a.send_to(text_data="not json")
                self.assertEqual((await a.receive_json_from(timeout=TIMEOUT))["event"], "error")
                await a.send_to(bytes_data=b"\x00\x01")
                self.assertEqual((await a.receive_json_from(timeout=TIMEOUT))["event"], "error")
                await a.send_json_to(["a", "list"])
                self.assertEqual((await a.receive_json_from(timeout=TIMEOUT))["event"], "error")
                await a.send_json_to({"content": 42})
                self.assertEqual((await a.receive_json_from(timeout=TIMEOUT))["event"], "error")
                # Still usable afterwards.
                await a.send_json_to({"content": "ok"})
                self.assertEqual((await a.receive_json_from(timeout=TIMEOUT))["content"], "ok")
            finally:
                await self.close_all()
        run(body)

    @override_settings(CHAT_MESSAGE_MAX_LENGTH=20)
    def test_oversized_messages_are_rejected(self):
        async def body():
            try:
                a = await self.connect(self.alice)
                await a.send_json_to({"content": "x" * 21})
                got = await a.receive_json_from(timeout=TIMEOUT)
                self.assertEqual(got["event"], "error")
                await a.send_to(text_data='{"content": "' + "y" * 10000 + '"}')
                got = await a.receive_json_from(timeout=TIMEOUT)
                self.assertEqual(got["event"], "error")
                self.assertIn("too large", got["error"])
            finally:
                await self.close_all()
        run(body)
        self.assertFalse(Message.objects.exists())

    @override_settings(CHAT_RATE_LIMIT_MESSAGES=3, CHAT_RATE_LIMIT_WINDOW_SECONDS=60)
    def test_rate_limit(self):
        async def body():
            try:
                a = await self.connect(self.alice)
                for i in range(3):
                    await a.send_json_to({"content": f"m{i}"})
                    self.assertEqual((await a.receive_json_from(timeout=TIMEOUT))["event"], "message.created")
                await a.send_json_to({"content": "one too many"})
                got = await a.receive_json_from(timeout=TIMEOUT)
                self.assertEqual(got["event"], "error")
                self.assertIn("too fast", got["error"])
            finally:
                await self.close_all()
        run(body)
        self.assertEqual(Message.objects.count(), 3)
