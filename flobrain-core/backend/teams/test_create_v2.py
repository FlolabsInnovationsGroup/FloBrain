"""BE-07: POST /api/teams/ with department, leads, members and interns."""
from django.test import TestCase
from rest_framework.test import APIClient

from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import User
from teams.testing import grant_team_lead

URL = "/api/teams/"


def make_user(name):
    return User.objects.create(username=name, email=f"{name}@example.test", password_hash="x")


class TeamCreateV2Tests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.creator = grant_team_lead(make_user("creator"))
        self.lead = make_user("lead")
        self.co_lead = make_user("colead")
        self.member = make_user("member")
        self.intern = make_user("intern")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(self.creator.id))}"
        )

    def roles(self, team_id):
        return dict(TeamMember.objects.filter(team_id=team_id).values_list("user__username", "role"))

    def test_creates_team_with_everyone_in_one_call(self):
        response = self.client.post(URL, {
            "name": "Design",
            "description": "UI work",
            "department": "Product",
            "lead_id": str(self.lead.id),
            "co_lead_id": str(self.co_lead.id),
            "member_ids": [str(self.member.id)],
            "intern_ids": [str(self.intern.id)],
        }, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["department"], "Product")
        self.assertEqual(self.roles(data["id"]), {
            "creator": "lead", "lead": "lead", "colead": "lead",
            "member": "member", "intern": "intern",
        })
        self.assertEqual(data["member_count"], 5)

    def test_strongest_role_wins_and_duplicates_collapse(self):
        response = self.client.post(URL, {
            "name": "Dupes",
            "lead_id": str(self.lead.id),
            "member_ids": [str(self.lead.id), str(self.member.id), str(self.member.id)],
            "intern_ids": [str(self.member.id)],
        }, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(self.roles(response.json()["id"]),
                         {"creator": "lead", "lead": "lead", "member": "member"})

    def test_unknown_user_rolls_back_everything(self):
        response = self.client.post(URL, {
            "name": "Ghost",
            "member_ids": [str(self.member.id), "00000000-0000-0000-0000-000000000009"],
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("member_ids", response.json())
        self.assertFalse(Team.objects.exists())

    def test_validation_errors(self):
        for body in (
            {"name": ""},
            {"name": "<script>alert(1)</script>"},
            {"name": "x" * 256},
            {"name": "ok", "member_ids": ["not-a-uuid"]},
            {"name": "ok", "member_ids": "not-a-list"},
            {"name": "ok", "department": "d" * 101},
        ):
            response = self.client.post(URL, body, format="json")
            self.assertEqual(response.status_code, 400, body)
        self.assertFalse(Team.objects.exists())

    def test_too_many_people_rejected(self):
        ids = [str(make_user(f"u{i}").id) for i in range(101)]
        response = self.client.post(URL, {"name": "Huge", "member_ids": ids}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_text_is_sanitised(self):
        response = self.client.post(URL, {
            "name": '<img src=x onerror="alert(1)">Growth',
            "description": "<b>Grow</b><script>steal()</script>",
            "department": "<i>Marketing</i>",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["name"], "Growth")
        self.assertEqual(data["description"], "Grow")
        self.assertEqual(data["department"], "Marketing")

    def test_cannot_set_notion_link_from_api(self):
        response = self.client.post(URL, {
            "name": "Sneaky", "notion_team_id": "2a2a1576-9551-80ec-bf33-d12fa39040ee",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(Team.objects.get(id=response.json()["id"]).notion_team_id)
