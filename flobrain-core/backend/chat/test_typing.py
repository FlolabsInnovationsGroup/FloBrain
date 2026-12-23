"""Typing indicator frames on /ws/chat/<room_id>/."""
from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.core.cache import cache
from django.test import TransactionTestCase, override_settings

from flobrain.asgi import application
from users.jwt_utils import make_access_token

from . import typing_status
from .models import Message
from .test_support import close_quietly, fresh_channel_layer, make_room, make_user

HEADERS = [(b"host", b"localhost"), (b"origin", b"http://localhost")]
TIMEOUT = 3


class TypingIndicatorTests(TransactionTestCase):

    def setUp(self):
        fresh_channel_layer()
        cache.clear()
        self.alice = make_user("Alice")
        self.bob = make_user("Bob")
        self.carol = make_user("Carol")
        self.room = make_room(self.alice, self.bob, title="Typing")
        self.other_room = make_room(self.carol, title="Elsewhere")

    def tearDown(self):
        cache.clear()

    async def connect(self, user, room=None):
        room = room or self.room
        token = make_access_token(str(user.id))
        comm = WebsocketCommunicator(application, f"/ws/chat/{room.id}/?token={token}", headers=HEADERS)
        connected, code = await comm.connect(timeout=TIMEOUT)
        self.assertTrue(connected, f"{user.username} could not connect: {code}")
        return comm

    def run_async(self, body):
        async_to_sync(body)()

    def test_typing_reaches_others_but_not_sender(self):
        async def body():
            a = b = None
            try:
                a = await self.connect(self.alice)
                b = await self.connect(self.bob)
                await a.send_json_to({"type": "typing"})
                got = await b.receive_json_from(timeout=TIMEOUT)
                self.assertEqual(got, {
                    "event": "typing",
                    "room_id": self.room.id,
                    "user_id": str(self.alice.id),
                    "name": "Alice",
                    "active": True,
                })
                self.assertTrue(await a.receive_nothing(timeout=0.3))
            finally:
                await close_quietly(a, b)
        self.run_async(body)
        self.assertEqual(Message.objects.count(), 0)

    def test_stop_typing_is_relayed(self):
        async def body():
            a = b = None
            try:
                a = await self.connect(self.alice)
                b = await self.connect(self.bob)
                await a.send_json_to({"type": "typing"})
                self.assertTrue((await b.receive_json_from(timeout=TIMEOUT))["active"])
                await a.send_json_to({"type": "typing", "active": False})
                got = await b.receive_json_from(timeout=TIMEOUT)
                self.assertEqual(got["event"], "typing")
                self.assertIs(got["active"], False)
            finally:
                await close_quietly(a, b)
        self.run_async(body)

    def test_typing_is_throttled_per_user(self):
        async def body():
            a = b = None
            try:
                a = await self.connect(self.alice)
                b = await self.connect(self.bob)
                for _ in range(5):
                    await a.send_json_to({"type": "typing"})
                self.assertEqual((await b.receive_json_from(timeout=TIMEOUT))["event"], "typing")
                self.assertTrue(await b.receive_nothing(timeout=0.3))
                # Bob has his own window.
                await b.send_json_to({"type": "typing"})
                self.assertEqual((await a.receive_json_from(timeout=TIMEOUT))["user_id"], str(self.bob.id))
            finally:
                await close_quietly(a, b)
        self.run_async(body)

    def test_typing_resumes_after_throttle_window(self):
        cache.add(typing_status._key(self.room.id, str(self.alice.id), True), 1, 60)

        async def body():
            a = b = None
            try:
                a = await self.connect(self.alice)
                b = await self.connect(self.bob)
                await a.send_json_to({"type": "typing"})
                self.assertTrue(await b.receive_nothing(timeout=0.3))
                cache.clear()  # the window expired
                await a.send_json_to({"type": "typing"})
                self.assertEqual((await b.receive_json_from(timeout=TIMEOUT))["event"], "typing")
            finally:
                await close_quietly(a, b)
        self.run_async(body)

    @override_settings(CHAT_RATE_LIMIT_MESSAGES=2, CHAT_RATE_LIMIT_WINDOW_SECONDS=60)
    def test_typing_does_not_count_against_message_rate_limit(self):
        async def body():
            a = None
            try:
                a = await self.connect(self.alice)
                for _ in range(10):
                    await a.send_json_to({"type": "typing"})
                    await a.send_json_to({"type": "typing", "active": False})
                for text in ("one", "two"):
                    await a.send_json_to({"content": text})
                    got = await a.receive_json_from(timeout=TIMEOUT)
                    self.assertEqual(got["event"], "message.created")
                    self.assertEqual(got["content"], text)
            finally:
                await close_quietly(a)
        self.run_async(body)

    def test_typing_does_not_leak_across_rooms(self):
        async def body():
            a = c = None
            try:
                a = await self.connect(self.alice)
                c = await self.connect(self.carol, room=self.other_room)
                await a.send_json_to({"type": "typing"})
                self.assertTrue(await c.receive_nothing(timeout=0.3))
            finally:
                await close_quietly(a, c)
        self.run_async(body)

    def test_messages_and_pings_still_work(self):
        async def body():
            a = None
            try:
                a = await self.connect(self.alice)
                await a.send_json_to({"type": "ping"})
                self.assertEqual(await a.receive_json_from(timeout=TIMEOUT), {"event": "pong"})
                await a.send_json_to({"content": "still a message"})
                self.assertEqual((await a.receive_json_from(timeout=TIMEOUT))["content"], "still a message")
                await a.send_json_to({"type": "typing", "content": "ignored"})
                self.assertTrue(await a.receive_nothing(timeout=0.3))
            finally:
                await close_quietly(a)
        self.run_async(body)
        self.assertEqual(Message.objects.count(), 1)
