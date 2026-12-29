
"""Projects API: list/create/detail/edit/delete, goals, milestones, timeline."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from tasks.models import Board, Task
from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import Role, User, UserRole

from .models import Project, ProjectGoal, ProjectMilestone


def make_user(name):
    return User.objects.create(
        username=name,
        email=f"{name}@example.test",
        password_hash="x",
    )


class ProjectApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.lead = make_user("lead")
        self.member = make_user("member")
        self.intern = make_user("intern")
        self.outsider = make_user("outsider")

        self.team = Team.objects.create(
            name="Design",
            created_by=self.lead,
        )

        TeamMember.objects.create(
            team=self.team,
            user=self.lead,
            role="lead",
        )
        TeamMember.objects.create(
            team=self.team,
            user=self.member,
            role="member",
        )
        TeamMember.objects.create(
            team=self.team,
            user=self.intern,
            role="intern",
        )

        self.other_team = Team.objects.create(
            name="Other",
            created_by=self.outsider,
        )

        TeamMember.objects.create(
            team=self.other_team,
            user=self.outsider,
            role="lead",
        )

        self.project = Project.objects.create(
            name="FloHealth",
            team=self.team,
            team_lead=self.lead,
            created_by=self.lead,
            status="at_risk",
            target_date=timezone.localdate() + timedelta(days=30),
        )

        self.hidden = Project.objects.create(
            name="Hidden",
            team=self.other_team,
            created_by=self.outsider,
        )

    def auth(self, user):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}"
        )

    def payload(self, **overrides):
        data = {
            "name": "New Project",
            "team_id": self.team.id,
            "team_lead_id": str(self.member.id),
            "status": "on_track",
            "priority": "high",
            "description": "Build it",
            "project_type": "Product (MVP)",
            "target_date": (
                timezone.localdate() + timedelta(days=10)
            ).isoformat(),
            "member_ids": [
                str(self.intern.id),
                str(self.member.id),
            ],
        }
        data.update(overrides)
        return data

    # ---- list ----

    def test_list_requires_auth_and_is_scoped(self):
        self.assertEqual(
            self.client.get("/api/projects/").status_code,
            401,
        )

        self.auth(self.member)

        response = self.client.get("/api/projects/")
        self.assertEqual(response.status_code, 200)

        data = response.json()

        # Paginated response format
        self.assertIn("results", data)
        self.assertIn("pagination", data)

        rows = data["results"]

        self.assertEqual(
            [row["name"] for row in rows],
            ["FloHealth"],
        )

        row = rows[0]

        self.assertEqual(row["status"], "at_risk")
        self.assertEqual(row["status_label"], "At Risk")
        self.assertEqual(row["team_lead"], "lead")
        self.assertEqual(row["interns"], 1)

        self.assertEqual(data["pagination"]["count"], 1)
        self.assertEqual(data["pagination"]["page"], 1)
        self.assertEqual(data["pagination"]["page_size"], 25)

    def test_list_filters(self):
        self.auth(self.member)

        response = self.client.get(
            "/api/projects/",
            {"status": "completed"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"], [])

        response = self.client.get(
            "/api/projects/",
            {"search": "flo"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 1)

        # Search should find the project name.
        response = self.client.get(
            "/api/projects/",
            {"search": "FloHealth"},
        )
        self.assertEqual(len(response.json()["results"]), 1)

        # Search should not match an unrelated team name.
        response = self.client.get(
            "/api/projects/",
            {"search": "Design"},
        )
        self.assertEqual(response.json()["results"], [])

        # A team the user is not a member of should look missing.
        response = self.client.get(
            "/api/projects/",
            {"team_id": self.other_team.id},
        )
        self.assertEqual(response.status_code, 404)

        # A nonexistent team should also return 404.
        response = self.client.get(
            "/api/projects/",
            {"team_id": 99999},
        )
        self.assertEqual(response.status_code, 404)

        # Invalid query parameters.
        for params in (
            {"status": "x"},
            {"team_id": "a"},
            {"search": "s" * 101},
        ):
            response = self.client.get("/api/projects/", params)
            self.assertEqual(response.status_code, 400, params)

    def test_list_pagination(self):
        for i in range(30):
            Project.objects.create(
                name=f"Project {i:02d}",
                team=self.team,
                created_by=self.lead,
            )

        self.auth(self.member)

        response = self.client.get(
            "/api/projects/",
            {"page": 1, "page_size": 10},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(len(data["results"]), 10)
        self.assertEqual(data["pagination"]["count"], 31)
        self.assertEqual(data["pagination"]["page"], 1)
        self.assertEqual(data["pagination"]["page_size"], 10)
        self.assertEqual(data["pagination"]["total_pages"], 4)
        self.assertTrue(data["pagination"]["has_next"])
        self.assertFalse(data["pagination"]["has_previous"])

        response = self.client.get(
            "/api/projects/",
            {"page": 2, "page_size": 10},
        )

        data = response.json()

        self.assertEqual(len(data["results"]), 10)
        self.assertEqual(data["pagination"]["page"], 2)
        self.assertTrue(data["pagination"]["has_next"])
        self.assertTrue(data["pagination"]["has_previous"])

    def test_admin_sees_all(self):
        admin = make_user("admin")

        UserRole.objects.create(
            user=admin,
            role=Role.objects.get_or_create(name="admin")[0],
        )

        self.auth(admin)

        response = self.client.get("/api/projects/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 2)

    # ---- create ----

    def test_lead_creates_project_with_all_fields(self):
        self.auth(self.lead)

        response = self.client.post(
            "/api/projects/",
            self.payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.content)

        data = response.json()

        self.assertEqual(data["priority"], "high")
        self.assertEqual(data["project_type"], "Product (MVP)")
        self.assertEqual(data["team_lead_id"], str(self.member.id))

        self.assertEqual(
            {member["id"] for member in data["members"]},
            {str(self.intern.id), str(self.member.id)},
        )

        self.assertEqual(data["interns"], 1)

        self.assertEqual(
            Project.objects.get(id=data["id"]).created_by,
            self.lead,
        )

    def test_member_cannot_create(self):
        self.auth(self.member)

        response = self.client.post(
            "/api/projects/",
            self.payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_team_you_are_not_in_looks_missing(self):
        self.auth(self.lead)

        response = self.client.post(
            "/api/projects/",
            self.payload(team_id=self.other_team.id),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json(),
            {"team_id": ["Team not found."]},
        )

        response = self.client.post(
            "/api/projects/",
            self.payload(team_id=99999),
            format="json",
        )

        self.assertEqual(
            response.json(),
            {"team_id": ["Team not found."]},
        )

    def test_create_validation(self):
        self.auth(self.lead)

        cases = [
            {"name": ""},
            {"name": "<script>x</script>"},
            {"name": "x" * 256},
            {"description": "d" * 1001},
            {"priority": "urgent"},
            {"status": "late"},
            {"target_date": "2000-01-01"},
            {"team_lead_id": str(self.outsider.id)},
            {"member_ids": [str(self.outsider.id)]},
            {"member_ids": ["nope"]},
            {"progress": 101},
            {"created_by": str(self.outsider.id)},
        ]

        for overrides in cases:
            response = self.client.post(
                "/api/projects/",
                self.payload(**overrides),
                format="json",
            )

            self.assertEqual(
                response.status_code,
                400,
                overrides,
            )

        self.assertEqual(Project.objects.count(), 2)

    def test_text_is_sanitised(self):
        self.auth(self.lead)

        response = self.client.post(
            "/api/projects/",
            self.payload(
                name="<b>Clean</b> name",
                description='<img src=x onerror="alert(1)">Desc',
            ),
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["name"], "Clean name")
        self.assertEqual(response.json()["description"], "Desc")

    # ---- detail / edit / delete ----

    def test_detail_and_404_for_other_teams(self):
        self.auth(self.member)

        response = self.client.get(
            f"/api/projects/{self.project.id}/"
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["name"], "FloHealth")
        self.assertFalse(data["can_edit"])

        # Detail should expose member objects.
        self.assertIn("members", data)
        self.assertIsInstance(data["members"], list)

        self.assertEqual(
            self.client.get(
                f"/api/projects/{self.hidden.id}/"
            ).status_code,
            404,
        )

    def test_edit_rules(self):
        self.auth(self.member)

        response = self.client.patch(
            f"/api/projects/{self.project.id}/",
            {"name": "X"},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

        self.auth(self.lead)

        response = self.client.patch(
            f"/api/projects/{self.project.id}/",
            {
                "status": "completed",
                "priority": "low",
                "target_date": "2020-01-01",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "completed")

        response = self.client.patch(
            f"/api/projects/{self.project.id}/",
            {"team_id": self.other_team.id},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_project_creator_can_edit(self):
        creator = make_user("creator")

        project = Project.objects.create(
            name="Creator Project",
            team=self.team,
            created_by=creator,
        )

        # Creator is not a team lead and is not the project.team_lead.
        self.auth(creator)

        detail = self.client.get(
            f"/api/projects/{project.id}/"
        )

        self.assertEqual(detail.status_code, 200)
        self.assertTrue(detail.json()["can_edit"])

        response = self.client.patch(
            f"/api/projects/{project.id}/",
            {"name": "Creator Updated"},
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["name"], "Creator Updated")

    def test_project_lead_can_edit_but_not_delete(self):
        self.project.team_lead = self.member
        self.project.save()

        self.auth(self.member)

        detail = self.client.get(
            f"/api/projects/{self.project.id}/"
        ).json()

        self.assertTrue(detail["can_edit"])
        self.assertFalse(detail["can_delete"])

        response = self.client.patch(
            f"/api/projects/{self.project.id}/",
            {"name": "Renamed"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            self.client.delete(
                f"/api/projects/{self.project.id}/"
            ).status_code,
            403,
        )

        self.auth(self.lead)

        detail = self.client.get(
            f"/api/projects/{self.project.id}/"
        ).json()

        self.assertTrue(detail["can_delete"])

        response = self.client.delete(
            f"/api/projects/{self.project.id}/"
        )

        self.assertEqual(response.status_code, 204)

    # ---- goals, milestones, timeline, progress ----

    def test_goals_and_milestones(self):
        self.auth(self.lead)

        base = f"/api/projects/{self.project.id}"

        goal = self.client.post(
            f"{base}/goals/",
            {"label": "Finalize scope"},
            format="json",
        ).json()

        self.assertFalse(goal["done"])

        toggled = self.client.patch(
            f"{base}/goals/{goal['id']}/",
            {"done": True},
            format="json",
        ).json()

        self.assertTrue(toggled["done"])

        today = timezone.localdate()

        for label, progress, days in (
            ("Discovery", 100, -30),
            ("Prototype", 60, 10),
            ("Launch", 0, 40),
        ):
            response = self.client.post(
                f"{base}/milestones/",
                {
                    "label": label,
                    "progress": progress,
                    "target_date": (
                        today + timedelta(days=days)
                    ).isoformat(),
                },
                format="json",
            )

            self.assertEqual(
                response.status_code,
                201,
                response.content,
            )

        data = self.client.get(f"{base}/").json()

        self.assertEqual(
            [goal["label"] for goal in data["goals"]],
            ["Finalize scope"],
        )

        self.assertEqual(
            [milestone["state"] for milestone in data["timeline"]],
            ["done", "current", "upcoming"],
        )

        self.assertEqual(data["progress"], 53)

        response = self.client.post(
            f"{base}/milestones/",
            {"label": "x", "progress": 101},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        self.auth(self.member)

        response = self.client.post(
            f"{base}/goals/",
            {"label": "x"},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

        self.auth(self.outsider)

        response = self.client.post(
            f"{base}/goals/",
            {"label": "x"},
            format="json",
        )

        self.assertEqual(response.status_code, 404)

    def test_goal_of_other_project_is_404(self):
        goal = ProjectGoal.objects.create(
            project=self.hidden,
            label="secret",
        )

        self.auth(self.lead)

        response = self.client.patch(
            f"/api/projects/{self.project.id}/goals/{goal.id}/",
            {"done": True},
            format="json",
        )

        self.assertEqual(response.status_code, 404)

    def test_progress_from_tasks_when_no_milestones(self):
        board = Board.objects.create(
            name="B",
            board_type=Board.BOARD_TYPE_TEAM,
            team=self.team,
        )

        Task.objects.create(
            title="a",
            board=board,
            created_by=self.lead,
            project=self.project,
            status="done",
        )

        Task.objects.create(
            title="b",
            board=board,
            created_by=self.lead,
            project=self.project,
        )

        self.auth(self.lead)

        data = self.client.get(
            f"/api/projects/{self.project.id}/"
        ).json()

        self.assertEqual(data["progress"], 50)

        self.assertEqual(
            (
                data["tasks"],
                data["open_tasks"],
                data["done_tasks"],
            ),
            (2, 1, 1),
        )

    def test_milestone_limit(self):
        for i in range(50):
            ProjectMilestone.objects.create(
                project=self.project,
                label=f"m{i}",
            )

        self.auth(self.lead)

        response = self.client.post(
            f"/api/projects/{self.project.id}/milestones/",
            {"label": "one more"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
