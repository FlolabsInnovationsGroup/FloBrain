"""
BE-02/BE-03 (task project, project manager, assignees, sections) and the
completion tracking that now also covers team boards.
"""
from django.test import TestCase
from rest_framework.test import APIClient

from projects.models import Project
from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import User

from .models import Board, Task


def make_user(name):
    return User.objects.create(username=name, email=f"{name}@example.test", password_hash="x")


class TaskV2FieldsTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.lead = make_user("lead")
        self.member = make_user("member")
        self.intern = make_user("intern")
        self.outsider = make_user("outsider")

        self.team = Team.objects.create(name="Alpha", created_by=self.lead)
        TeamMember.objects.create(team=self.team, user=self.lead, role="lead")
        TeamMember.objects.create(team=self.team, user=self.member, role="member")
        TeamMember.objects.create(team=self.team, user=self.intern, role="intern")
        self.other_team = Team.objects.create(name="Beta", created_by=self.outsider)
        TeamMember.objects.create(team=self.other_team, user=self.outsider, role="lead")

        self.project = Project.objects.create(name="Website", team=self.team, created_by=self.lead)
        self.foreign_project = Project.objects.create(
            name="Other", team=self.other_team, created_by=self.outsider
        )
        self.create_url = f"/api/tasks/teams/{self.team.id}/tasks/"

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")

    def full_payload(self, **overrides):
        payload = {
            "title": "Ship onboarding",
            "description": "Do it",
            "priority": "high",
            "due_date": "2026-12-20",
            "project_id": self.project.id,
            "project_manager_id": str(self.lead.id),
            "assignee_ids": [str(self.intern.id), str(self.member.id)],
            "sections": {
                "objective": "Onboard interns",
                "context": "New cohort",
                "requirements": ["Docs", "Access"],
                "steps": ["Draft", "Review"],
                "deliverables": ["Guide"],
                "acceptance_criteria": ["Approved by lead"],
            },
        }
        payload.update(overrides)
        return payload

    # ---- create ----

    def test_lead_creates_team_task_with_all_v2_fields(self):
        self.auth(self.lead)
        response = self.client.post(self.create_url, self.full_payload(), format="json")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["project_info"], {"id": self.project.id, "name": "Website"})
        self.assertEqual(data["project_manager_info"]["id"], str(self.lead.id))
        self.assertEqual({a["id"] for a in data["assignees_info"]},
                         {str(self.intern.id), str(self.member.id)})
        self.assertEqual(data["created_by_user"], {"id": str(self.lead.id), "name": "lead"})
        self.assertEqual(data["sections"]["steps"], ["Draft", "Review"])
        task = Task.objects.get(id=data["id"])
        self.assertEqual(task.assigned_to, self.intern)  # primary = first assignee

    def test_assignees_see_task_in_assigned_to_me(self):
        self.auth(self.lead)
        task_id = self.client.post(self.create_url, self.full_payload(), format="json").json()["id"]
        self.auth(self.member)  # second assignee, not the primary
        ids = [t["id"] for t in self.client.get("/api/tasks/assigned-to-me/").json()]
        self.assertIn(task_id, ids)

    def test_project_from_another_team_is_rejected(self):
        self.auth(self.lead)
        response = self.client.post(
            self.create_url, self.full_payload(project_id=self.foreign_project.id), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("project_id", response.json())

    def test_assignee_outside_team_is_rejected(self):
        self.auth(self.lead)
        response = self.client.post(
            self.create_url, self.full_payload(assignee_ids=[str(self.outsider.id)]), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("assignee_ids", response.json())

    def test_unknown_assignee_and_bad_uuid_rejected(self):
        self.auth(self.lead)
        response = self.client.post(
            self.create_url,
            self.full_payload(assignee_ids=["00000000-0000-0000-0000-000000000001"]),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        response = self.client.post(self.create_url, self.full_payload(assignee_ids=["nope"]), format="json")
        self.assertEqual(response.status_code, 400)

    def test_member_cannot_assign_others_but_can_assign_self(self):
        self.auth(self.member)
        response = self.client.post(
            self.create_url, self.full_payload(project_manager_id=None,
                                               assignee_ids=[str(self.intern.id)]), format="json"
        )
        self.assertEqual(response.status_code, 403)
        payload = self.full_payload(assignee_ids=[str(self.member.id)])
        payload.pop("project_manager_id")
        response = self.client.post(self.create_url, payload, format="json")
        self.assertEqual(response.status_code, 201, response.content)

    def test_member_cannot_set_project_manager(self):
        self.auth(self.member)
        payload = self.full_payload(assignee_ids=[])
        response = self.client.post(self.create_url, payload, format="json")
        self.assertEqual(response.status_code, 403)

    def test_sections_are_validated_and_sanitised(self):
        self.auth(self.lead)
        response = self.client.post(
            self.create_url, self.full_payload(sections={"hack": "x"}), format="json"
        )
        self.assertEqual(response.status_code, 400)
        response = self.client.post(
            self.create_url, self.full_payload(sections={"steps": "not a list"}), format="json"
        )
        self.assertEqual(response.status_code, 400)
        response = self.client.post(
            self.create_url,
            self.full_payload(
                title="<b>Bold</b> title<script>alert(1)</script>",
                sections={"objective": '<img src=x onerror="alert(1)">Goal',
                          "steps": ["<script>x</script>Step"]},
            ),
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["title"], "Bold title")
        self.assertEqual(data["sections"]["objective"], "Goal")
        self.assertEqual(data["sections"]["steps"], ["Step"])

    def test_client_cannot_set_board_or_creator(self):
        self.auth(self.lead)
        response = self.client.post(
            self.create_url, self.full_payload(created_by=str(self.outsider.id)), format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_title_required_and_length_limited(self):
        self.auth(self.lead)
        self.assertEqual(self.client.post(self.create_url, {"title": ""}, format="json").status_code, 400)
        self.assertEqual(self.client.post(self.create_url, {}, format="json").status_code, 400)
        self.assertEqual(
            self.client.post(self.create_url, {"title": "x" * 256}, format="json").status_code, 400
        )

    def test_personal_task_with_project_of_my_team(self):
        self.auth(self.member)
        response = self.client.post(
            "/api/tasks/personal/tasks/", {"title": "Mine", "project_id": self.project.id}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        response = self.client.post(
            "/api/tasks/personal/tasks/", {"title": "Mine", "project_id": self.foreign_project.id},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_unauthenticated_create_is_401(self):
        self.assertEqual(self.client.post(self.create_url, {"title": "x"}, format="json").status_code, 401)

    # ---- PATCH /api/tasks/{id}/ ----

    def _team_task(self, **kwargs):
        board, _ = Board.objects.get_or_create(team=self.team, board_type=Board.BOARD_TYPE_TEAM,
                                               defaults={"name": "Alpha Board"})
        return Task.objects.create(title="T", board=board, created_by=self.lead, **kwargs)

    def test_patch_updates_v2_fields(self):
        task = self._team_task()
        self.auth(self.lead)
        response = self.client.patch(
            f"/api/tasks/{task.id}/",
            {"project_id": self.project.id, "assignee_ids": [str(self.member.id)],
             "sections": {"objective": "New"}},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["project"], self.project.id)
        self.assertEqual(data["assigned_to"], str(self.member.id))
        self.assertEqual(data["sections"], {"objective": "New"})

    def test_patch_clears_project_and_assignees(self):
        task = self._team_task(project=self.project, assigned_to=self.member)
        task.assignees.set([self.member])
        self.auth(self.lead)
        response = self.client.patch(
            f"/api/tasks/{task.id}/", {"project_id": None, "assignee_ids": []}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        task.refresh_from_db()
        self.assertIsNone(task.project)
        self.assertIsNone(task.assigned_to)
        self.assertEqual(task.assignees.count(), 0)

    def test_patch_by_outsider_is_404(self):
        task = self._team_task()
        self.auth(self.outsider)
        self.assertEqual(
            self.client.patch(f"/api/tasks/{task.id}/", {"title": "x"}, format="json").status_code, 404
        )

    def test_member_can_add_and_remove_only_themselves(self):
        task = self._team_task()
        task.assignees.set([self.intern])
        self.auth(self.member)
        ok = self.client.patch(
            f"/api/tasks/{task.id}/",
            {"assignee_ids": [str(self.intern.id), str(self.member.id)]}, format="json",
        )
        self.assertEqual(ok.status_code, 200, ok.content)
        removing_other = self.client.patch(
            f"/api/tasks/{task.id}/", {"assignee_ids": [str(self.member.id)]}, format="json"
        )
        self.assertEqual(removing_other.status_code, 403)

    def test_patch_done_records_completion_and_reopen_clears_it(self):
        task = self._team_task()
        self.auth(self.member)
        self.client.patch(f"/api/tasks/{task.id}/", {"status": "done"}, format="json")
        task.refresh_from_db()
        self.assertEqual(task.completed_by, self.member)
        self.assertIsNotNone(task.completed_at)
        self.client.patch(f"/api/tasks/{task.id}/", {"status": "todo"}, format="json")
        task.refresh_from_db()
        self.assertIsNone(task.completed_by)
        self.assertIsNone(task.completed_at)

    def test_team_board_patch_now_records_completion(self):
        task = self._team_task()
        self.auth(self.member)
        response = self.client.patch(
            f"/api/tasks/teams/{self.team.id}/tasks/{task.id}/", {"status": "done"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        task.refresh_from_db()
        self.assertEqual(task.completed_by, self.member)

    def test_create_as_done_records_completion(self):
        self.auth(self.lead)
        response = self.client.post(self.create_url, {"title": "Done already", "status": "done"},
                                    format="json")
        self.assertEqual(response.status_code, 201)
        self.assertIsNotNone(Task.objects.get(id=response.json()["id"]).completed_at)

    def test_detail_includes_created_by_user(self):
        task = self._team_task()
        self.auth(self.member)
        data = self.client.get(f"/api/tasks/{task.id}/").json()
        self.assertEqual(data["created_by_user"], {"id": str(self.lead.id), "name": "lead"})

    # ---- BE-02 project task counts ----

    def test_team_detail_project_task_counts(self):
        self._team_task(project=self.project)
        self._team_task(project=self.project, status=Task.STATUS_DONE)
        self._team_task()  # no project
        self.auth(self.lead)
        projects = self.client.get(f"/api/teams/{self.team.id}/").json()["projects"]
        website = next(p for p in projects if p["id"] == self.project.id)
        self.assertEqual(website["active_tasks"], 1)
        self.assertEqual(website["closed_tasks"], 1)

    def test_deleting_project_keeps_tasks(self):
        task = self._team_task(project=self.project)
        self.project.delete()
        task.refresh_from_db()
        self.assertIsNone(task.project)
