"""BE-08: automatic activity logging and GET /api/activity/."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from docs.models import Document
from projects.models import Project
from tasks.models import Board, Task, TaskComment
from teams.models import Team, TeamMember
from time_tracking.models import TimeEntry
from users.jwt_utils import make_access_token
from users.models import Role, User, UserRole

from .models import ActivityLog

URL = "/api/activity/"


def make_user(name):
    return User.objects.create(username=name, email=f"{name}@example.test", password_hash="x")


class ActivityTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.lead = make_user("lead")
        self.intern = make_user("intern")
        self.outsider = make_user("outsider")
        self.team = Team.objects.create(name="Alpha", created_by=self.lead)
        TeamMember.objects.create(team=self.team, user=self.lead, role="lead")
        TeamMember.objects.create(team=self.team, user=self.intern, role="intern")
        self.other_team = Team.objects.create(name="Beta", created_by=self.outsider)
        TeamMember.objects.create(team=self.other_team, user=self.outsider, role="lead")
        self.project = Project.objects.create(name="Web", team=self.team, created_by=self.lead)
        self.board = Board.objects.create(name="B", board_type=Board.BOARD_TYPE_TEAM, team=self.team)

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")

    # ---- recording ----

    def test_task_lifecycle_is_logged(self):
        task = Task.objects.create(title="Ship", board=self.board, created_by=self.lead, project=self.project)
        task.status = Task.STATUS_IN_PROGRESS
        task.save()
        task.assigned_to = self.intern
        task.save()
        task.status = Task.STATUS_DONE
        task.save()
        TaskComment.objects.create(task=task, author=self.intern, body="hi")
        types = list(ActivityLog.objects.order_by("id").values_list("activity_type", flat=True))
        self.assertEqual(types, [
            "task_created", "task_status_changed", "task_assigned", "task_completed", "comment_added",
        ])
        log = ActivityLog.objects.get(activity_type="comment_added")
        self.assertEqual(log.team, self.team)
        self.assertEqual(log.project, self.project)
        self.assertEqual(log.actor_role, "Intern")

    def test_api_change_is_attributed_to_the_request_user(self):
        task = Task.objects.create(title="Ship", board=self.board, created_by=self.lead)
        self.auth(self.intern)
        self.client.patch(f"/api/tasks/{task.id}/", {"status": "in_review"}, format="json")
        log = ActivityLog.objects.get(activity_type="task_status_changed")
        self.assertEqual(log.actor, self.intern)

    def test_completed_time_entry_is_logged_once(self):
        start = timezone.now() - timedelta(hours=1)
        entry = TimeEntry.objects.create(user=self.intern, start_time=start, status="running")
        self.assertFalse(ActivityLog.objects.filter(activity_type="time_logged").exists())
        entry.end_time = start + timedelta(minutes=45)
        entry.duration = 45 * 60
        entry.status = "completed"
        entry.save()
        entry.description = "edited"
        entry.save()
        logs = ActivityLog.objects.filter(activity_type="time_logged")
        self.assertEqual(logs.count(), 1)
        self.assertEqual(logs[0].minutes, 45)
        self.assertIsNotNone(logs[0].started_at)

    def test_document_creation_is_logged(self):
        Document.objects.create(title="Notes", owner=self.intern)
        self.assertTrue(ActivityLog.objects.filter(activity_type="doc_created", actor=self.intern).exists())

    # ---- API ----

    def test_requires_auth(self):
        self.assertEqual(self.client.get(URL).status_code, 401)

    def test_lead_sees_team_activity_and_summary(self):
        Task.objects.create(title="A", board=self.board, created_by=self.intern)
        other_board = Board.objects.create(name="X", board_type=Board.BOARD_TYPE_TEAM, team=self.other_team)
        Task.objects.create(title="Hidden", board=other_board, created_by=self.outsider)
        self.auth(self.lead)
        data = self.client.get(URL).json()
        self.assertEqual([r["details"] for r in data["results"]], ["Created task: A"])
        row = data["results"][0]
        self.assertEqual(row["user"]["name"], "intern")
        self.assertEqual(row["team"], {"id": self.team.id, "name": "Alpha"})
        self.assertEqual(data["summary"], {"total": 1, "today": 1, "active_users": 1})

    def test_non_lead_sees_only_own_rows(self):
        Task.objects.create(title="Lead task", board=self.board, created_by=self.lead)
        Task.objects.create(title="Mine", board=self.board, created_by=self.intern)
        self.auth(self.intern)
        details = [r["details"] for r in self.client.get(URL).json()["results"]]
        self.assertEqual(details, ["Created task: Mine"])

    def test_admin_sees_everything(self):
        admin = make_user("admin")
        UserRole.objects.create(user=admin, role=Role.objects.get_or_create(name="admin")[0])
        Task.objects.create(title="A", board=self.board, created_by=self.lead)
        self.auth(admin)
        self.assertEqual(self.client.get(URL).json()["summary"]["total"], 1)

    def test_filters_and_paging(self):
        for i in range(30):
            Task.objects.create(title=f"T{i}", board=self.board, created_by=self.intern, project=self.project)
        self.auth(self.lead)
        data = self.client.get(URL, {"user_id": str(self.intern.id), "type": "task_created",
                                     "project_id": self.project.id, "page_size": 10, "page": 2}).json()
        self.assertEqual(len(data["results"]), 10)
        self.assertEqual(data["pagination"]["count"], 30)
        today = timezone.localdate().isoformat()
        self.assertEqual(self.client.get(URL, {"from": today, "to": today}).json()["summary"]["total"], 30)
        self.assertEqual(self.client.get(URL, {"to": "2000-01-01"}).json()["summary"]["total"], 0)

    def test_bad_filters_are_400(self):
        self.auth(self.lead)
        for params in ({"from": "yesterday"}, {"user_id": "x"}, {"team_id": "1; drop"},
                       {"type": "hack"}, {"from": "2026-02-02", "to": "2026-01-01"}, {"page_size": "big"}):
            self.assertEqual(self.client.get(URL, params).status_code, 400, params)

    def test_read_only(self):
        self.auth(self.lead)
        self.assertEqual(self.client.post(URL, {"details": "fake"}, format="json").status_code, 405)
