"""Flo-Chat additions: direct messages, group create with members, people payloads, search/date filters, presence."""
from datetime import timedelta

from channels.testing import WebsocketCommunicator
from django.core.cache import cache
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from flobrain.asgi import application
from users.jwt_utils import make_access_token

from . import presence
from .models import ChatRoom, ChatRoomMember, Message
from .test_support import client_for, close_quietly, fresh_channel_layer, make_room, make_user
from .test_websockets_realtime import HEADERS, TIMEOUT, run


class DirectMessageTests(TestCase):
    def setUp(self):
        cache.clear()
        self.ana = make_user("Ana")
        self.ben = make_user("Ben")
        self.stranger = make_user("Stranger", shared_team=False)

    def test_open_dm_is_created_once(self):
        response = client_for(self.ana).post("/api/chat/direct/", {"user_id": str(self.ben.id)}, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["kind"], "direct")
        self.assertEqual(data["peer"]["name"], "Ben")
        self.assertEqual(data["peer"]["handle"], "@ben")
        self.assertEqual(data["peer"]["initials"], "BE")

        again = client_for(self.ben).post("/api/chat/direct/", {"user_id": str(self.ana.id)}, format="json")
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.json()["id"], data["id"])
        self.assertEqual(ChatRoom.objects.filter(kind="direct").count(), 1)

    def test_dm_validation_and_scope(self):
        client = client_for(self.ana)
        for body in ({}, {"user_id": "nope"}, {"user_id": str(self.ana.id)},
                     {"user_id": str(self.stranger.id)}):
            self.assertEqual(client.post("/api/chat/direct/", body, format="json").status_code, 400, body)
        self.assertEqual(client_for().post("/api/chat/direct/", {}, format="json").status_code, 401)

    def test_dm_cannot_be_renamed_extended_or_deleted(self):
        room_id = client_for(self.ana).post("/api/chat/direct/", {"user_id": str(self.ben.id)},
                                            format="json").json()["id"]
        client = client_for(self.ana)
        self.assertEqual(client.patch(f"/api/chat/rooms/{room_id}/", {"title": "x"}, format="json").status_code, 400)
        self.assertEqual(client.delete(f"/api/chat/rooms/{room_id}/").status_code, 400)
        carol = make_user("Carol")
        response = client.post(f"/api/chat/rooms/{room_id}/members/", {"user_ids": [str(carol.id)]}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_leaving_and_reopening_dm(self):
        room_id = client_for(self.ana).post("/api/chat/direct/", {"user_id": str(self.ben.id)},
                                            format="json").json()["id"]
        client_for(self.ben).delete(f"/api/chat/rooms/{room_id}/members/{self.ben.id}/")
        response = client_for(self.ana).post("/api/chat/direct/", {"user_id": str(self.ben.id)}, format="json")
        self.assertEqual(response.json()["id"], room_id)
        self.assertTrue(ChatRoomMember.objects.filter(room_id=room_id, user=self.ben).exists())


class GroupAndListTests(TestCase):
    def setUp(self):
        cache.clear()
        self.ana = make_user("Ana")
        self.ben = make_user("Ben")
        self.cat = make_user("Cat")
        self.stranger = make_user("Stranger", shared_team=False)

    def test_create_group_with_members(self):
        response = client_for(self.ana).post("/api/chat/rooms/", {
            "title": "<b>Design</b> crew", "member_ids": [str(self.ben.id), str(self.cat.id), str(self.ana.id)],
        }, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["title"], "Design crew")
        self.assertEqual(data["kind"], "group")
        self.assertEqual(len(data["members"]), 3)
        self.assertEqual({m["handle"] for m in data["members"]}, {"@ana", "@ben", "@cat"})

    def test_create_group_rejects_people_outside_directory(self):
        response = client_for(self.ana).post("/api/chat/rooms/", {
            "title": "x", "member_ids": [str(self.stranger.id)],
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(ChatRoom.objects.exists())

    def test_adding_people_outside_directory_is_rejected(self):
        room = make_room(self.ana, self.ben)
        response = client_for(self.ana).post(f"/api/chat/rooms/{room.id}/members/",
                                             {"user_ids": [str(self.stranger.id)]}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_list_shows_kind_counts_and_online(self):
        room = make_room(self.ana, self.ben, self.cat)
        presence.connected(self.ben.id)
        row = client_for(self.ana).get("/api/chat/rooms/").json()[0]
        self.assertEqual(row["id"], room.id)
        self.assertEqual((row["kind"], row["member_count"], row["online_count"]), ("group", 3, 1))
        self.assertIsNone(row["peer"])

    def test_message_payload_has_name_and_initials(self):
        room = make_room(self.ana, self.ben)
        Message.objects.create(room=room, sender=self.ben, content="hi")
        msg = client_for(self.ana).get(f"/api/chat/rooms/{room.id}/messages/").json()["results"][0]
        self.assertEqual((msg["sender_name"], msg["sender_initials"]), ("Ben", "BE"))

    def test_message_search_and_date_range(self):
        room = make_room(self.ana, self.ben)
        old = Message.objects.create(room=room, sender=self.ben, content="old plan")
        Message.objects.filter(id=old.id).update(created_at=timezone.now() - timedelta(days=10))
        Message.objects.create(room=room, sender=self.ben, content="new plan")
        Message.objects.create(room=room, sender=self.ana, content="lunch?")
        client = client_for(self.ana)
        url = f"/api/chat/rooms/{room.id}/messages/"
        self.assertEqual(len(client.get(url, {"q": "plan"}).json()["results"]), 2)
        today = timezone.localdate().isoformat()
        self.assertEqual([m["content"] for m in client.get(url, {"q": "plan", "from": today}).json()["results"]],
                         ["new plan"])
        for params in ({"from": "yesterday"}, {"from": "2026-02-02", "to": "2026-01-01"}, {"q": "x" * 201}):
            self.assertEqual(client.get(url, params).status_code, 400, params)

    def test_directory_rows_have_chat_fields(self):
        presence.connected(self.ben.id)
        rows = {r["name"]: r for r in client_for(self.ana).get("/api/users/").json()["results"]}
        self.assertEqual(rows["Ben"]["handle"], "@ben")
        self.assertTrue(rows["Ben"]["online"])
        self.assertFalse(rows["Cat"]["online"])


class PresenceUnitTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_counts_connections(self):
        presence.connected("u1")
        presence.connected("u1")
        presence.disconnected("u1")
        self.assertTrue(presence.is_online("u1"))
        presence.disconnected("u1")
        self.assertFalse(presence.is_online("u1"))
        presence.disconnected("u1")  # extra disconnects are harmless
        self.assertFalse(presence.is_online("u1"))


class PresenceSocketTests(TransactionTestCase):
    def setUp(self):
        fresh_channel_layer()
        cache.clear()
        self.ana = make_user("Ana")
        self.ben = make_user("Ben")
        self.room = make_room(self.ana, self.ben)

    def comm(self, user):
        return WebsocketCommunicator(
            application, f"/ws/chat/{self.room.id}/?token={make_access_token(str(user.id))}", headers=HEADERS
        )

    def test_no_presence_events_about_yourself(self):
        async def body():
            first = self.comm(self.ana)
            second = self.comm(self.ana)  # same member, second tab
            try:
                self.assertTrue((await first.connect(timeout=TIMEOUT))[0])
                await first.send_json_to({"type": "ping"})
                self.assertEqual(await first.receive_json_from(timeout=TIMEOUT), {"event": "pong"})
                self.assertTrue((await second.connect(timeout=TIMEOUT))[0])
                await first.send_json_to({"content": "after"})
                frame = await first.receive_json_from(timeout=TIMEOUT)
                self.assertEqual((frame["event"], frame["content"]), ("message.created", "after"))
            finally:
                await close_quietly(first, second)
        run(body)

    def test_ping_pong_and_presence_events(self):
        async def body():
            ana = self.comm(self.ana)
            ben = self.comm(self.ben)
            try:
                self.assertTrue((await ana.connect(timeout=TIMEOUT))[0])
                await ana.send_json_to({"type": "ping"})
                self.assertEqual(await ana.receive_json_from(timeout=TIMEOUT), {"event": "pong"})

                self.assertTrue((await ben.connect(timeout=TIMEOUT))[0])
                event = await ana.receive_json_from(timeout=TIMEOUT)
                self.assertEqual((event["event"], event["user_id"], event["online"]),
                                 ("presence.updated", str(self.ben.id), True))

                # Ben never pinged, so he gets messages but no presence frames.
                await ana.send_json_to({"content": "hello"})
                self.assertEqual((await ben.receive_json_from(timeout=TIMEOUT))["content"], "hello")

                own = await ana.receive_json_from(timeout=TIMEOUT)  # Ana's own echo
                self.assertEqual((own["event"], own["sender_initials"]), ("message.created", "AN"))
                await ben.disconnect()
                event = await ana.receive_json_from(timeout=TIMEOUT)
                self.assertEqual((event["event"], event["online"]), ("presence.updated", False))
            finally:
                # Close every socket even after a failure: a socket left open
                # keeps the Redis channel layer's receive lock on this event
                # loop and breaks the next WebSocket test.
                await close_quietly(ana, ben)
        run(body)
