"""GET /api/profile/ tells the UI whether the caller is an admin or a team lead."""
from django.test import TestCase
from rest_framework.test import APIClient

from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import Role, User, UserRole


class ProfileRoleFlagsTests(TestCase):
    def get_profile(self, user):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")
        response = client.get("/api/profile/")
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_plain_user(self):
        user = User.objects.create(email="plain@example.com", username="Plain", password_hash="x")
        body = self.get_profile(user)
        self.assertFalse(body["is_admin"])
        self.assertFalse(body["is_team_lead"])
        self.assertEqual(body["lead_team_ids"], [])
        self.assertEqual(body["roles"], [])

    def test_admin_and_lead(self):
        user = User.objects.create(email="boss@example.com", username="Boss", password_hash="x")
        UserRole.objects.create(user=user, role=Role.objects.get_or_create(name="admin")[0])
        led = Team.objects.create(name="Led", created_by=user)
        member_of = Team.objects.create(name="Member", created_by=user)
        TeamMember.objects.create(team=led, user=user, role="lead")
        TeamMember.objects.create(team=member_of, user=user, role="member")
        body = self.get_profile(user)
        self.assertTrue(body["is_admin"])
        self.assertTrue(body["is_team_lead"])
        self.assertEqual(body["lead_team_ids"], [led.id])
        self.assertIn("admin", body["roles"])
