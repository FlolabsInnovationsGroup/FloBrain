
from django.test import TestCase
from rest_framework.test import APIClient

from users.models import User
from users.jwt_utils import make_access_token
from teams.models import Team, TeamMember
from teams.serializers import (
    TeamMemberSerializer,
    TeamListSerializer,
    TeamDetailSerializer,
    TeamCreateSerializer,
    TeamAddMemberSerializer,
)


class TeamSerializerTests(TestCase):

    def setUp(self):
        self.user = User.objects.create(
            email="lead@example.com",
            password_hash="test-password"
        )

        self.team = Team.objects.create(
            name="AI Development Team",
            description="Team for AI projects",
            created_by=self.user
        )

    def test_team_member_serializer(self):
        member = TeamMember.objects.create(
            team=self.team,
            user=self.user,
            role="lead"
        )

        serializer = TeamMemberSerializer(member)

        self.assertEqual(serializer.data["user_id"], str(self.user.id))
        self.assertEqual(serializer.data["user_name"], self.user.email)
        self.assertEqual(serializer.data["role"], "lead")

    def test_team_list_serializer(self):
        TeamMember.objects.create(
            team=self.team,
            user=self.user,
            role="lead"
        )

        serializer = TeamListSerializer(self.team)

        self.assertEqual(serializer.data["name"], "AI Development Team")
        self.assertEqual(serializer.data["member_count"], 1)
        self.assertIn("created_at", serializer.data)

    def test_team_detail_serializer(self):
        TeamMember.objects.create(
            team=self.team,
            user=self.user,
            role="lead"
        )

        serializer = TeamDetailSerializer(self.team)

        self.assertEqual(serializer.data["name"], "AI Development Team")
        self.assertEqual(
            serializer.data["created_by"]["name"],
            self.user.email
        )
        self.assertEqual(len(serializer.data["members"]), 1)
        self.assertEqual(serializer.data["members"][0]["role"], "lead")

    def test_team_create_serializer(self):
        serializer = TeamCreateSerializer(
            data={
                "name": "Machine Learning Team",
                "description": "Team for ML projects"
            },
            context={"user": self.user}
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)

        team = serializer.save()

        self.assertEqual(team.name, "Machine Learning Team")
        self.assertEqual(team.created_by, self.user)

        membership = TeamMember.objects.get(
            team=team,
            user=self.user
        )

        self.assertEqual(membership.role, "lead")

    def test_team_add_member_serializer(self):
        new_user = User.objects.create(
            email="member@example.com",
            password_hash="test-password"
        )

        serializer = TeamAddMemberSerializer(
            data={"user_id": str(new_user.id)},
            context={"team": self.team}
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)

        member = serializer.save()

        self.assertEqual(member.user, new_user)
        self.assertEqual(member.team, self.team)
        self.assertEqual(member.role, "member")

    def test_team_add_member_rejects_duplicate_user(self):
        TeamMember.objects.create(
            team=self.team,
            user=self.user,
            role="lead"
        )

        serializer = TeamAddMemberSerializer(
            data={"user_id": str(self.user.id)},
            context={"team": self.team}
        )

        self.assertFalse(serializer.is_valid())

    def test_team_add_member_rejects_invalid_user(self):
        import uuid

        serializer = TeamAddMemberSerializer(
            data={"user_id": str(uuid.uuid4())},
            context={"team": self.team}
        )

        self.assertFalse(serializer.is_valid())


class TeamDashboardViewTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.lead = User.objects.create(
            email="dashboard-lead@example.com",
            password_hash="test-password"
        )

        self.member = User.objects.create(
            email="dashboard-member@example.com",
            password_hash="test-password"
        )

        self.team = Team.objects.create(
            name="Dashboard Test Team",
            description="Team for dashboard tests",
            created_by=self.lead
        )

        TeamMember.objects.create(
            team=self.team,
            user=self.lead,
            role="lead"
        )

        TeamMember.objects.create(
            team=self.team,
            user=self.member,
            role="member"
        )

    def authenticate(self, user):
        token = make_access_token(str(user.id))
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token}"
        )

    def test_team_lead_can_access_dashboard(self):
        self.authenticate(self.lead)

        response = self.client.get(
            f"/api/teams/{self.team.id}/dashboard/"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["team"]["name"],
            "Dashboard Test Team"
        )

        self.assertIn("members", response.data)
        self.assertIn("task_summary", response.data)
        self.assertIn("project_summary", response.data)
        self.assertIn("recent_activity", response.data)

        self.assertEqual(
            response.data["task_summary"]["total"],
            0
        )

    def test_regular_member_cannot_access_dashboard(self):
        self.authenticate(self.member)

        response = self.client.get(
            f"/api/teams/{self.team.id}/dashboard/"
        )

        self.assertEqual(response.status_code, 403)

    def test_unknown_team_returns_404(self):
        self.authenticate(self.lead)

        response = self.client.get(
            "/api/teams/999999/dashboard/"
        )

        self.assertEqual(response.status_code, 404)
