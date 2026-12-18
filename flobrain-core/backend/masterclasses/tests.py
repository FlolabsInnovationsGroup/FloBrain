import uuid

from django.test import TestCase
from rest_framework.test import APIClient

from masterclasses.models import MasterclassAssignment
from notion_sync.models import NotionMasterclass, NotionMasterclassTeam
from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import Role, User, UserRole


def make_user(name):
    return User.objects.create(
        username=name,
        email=f"{name}@example.test",
        password_hash="test-password",
    )


class MasterclassAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.lead = make_user("lead")
        self.intern = make_user("intern")
        self.member = make_user("member")
        self.stranger = make_user("stranger")
        self.admin = make_user("admin")

        admin_role, _ = Role.objects.get_or_create(name="admin")
        UserRole.objects.create(user=self.admin, role=admin_role)

        self.team = Team.objects.create(
            name="AI Team",
            created_by=self.lead,
            notion_team_id=str(uuid.uuid4()),
        )

        TeamMember.objects.create(
            team=self.team,
            user=self.lead,
            role="lead",
        )
        TeamMember.objects.create(
            team=self.team,
            user=self.intern,
            role="intern",
        )
        TeamMember.objects.create(
            team=self.team,
            user=self.member,
            role="member",
        )

        self.other_team = Team.objects.create(
            name="Other Team",
            created_by=self.stranger,
            notion_team_id=str(uuid.uuid4()),
        )

        TeamMember.objects.create(
            team=self.other_team,
            user=self.stranger,
            role="lead",
        )

        self.masterclass = NotionMasterclass.objects.create(
            notion_id=str(uuid.uuid4()),
            name="AI Fundamentals",
            url="https://www.notion.so/ai-fundamentals",
        )

        NotionMasterclassTeam.objects.create(
            masterclass=self.masterclass,
            team_notion_id=self.team.notion_team_id,
        )

        self.other_masterclass = NotionMasterclass.objects.create(
            notion_id=str(uuid.uuid4()),
            name="Advanced Robotics",
            url="https://www.notion.so/robotics",
        )

    def auth(self, user):
        token = make_access_token(str(user.id))
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token}"
        )

    def test_masterclass_list_requires_authentication(self):
        response = self.client.get("/api/masterclasses/")
        self.assertEqual(response.status_code, 401)

    def test_masterclass_detail_requires_authentication(self):
        response = self.client.get(
            f"/api/masterclasses/{self.masterclass.notion_id}/"
        )
        self.assertEqual(response.status_code, 401)

    def test_intern_sees_masterclasses_linked_to_own_team(self):
        self.auth(self.intern)

        response = self.client.get("/api/masterclasses/")

        self.assertEqual(response.status_code, 200, response.content)
        names = {
            item["name"]
            for item in response.json()["results"]
        }

        self.assertIn("AI Fundamentals", names)
        self.assertNotIn("Advanced Robotics", names)

    def test_inaccessible_masterclass_returns_404(self):
        self.auth(self.intern)

        response = self.client.get(
            f"/api/masterclasses/{self.other_masterclass.notion_id}/"
        )

        self.assertEqual(response.status_code, 404)

    def test_masterclass_search(self):
        self.auth(self.intern)

        response = self.client.get(
            "/api/masterclasses/",
            {"search": "Fundamentals"},
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            len(response.json()["results"]),
            1,
        )

    def test_invalid_page_returns_400(self):
        self.auth(self.intern)

        response = self.client.get(
            "/api/masterclasses/",
            {"page": "invalid"},
        )

        self.assertEqual(response.status_code, 400)

    def test_assigned_to_me_requires_authentication(self):
        response = self.client.get(
            "/api/masterclasses/assigned-to-me/"
        )

        self.assertEqual(response.status_code, 401)

    def test_team_linked_masterclass_appears_in_assigned_to_me(self):
        self.auth(self.intern)

        response = self.client.get(
            "/api/masterclasses/assigned-to-me/"
        )

        self.assertEqual(response.status_code, 200, response.content)

        names = {
            item["masterclass"]["name"]
            for item in response.json()["results"]
        }

        self.assertIn("AI Fundamentals", names)

    def test_lead_can_assign_masterclass_to_team_intern(self):
        self.auth(self.lead)

        response = self.client.post(
            f"/api/masterclasses/{self.masterclass.notion_id}/assign/",
            {
                "user_ids": [str(self.intern.id)],
                "due_date": "2027-01-31",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.content)

        assignment = MasterclassAssignment.objects.get(
            user=self.intern,
            masterclass=self.masterclass,
        )

        self.assertEqual(assignment.assigned_by, self.lead)
        self.assertEqual(assignment.status, "not started")
        self.assertEqual(assignment.progress, 0)

    def test_member_cannot_assign_masterclass(self):
        self.auth(self.member)

        response = self.client.post(
            f"/api/masterclasses/{self.masterclass.notion_id}/assign/",
            {
                "user_ids": [str(self.intern.id)],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_lead_cannot_assign_to_user_outside_their_team(self):
        self.auth(self.lead)

        response = self.client.post(
            f"/api/masterclasses/{self.masterclass.notion_id}/assign/",
            {
                "user_ids": [str(self.stranger.id)],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 404)

    def test_invalid_assignment_user_id_returns_400(self):
        self.auth(self.lead)

        response = self.client.post(
            f"/api/masterclasses/{self.masterclass.notion_id}/assign/",
            {
                "user_ids": ["invalid-uuid"],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        # Field errors at the top level, not wrapped in "detail".
        self.assertIn("user_ids", response.json())
        self.assertNotIn("detail", response.json())

    def test_intern_can_update_own_progress(self):
        assignment = MasterclassAssignment.objects.create(
            user=self.intern,
            masterclass=self.masterclass,
            assigned_by=self.lead,
        )

        self.auth(self.intern)

        response = self.client.patch(
            f"/api/masterclasses/{self.masterclass.notion_id}/progress/",
            {
                "status": "in progress",
                "progress": 50,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.content)

        assignment.refresh_from_db()
        self.assertEqual(assignment.status, "in progress")
        self.assertEqual(assignment.progress, 50)

    def test_completion_sets_completed_at(self):
        assignment = MasterclassAssignment.objects.create(
            user=self.intern,
            masterclass=self.masterclass,
            assigned_by=self.lead,
        )

        self.auth(self.intern)

        response = self.client.patch(
            f"/api/masterclasses/{self.masterclass.notion_id}/progress/",
            {
                "status": "completed",
                "progress": 100,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.content)

        assignment.refresh_from_db()
        self.assertEqual(assignment.status, "completed")
        self.assertEqual(assignment.progress, 100)
        self.assertIsNotNone(assignment.completed_at)

    def test_completed_status_requires_100_percent(self):
        MasterclassAssignment.objects.create(
            user=self.intern,
            masterclass=self.masterclass,
            assigned_by=self.lead,
        )

        self.auth(self.intern)

        response = self.client.patch(
            f"/api/masterclasses/{self.masterclass.notion_id}/progress/",
            {
                "status": "completed",
                "progress": 80,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_progress_above_100_returns_400(self):
        self.auth(self.intern)

        response = self.client.patch(
            f"/api/masterclasses/{self.masterclass.notion_id}/progress/",
            {
                "status": "in progress",
                "progress": 120,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("progress", response.json())
        self.assertNotIn("detail", response.json())

    def test_invalid_progress_status_returns_400(self):
        self.auth(self.intern)

        response = self.client.patch(
            f"/api/masterclasses/{self.masterclass.notion_id}/progress/",
            {
                "status": "unknown",
                "progress": 50,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_progress_endpoint_requires_authentication(self):
        response = self.client.patch(
            f"/api/masterclasses/{self.masterclass.notion_id}/progress/",
            {
                "status": "in progress",
                "progress": 50,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 401)