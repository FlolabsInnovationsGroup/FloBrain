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
    return User.objects.create(username=name, email=f"{name}@example.test", password_hash="x")


class ProjectApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.lead = make_user("lead")
        self.member = make_user("member")
        self.intern = make_user("intern")
        self.outsider = make_user("outsider")
        self.team = Team.objects.create(name="Design", created_by=self.lead)
        TeamMember.objects.create(team=self.team, user=self.lead, role="lead")
        TeamMember.objects.create(team=self.team, user=self.member, role="member")
        TeamMember.objects.create(team=self.team, user=self.intern, role="intern")
        self.other_team = Team.objects.create(name="Other", created_by=self.outsider)
        TeamMember.objects.create(team=self.other_team, user=self.outsider, role="lead")
        self.project = Project.objects.create(
            name="FloHealth", team=self.team, team_lead=self.lead, created_by=self.lead,
            status="at_risk", target_date=timezone.localdate() + timedelta(days=30),
        )
        self.hidden = Project.objects.create(name="Hidden", team=self.other_team, created_by=self.outsider)

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")

    def payload(self, **overrides):
        data = {
            "name": "New Project",
            "team_id": self.team.id,
            "team_lead_id": str(self.member.id),
            "status": "on_track",
            "priority": "high",
            "description": "Build it",
            "project_type": "Product (MVP)",
            "target_date": (timezone.localdate() + timedelta(days=10)).isoformat(),
            "member_ids": [str(self.intern.id), str(self.member.id)],
        }
        data.update(overrides)
        return data

    # ---- list ----

    def test_list_requires_auth_and_is_scoped(self):
        self.assertEqual(self.client.get("/api/projects/").status_code, 401)
        self.auth(self.member)
        response = self.client.get("/api/projects/").json()
        rows = response["results"]
        self.assertEqual([r["name"] for r in rows], ["FloHealth"])
        row = rows[0]
        self.assertEqual(row["status"], "at_risk")  # raw value, not the label
        self.assertEqual(row["status_label"], "At Risk")
        self.assertEqual(row["team_lead"], "lead")
        self.assertEqual(row["interns"], 1)
        self.assertEqual(row["members"], [])
        self.assertEqual((row["active_tasks"], row["closed_tasks"]), (0, 0))
        self.assertEqual(response["pagination"]["count"], 1)

    def test_list_filters(self):
        self.auth(self.member)
        self.assertEqual(
            self.client.get("/api/projects/", {"status": "completed"}).json()["results"], []
        )
        self.assertEqual(
            len(self.client.get("/api/projects/", {"search": "flo"}).json()["results"]), 1
        )
        self.assertEqual(
            self.client.get("/api/projects/", {"search": "Design"}).json()["results"], []
        )
        self.assertEqual(
            self.client.get("/api/projects/", {"team_id": self.other_team.id}).status_code, 404
        )
        for params in ({"status": "x"}, {"team_id": "a"}, {"search": "s" * 101}):
            self.assertEqual(self.client.get("/api/projects/", params).status_code, 400, params)

    def test_list_paginates(self):
        Project.objects.create(name="Second", team=self.team, created_by=self.lead)
        Project.objects.create(name="Third", team=self.team, created_by=self.lead)
        self.auth(self.member)
        response = self.client.get("/api/projects/", {"page": 2, "page_size": 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 1)
        self.assertEqual(response.json()["pagination"]["count"], 3)
        self.assertTrue(response.json()["pagination"]["has_next"])

    def test_admin_sees_all(self):
        admin = make_user("admin")
        UserRole.objects.create(user=admin, role=Role.objects.get_or_create(name="admin")[0])
        self.auth(admin)
        self.assertEqual(len(self.client.get("/api/projects/").json()["results"]), 2)

    # ---- create ----

    def test_lead_creates_project_with_all_fields(self):
        self.auth(self.lead)
        response = self.client.post("/api/projects/", self.payload(), format="json")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["priority"], "high")
        self.assertEqual(data["description"], "Build it")
        self.assertEqual(data["project_type"], "Product (MVP)")
        self.assertEqual(data["team_lead_id"], str(self.member.id))
        self.assertEqual({m["id"] for m in data["members"]}, {str(self.intern.id), str(self.member.id)})
        self.assertEqual(data["interns"], 1)
        self.assertEqual(Project.objects.get(id=data["id"]).created_by, self.lead)

    def test_member_cannot_create(self):
        self.auth(self.member)
        self.assertEqual(self.client.post("/api/projects/", self.payload(), format="json").status_code, 403)

    def test_team_you_are_not_in_looks_missing(self):
        self.auth(self.lead)
        response = self.client.post("/api/projects/", self.payload(team_id=self.other_team.id), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"team_id": ["Team not found."]})
        response = self.client.post("/api/projects/", self.payload(team_id=99999), format="json")
        self.assertEqual(response.json(), {"team_id": ["Team not found."]})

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
            response = self.client.post("/api/projects/", self.payload(**overrides), format="json")
            self.assertEqual(response.status_code, 400, overrides)
        self.assertEqual(Project.objects.count(), 2)

    def test_text_is_sanitised(self):
        self.auth(self.lead)
        response = self.client.post("/api/projects/", self.payload(
            name="<b>Clean</b> name", description='<img src=x onerror="alert(1)">Desc'
        ), format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["name"], "Clean name")
        self.assertEqual(response.json()["description"], "Desc")

    # ---- detail / edit / delete ----

    def test_detail_and_404_for_other_teams(self):
        self.auth(self.member)
        data = self.client.get(f"/api/projects/{self.project.id}/").json()
        self.assertEqual(data["name"], "FloHealth")
        self.assertFalse(data["can_edit"])
        self.assertEqual(data["members"], [])
        self.assertEqual((data["active_tasks"], data["closed_tasks"]), (0, 0))
        self.assertEqual(self.client.get(f"/api/projects/{self.hidden.id}/").status_code, 404)

    def test_edit_rules(self):
        self.auth(self.member)
        self.assertEqual(
            self.client.patch(f"/api/projects/{self.project.id}/", {"name": "X"}, format="json").status_code, 403
        )
        self.auth(self.lead)
        response = self.client.patch(
            f"/api/projects/{self.project.id}/",
            {"status": "completed", "priority": "low", "target_date": "2020-01-01"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)  # past date allowed on edit
        self.assertEqual(response.json()["status"], "completed")
        self.assertEqual(
            self.client.patch(f"/api/projects/{self.project.id}/", {"team_id": self.other_team.id},
                              format="json").status_code,
            400,
        )

    def test_assigned_project_lead_cannot_edit_without_team_lead_or_creator_rights(self):
        self.project.team_lead = self.member
        self.project.save()
        self.auth(self.member)
        detail = self.client.get(f"/api/projects/{self.project.id}/").json()
        self.assertTrue(detail["can_edit"])
        self.assertFalse(detail["can_delete"])
        self.assertEqual(
            self.client.patch(f"/api/projects/{self.project.id}/", {"name": "Renamed"}, format="json").status_code,
            403,
        )
        self.auth(self.lead)
        self.assertEqual(self.client.delete(f"/api/projects/{self.project.id}/").status_code, 204)

    def test_project_creator_can_edit(self):
        self.project.created_by = self.member
        self.project.team_lead = self.lead
        self.project.save()
        self.auth(self.member)
        response = self.client.patch(
            f"/api/projects/{self.project.id}/", {"name": "Creator update"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["name"], "Creator update")
        self.auth(self.lead)
        self.assertTrue(self.client.get(f"/api/projects/{self.project.id}/").json()["can_delete"])
        self.auth(self.lead)
        self.assertEqual(self.client.delete(f"/api/projects/{self.project.id}/").status_code, 204)

    # ---- goals, milestones, timeline, progress ----

    def test_goals_and_milestones(self):
        self.auth(self.lead)
        base = f"/api/projects/{self.project.id}"
        goal = self.client.post(f"{base}/goals/", {"label": "Finalize scope"}, format="json").json()
        self.assertFalse(goal["done"])
        toggled = self.client.patch(f"{base}/goals/{goal['id']}/", {"done": True}, format="json").json()
        self.assertTrue(toggled["done"])

        today = timezone.localdate()
        for label, progress, days in (("Discovery", 100, -30), ("Prototype", 60, 10), ("Launch", 0, 40)):
            response = self.client.post(f"{base}/milestones/", {
                "label": label, "progress": progress, "target_date": (today + timedelta(days=days)).isoformat(),
            }, format="json")
            self.assertEqual(response.status_code, 201, response.content)

        data = self.client.get(f"{base}/").json()
        self.assertEqual([g["label"] for g in data["goals"]], ["Finalize scope"])
        self.assertEqual([s["state"] for s in data["timeline"]], ["done", "current", "upcoming"])
        self.assertEqual(data["progress"], 53)  # (100 + 60 + 0) / 3

        self.assertEqual(
            self.client.post(f"{base}/milestones/", {"label": "x", "progress": 101}, format="json").status_code, 400
        )
        self.auth(self.member)
        self.assertEqual(self.client.post(f"{base}/goals/", {"label": "x"}, format="json").status_code, 403)
        self.auth(self.outsider)
        self.assertEqual(self.client.post(f"{base}/goals/", {"label": "x"}, format="json").status_code, 404)

    def test_goal_of_other_project_is_404(self):
        goal = ProjectGoal.objects.create(project=self.hidden, label="secret")
        self.auth(self.lead)
        response = self.client.patch(f"/api/projects/{self.project.id}/goals/{goal.id}/", {"done": True},
                                     format="json")
        self.assertEqual(response.status_code, 404)

    def test_progress_from_tasks_when_no_milestones(self):
        board = Board.objects.create(name="B", board_type=Board.BOARD_TYPE_TEAM, team=self.team)
        Task.objects.create(title="a", board=board, created_by=self.lead, project=self.project, status="done")
        Task.objects.create(title="b", board=board, created_by=self.lead, project=self.project)
        self.auth(self.lead)
        data = self.client.get(f"/api/projects/{self.project.id}/").json()
        self.assertEqual(data["progress"], 50)
        self.assertEqual((data["tasks"], data["open_tasks"], data["done_tasks"]), (2, 1, 1))
        self.assertEqual((data["active_tasks"], data["closed_tasks"]), (1, 1))

    def test_milestone_limit(self):
        for i in range(50):
            ProjectMilestone.objects.create(project=self.project, label=f"m{i}")
        self.auth(self.lead)
        response = self.client.post(f"/api/projects/{self.project.id}/milestones/", {"label": "one more"},
                                    format="json")
        self.assertEqual(response.status_code, 400)
