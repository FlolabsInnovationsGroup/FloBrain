"""BE-01 GET /api/users/ and BE-10 GET /api/interns/."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from notion_sync.models import NotionMember, NotionTask, NotionTaskPerson
from projects.models import Project
from tasks.models import Board, Task
from teams.models import Team, TeamMember
from time_tracking.models import TimeEntry
from users.jwt_utils import make_access_token
from users.models import Role, User, UserProfile, UserRole


def make_user(name):
    return User.objects.create(username=name, email=f"{name}@example.test", password_hash="x")


class Base(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.lead = make_user("lead")
        self.member = make_user("member")
        self.intern = make_user("intern")
        self.stranger = make_user("stranger")
        self.admin = make_user("admin")
        admin_role, _ = Role.objects.get_or_create(name="admin")
        UserRole.objects.create(user=self.admin, role=admin_role)

        self.team = Team.objects.create(name="Alpha", created_by=self.lead)
        TeamMember.objects.create(team=self.team, user=self.lead, role="lead")
        TeamMember.objects.create(team=self.team, user=self.member, role="member")
        TeamMember.objects.create(team=self.team, user=self.intern, role="intern")
        self.other_team = Team.objects.create(name="Beta", created_by=self.stranger)
        TeamMember.objects.create(team=self.other_team, user=self.stranger, role="member")

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")


class DirectoryTests(Base):
    URL = "/api/users/"

    def names(self, **params):
        response = self.client.get(self.URL, params)
        self.assertEqual(response.status_code, 200, response.content)
        return {row["name"] for row in response.json()["results"]}

    def test_requires_auth(self):
        self.assertEqual(self.client.get(self.URL).status_code, 401)

    def test_member_only_sees_co_members(self):
        self.auth(self.member)
        self.assertEqual(self.names(), {"lead", "member", "intern"})

    def test_lead_and_admin_see_everyone(self):
        self.auth(self.lead)
        self.assertIn("stranger", self.names())
        self.auth(self.admin)
        self.assertIn("stranger", self.names())

    def test_user_without_team_sees_only_self(self):
        loner = make_user("loner")
        self.auth(loner)
        self.assertEqual(self.names(), {"loner"})

    def test_search_team_and_role_filters(self):
        self.auth(self.lead)
        self.assertEqual(self.names(search="inte"), {"intern"})
        self.assertEqual(self.names(team_id=self.team.id, role="intern"), {"intern"})
        self.assertEqual(self.names(role="lead"), {"lead"})

    def test_team_filter_on_team_you_are_not_in_is_404(self):
        self.auth(self.lead)
        self.assertEqual(self.client.get(self.URL, {"team_id": self.other_team.id}).status_code, 404)

    def test_bad_params_are_400(self):
        self.auth(self.lead)
        for params in ({"team_id": "x"}, {"role": "boss"}, {"search": "a" * 101}, {"page": "z"}):
            self.assertEqual(self.client.get(self.URL, params).status_code, 400, params)

    def test_payload_shape_and_paging(self):
        UserProfile.objects.create(user=self.intern, specialization="Backend", designation="Intern Eng")
        NotionMember.objects.create(notion_id="00000000-0000-0000-0000-0000000000a1",
                                    email="intern@example.test", role="Intern", user=self.intern)
        self.auth(self.lead)
        response = self.client.get(self.URL, {"search": "intern"}).json()
        row = response["results"][0]
        self.assertEqual(row["specialization"], "Backend")
        self.assertEqual(row["notion_role"], "Intern")
        self.assertEqual(row["teams"], [{"id": self.team.id, "name": "Alpha", "role": "intern"}])
        self.assertNotIn("password_hash", row)
        self.assertEqual(response["pagination"]["count"], 1)
        page = self.client.get(self.URL, {"page_size": 2}).json()
        self.assertEqual(len(page["results"]), 2)
        self.assertTrue(page["pagination"]["has_next"])


class InternListTests(Base):
    URL = "/api/interns/"

    def test_real_project_hours_specialization_and_tasks(self):
        project = Project.objects.create(name="Website", team=self.team, created_by=self.lead)
        board = Board.objects.create(name="B", board_type=Board.BOARD_TYPE_TEAM, team=self.team)
        Task.objects.create(title="T1", board=board, created_by=self.lead,
                            assigned_to=self.intern, project=project)
        Task.objects.create(title="Done", board=board, created_by=self.lead,
                            assigned_to=self.intern, status=Task.STATUS_DONE)
        UserProfile.objects.create(user=self.intern, specialization="Data")
        now = timezone.now()
        TimeEntry.objects.create(user=self.intern, start_time=now - timedelta(hours=2),
                                 end_time=now - timedelta(minutes=30), duration=5400,
                                 status=TimeEntry.Status.COMPLETED)
        notion_task = NotionTask.objects.create(notion_id="00000000-0000-0000-0000-0000000000b1",
                                                title="Notion task", status="In Progress")
        NotionTaskPerson.objects.create(task=notion_task, email="intern@example.test", relation="assignee")
        NotionMember.objects.create(notion_id="00000000-0000-0000-0000-0000000000a1",
                                    email="intern@example.test", user=self.intern, total_seconds=36000)

        self.auth(self.lead)
        rows = self.client.get(self.URL).json()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["project"], "Website")
        self.assertEqual(row["hours"], 1.5)
        self.assertEqual(row["specialization"], "Data")
        self.assertEqual(row["open_tasks"], 2)  # 1 FloBrain + 1 Notion
        self.assertEqual(row["notion_hours_total"], 10.0)

    def test_project_falls_back_to_team_active_project(self):
        Project.objects.create(name="Done one", team=self.team, created_by=self.lead, status="completed")
        Project.objects.create(name="Active one", team=self.team, created_by=self.lead)
        self.auth(self.lead)
        self.assertEqual(self.client.get(self.URL).json()[0]["project"], "Active one")

    def test_project_membership_takes_precedence_over_task_project(self):
        task_project = Project.objects.create(name="Task project", team=self.team, created_by=self.lead)
        member_project = Project.objects.create(name="Member project", team=self.team, created_by=self.lead)
        member_project.members.add(self.intern)
        board = Board.objects.create(name="B", board_type=Board.BOARD_TYPE_TEAM, team=self.team)
        Task.objects.create(
            title="Assigned work", board=board, created_by=self.lead,
            assigned_to=self.intern, project=task_project,
        )
        self.auth(self.lead)
        row = self.client.get(self.URL).json()[0]
        self.assertEqual(row["project"], "Member project")
        self.assertEqual(row["project_id"], member_project.id)

    def test_scoped_to_my_teams_but_admin_sees_all(self):
        other_intern = make_user("otherintern")
        TeamMember.objects.create(team=self.other_team, user=other_intern, role="intern")
        self.auth(self.member)
        self.assertEqual({r["name"] for r in self.client.get(self.URL).json()}, {"intern"})
        self.auth(self.admin)
        self.assertEqual({r["name"] for r in self.client.get(self.URL).json()}, {"intern", "otherintern"})

    def test_requires_auth(self):
        self.assertEqual(self.client.get(self.URL).status_code, 401)


class ProfileSpecializationTests(Base):
    def test_patch_specialization_sanitised(self):
        self.auth(self.member)
        response = self.client.patch("/api/profile/", {"specialization": "<b>ML</b><script>x</script>"},
                                     format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["specialization"], "ML")
        self.assertEqual(UserProfile.objects.get(user=self.member).specialization, "ML")
