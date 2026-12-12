"""BE-15: rename/delete rooms, paged messages; title sanitising on create."""
from django.test import TestCase

from .models import ChatRoom, ChatRoomMember, Message
from .test_support import client_for, make_room, make_user


class RoomCreateSanitisingTests(TestCase):

    def setUp(self):
        self.user = make_user("Alice")

    def test_html_is_stripped_from_title(self):
        response = client_for(self.user).post(
            "/api/chat/rooms/", {"title": "<img src=x onerror=alert(1)>Team"}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.data["title"], "Team")

    def test_script_only_title_is_rejected(self):
        response = client_for(self.user).post(
            "/api/chat/rooms/", {"title": "<script>alert(1)</script>"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(ChatRoom.objects.exists())

    def test_title_defaults_when_omitted(self):
        response = client_for(self.user).post("/api/chat/rooms/", {}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["title"], "New Chat Room")

    def test_overlong_title_is_rejected(self):
        response = client_for(self.user).post(
            "/api/chat/rooms/", {"title": "x" * 256}, format="json"
        )
        self.assertEqual(response.status_code, 400)


class RoomUpdateDeleteTests(TestCase):

    def setUp(self):
        self.admin = make_user("Admin")
        self.member = make_user("Member")
        self.outsider = make_user("Outsider")
        self.room = make_room(self.admin, self.member, title="Old")
        self.url = f"/api/chat/rooms/{self.room.id}/"

    def test_patch_requires_auth(self):
        self.assertEqual(client_for().patch(self.url, {"title": "x"}, format="json").status_code, 401)

    def test_patch_outsider_404(self):
        response = client_for(self.outsider).patch(self.url, {"title": "x"}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_patch_member_403(self):
        response = client_for(self.member).patch(self.url, {"title": "x"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.room.refresh_from_db()
        self.assertEqual(self.room.title, "Old")

    def test_admin_renames_with_sanitising(self):
        response = client_for(self.admin).patch(
            self.url, {"title": "  <b>New</b>\n  name  "}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data["title"], "New name")
        self.room.refresh_from_db()
        self.assertEqual(self.room.title, "New name")

    def test_patch_validation(self):
        client = client_for(self.admin)
        for body in ({}, {"title": ""}, {"title": "   "}, {"title": "x" * 256}, {"title": ["a"]}):
            with self.subTest(body=body):
                self.assertEqual(client.patch(self.url, body, format="json").status_code, 400)

    def test_delete_member_403(self):
        self.assertEqual(client_for(self.member).delete(self.url).status_code, 403)
        self.assertTrue(ChatRoom.objects.filter(pk=self.room.pk).exists())

    def test_delete_outsider_404(self):
        self.assertEqual(client_for(self.outsider).delete(self.url).status_code, 404)

    def test_admin_deletes_room_and_messages(self):
        Message.objects.create(room=self.room, sender=self.admin, content="hi")
        response = client_for(self.admin).delete(self.url)
        self.assertEqual(response.status_code, 204)
        self.assertFalse(ChatRoom.objects.filter(pk=self.room.pk).exists())
        self.assertFalse(ChatRoomMember.objects.filter(room_id=self.room.pk).exists())
        self.assertFalse(Message.objects.filter(room_id=self.room.pk).exists())


class MessagePagingTests(TestCase):

    def setUp(self):
        self.user = make_user("Alice")
        self.outsider = make_user("Outsider")
        self.room = make_room(self.user)
        self.url = f"/api/chat/rooms/{self.room.id}/messages/"
        self.messages = [
            Message.objects.create(room=self.room, sender=self.user, content=f"m{i}")
            for i in range(7)
        ]

    def test_outsider_404(self):
        self.assertEqual(client_for(self.outsider).get(self.url).status_code, 404)

    def test_default_returns_all_when_small(self):
        data = client_for(self.user).get(self.url).data
        self.assertEqual([m["content"] for m in data["results"]], [f"m{i}" for i in range(7)])
        self.assertFalse(data["has_more"])
        self.assertIsNone(data["next_before"])

    def test_pages_backwards_oldest_to_newest(self):
        client = client_for(self.user)
        first = client.get(self.url, {"limit": 3}).data
        self.assertEqual([m["content"] for m in first["results"]], ["m4", "m5", "m6"])
        self.assertTrue(first["has_more"])
        self.assertEqual(first["next_before"], self.messages[4].id)

        second = client.get(self.url, {"limit": 3, "before": first["next_before"]}).data
        self.assertEqual([m["content"] for m in second["results"]], ["m1", "m2", "m3"])
        self.assertTrue(second["has_more"])

        third = client.get(self.url, {"limit": 3, "before": second["next_before"]}).data
        self.assertEqual([m["content"] for m in third["results"]], ["m0"])
        self.assertFalse(third["has_more"])
        self.assertIsNone(third["next_before"])

    def test_limit_is_clamped(self):
        client = client_for(self.user)
        self.assertEqual(len(client.get(self.url, {"limit": 1000}).data["results"]), 7)
        self.assertEqual(len(client.get(self.url, {"limit": 0}).data["results"]), 1)

    def test_invalid_params_400(self):
        client = client_for(self.user)
        for params in ({"limit": "abc"}, {"before": "abc"}, {"before": "1;DROP TABLE"}):
            with self.subTest(params=params):
                self.assertEqual(client.get(self.url, params).status_code, 400)

    def test_before_cannot_reach_other_rooms(self):
        other = make_room(self.outsider)
        Message.objects.create(room=other, sender=self.outsider, content="secret")
        data = client_for(self.user).get(self.url, {"before": 10**9}).data
        self.assertNotIn("secret", [m["content"] for m in data["results"]])
