"""BE-14: POST/DELETE /api/chat/rooms/{id}/members/."""
import uuid

from django.test import TestCase

from users.jwt_utils import make_refresh_token

from .models import ChatRoom, ChatRoomMember
from .test_support import client_for, make_room, make_user


class AddMembersTests(TestCase):

    def setUp(self):
        self.admin = make_user("Admin")
        self.member = make_user("Member")
        self.outsider = make_user("Outsider")
        self.new1 = make_user("New1")
        self.new2 = make_user("New2")
        self.room = make_room(self.admin, self.member)
        self.url = f"/api/chat/rooms/{self.room.id}/members/"

    def test_requires_authentication(self):
        response = client_for().post(self.url, {"user_ids": [str(self.new1.id)]}, format="json")
        self.assertEqual(response.status_code, 401)

    def test_refresh_token_is_rejected(self):
        client = client_for()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_refresh_token(str(self.admin.id))}")
        response = client.post(self.url, {"user_ids": [str(self.new1.id)]}, format="json")
        self.assertEqual(response.status_code, 401)

    def test_outsider_gets_404(self):
        response = client_for(self.outsider).post(
            self.url, {"user_ids": [str(self.new1.id)]}, format="json"
        )
        self.assertEqual(response.status_code, 404)

    def test_missing_room_gets_404(self):
        response = client_for(self.admin).post(
            "/api/chat/rooms/999999/members/", {"user_ids": [str(self.new1.id)]}, format="json"
        )
        self.assertEqual(response.status_code, 404)

    def test_non_admin_member_gets_403(self):
        response = client_for(self.member).post(
            self.url, {"user_ids": [str(self.new1.id)]}, format="json"
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(ChatRoomMember.objects.filter(room=self.room, user=self.new1).exists())

    def test_admin_adds_members_deduped(self):
        response = client_for(self.admin).post(
            self.url,
            {"user_ids": [str(self.new1.id), str(self.new2.id), str(self.new1.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(set(response.data["added"]), {str(self.new1.id), str(self.new2.id)})
        self.assertEqual(response.data["already_members"], [])
        self.assertEqual(len(response.data["room"]["members"]), 4)
        for user in (self.new1, self.new2):
            member = ChatRoomMember.objects.get(room=self.room, user=user)
            self.assertEqual(member.role, ChatRoomMember.ROLE_MEMBER)

    def test_existing_members_are_reported_not_duplicated(self):
        response = client_for(self.admin).post(
            self.url, {"user_ids": [str(self.member.id), str(self.new1.id)]}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["added"], [str(self.new1.id)])
        self.assertEqual(response.data["already_members"], [str(self.member.id)])
        self.assertEqual(ChatRoomMember.objects.filter(room=self.room, user=self.member).count(), 1)

    def test_validation_errors(self):
        client = client_for(self.admin)
        cases = [
            {},
            {"user_ids": []},
            {"user_ids": "not-a-list"},
            {"user_ids": ["not-a-uuid"]},
            {"user_ids": [str(uuid.uuid4())]},  # unknown user
            {"user_ids": [str(uuid.uuid4()) for _ in range(51)]},
        ]
        for body in cases:
            with self.subTest(body=body):
                response = client.post(self.url, body, format="json")
                self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(ChatRoomMember.objects.filter(room=self.room).count(), 2)

    def test_cannot_set_role_through_add(self):
        response = client_for(self.admin).post(
            self.url, {"user_ids": [str(self.new1.id)], "role": "admin"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            ChatRoomMember.objects.get(room=self.room, user=self.new1).role,
            ChatRoomMember.ROLE_MEMBER,
        )


class RemoveMembersTests(TestCase):

    def setUp(self):
        self.admin = make_user("Admin")
        self.member = make_user("Member")
        self.member2 = make_user("Member2")
        self.outsider = make_user("Outsider")
        self.room = make_room(self.admin, self.member, self.member2)

    def url(self, user):
        return f"/api/chat/rooms/{self.room.id}/members/{user.id}/"

    def test_requires_authentication(self):
        self.assertEqual(client_for().delete(self.url(self.member)).status_code, 401)

    def test_outsider_gets_404(self):
        self.assertEqual(client_for(self.outsider).delete(self.url(self.member)).status_code, 404)

    def test_member_cannot_remove_others(self):
        response = client_for(self.member).delete(self.url(self.member2))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(ChatRoomMember.objects.filter(room=self.room, user=self.member2).exists())

    def test_admin_removes_member(self):
        response = client_for(self.admin).delete(self.url(self.member))
        self.assertEqual(response.status_code, 204)
        self.assertFalse(ChatRoomMember.objects.filter(room=self.room, user=self.member).exists())

    def test_removing_non_member_is_404(self):
        response = client_for(self.admin).delete(self.url(self.outsider))
        self.assertEqual(response.status_code, 404)

    def test_member_can_leave(self):
        response = client_for(self.member).delete(self.url(self.member))
        self.assertEqual(response.status_code, 204)
        self.assertFalse(ChatRoomMember.objects.filter(room=self.room, user=self.member).exists())

    def test_last_admin_leaving_promotes_longest_standing_member(self):
        response = client_for(self.admin).delete(self.url(self.admin))
        self.assertEqual(response.status_code, 204)
        roles = dict(
            ChatRoomMember.objects.filter(room=self.room).values_list("user_id", "role")
        )
        self.assertEqual(roles[self.member.id], ChatRoomMember.ROLE_ADMIN)
        self.assertEqual(roles[self.member2.id], ChatRoomMember.ROLE_MEMBER)

    def test_admin_leaving_keeps_other_admin(self):
        ChatRoomMember.objects.filter(room=self.room, user=self.member2).update(
            role=ChatRoomMember.ROLE_ADMIN
        )
        client_for(self.admin).delete(self.url(self.admin))
        self.assertEqual(
            ChatRoomMember.objects.get(room=self.room, user=self.member).role,
            ChatRoomMember.ROLE_MEMBER,
        )

    def test_last_member_leaving_deletes_room(self):
        solo = make_room(self.outsider, title="Solo")
        response = client_for(self.outsider).delete(
            f"/api/chat/rooms/{solo.id}/members/{self.outsider.id}/"
        )
        self.assertEqual(response.status_code, 204)
        self.assertFalse(ChatRoom.objects.filter(pk=solo.pk).exists())

    def test_removed_member_loses_access(self):
        client_for(self.admin).delete(self.url(self.member))
        client = client_for(self.member)
        self.assertEqual(client.get(f"/api/chat/rooms/{self.room.id}/").status_code, 404)
        self.assertEqual(client.get(f"/api/chat/rooms/{self.room.id}/messages/").status_code, 404)
