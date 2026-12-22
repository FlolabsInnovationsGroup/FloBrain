"""Deliverable review workflow, Brainwriting ideas, V2 list fields and status aliases."""
import shutil
import tempfile
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from projects.models import Project
from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import User

from .models import Board, Task, TaskIdea, TaskSubmission, TaskSubmissionFile

MEDIA = tempfile.mkdtemp(prefix="flobrain-review-media-")
PDF = b"%PDF-1.4\n%%EOF"


def make_user(name):
    return User.objects.create(username=name, email=f"{name}@example.test", password_hash="x")


@override_settings(MEDIA_ROOT=MEDIA)
class Base(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.client = APIClient()
        self.lead = make_user("lead")
        self.intern = make_user("intern")
        self.other_intern = make_user("other")
        self.outsider = make_user("outsider")
        self.team = Team.objects.create(name="Design", created_by=self.lead)
        TeamMember.objects.create(team=self.team, user=self.lead, role="lead")
        TeamMember.objects.create(team=self.team, user=self.intern, role="intern")
        TeamMember.objects.create(team=self.team, user=self.other_intern, role="intern")
        self.project = Project.objects.create(name="FloHealth", team=self.team, created_by=self.lead)
        self.board = Board.objects.create(name="B", board_type=Board.BOARD_TYPE_TEAM, team=self.team)
        self.task = Task.objects.create(
            title="Handoff notes", board=self.board, created_by=self.lead,
            assigned_to=self.intern, project=self.project, status=Task.STATUS_IN_PROGRESS,
        )
        self.task.assignees.set([self.intern])
        self.url = f"/api/tasks/{self.task.id}/submission/"

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")

    def submit(self, **overrides):
        body = {"deliverable_url": "notion.so/handoff", "note": "First pass", "deliverable_kind": "Notion doc"}
        body.update(overrides)
        return self.client.post(self.url, body, format="json")


class WorkflowTests(Base):
    def test_initial_state(self):
        self.auth(self.intern)
        data = self.client.get(self.url).json()
        self.assertEqual(data["workflow_status"], "in_progress")
        self.assertEqual(data["reviewer"]["id"], str(self.lead.id))
        self.assertTrue(data["can_submit"])
        self.assertFalse(data["can_review"])

    def test_full_cycle(self):
        self.auth(self.intern)
        response = self.submit()
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["workflow_status"], "in_review")
        self.assertEqual(data["current"]["deliverable_url"], "https://notion.so/handoff")
        self.assertEqual(data["version"], 1)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.STATUS_IN_REVIEW)

        # Editing while in review keeps the version.
        self.assertEqual(self.submit(note="Better pass").json()["version"], 1)

        self.auth(self.lead)
        self.assertTrue(self.client.get(self.url).json()["can_review"])
        response = self.client.post(f"{self.url}review/", {
            "decision": "changes_requested", "message": "Please fix:",
            "requested_changes": ["Add spacing examples", "<script>x</script>List deprecations"],
        }, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        current = response.json()["current"]
        self.assertEqual(response.json()["workflow_status"], "changes_requested")
        self.assertEqual(current["review"]["requested_changes"], ["Add spacing examples", "List deprecations"])
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.STATUS_IN_PROGRESS)

        self.auth(self.intern)
        data = self.submit(note="Fixed").json()
        self.assertEqual(data["version"], 2)
        self.assertEqual(data["previous"]["version"], 1)
        self.assertEqual(data["previous"]["review"]["decision"], "changes_requested")

        self.auth(self.lead)
        data = self.client.post(f"{self.url}review/", {"decision": "approved", "message": "Great"},
                                format="json").json()
        self.assertEqual(data["workflow_status"], "approved")
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.STATUS_DONE)
        self.assertEqual(self.task.completed_by, self.intern)  # credited to the submitter

        self.auth(self.intern)
        self.assertEqual(self.submit().status_code, 409)

    def test_only_assignees_submit(self):
        self.auth(self.other_intern)
        self.assertEqual(self.submit().status_code, 403)
        self.auth(self.outsider)
        self.assertEqual(self.submit().status_code, 404)
        self.client.credentials()
        self.assertEqual(self.submit().status_code, 401)

    def test_submitter_cannot_review_own_work(self):
        self.task.project_manager = self.intern
        self.task.save()
        self.auth(self.intern)
        self.submit()
        response = self.client.post(f"{self.url}review/", {"decision": "approved"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_non_reviewer_and_nothing_to_review(self):
        self.auth(self.lead)
        self.assertEqual(
            self.client.post(f"{self.url}review/", {"decision": "approved"}, format="json").status_code, 409
        )
        self.auth(self.intern)
        self.submit()
        self.auth(self.other_intern)
        self.assertEqual(
            self.client.post(f"{self.url}review/", {"decision": "approved"}, format="json").status_code, 403
        )

    def test_validation(self):
        self.auth(self.intern)
        for overrides in ({"deliverable_url": ""}, {"note": ""}, {"deliverable_url": "javascript:alert(1)"},
                          {"deliverable_url": "ftp://x.example"}, {"note": "<script>x</script>"},
                          {"deliverable_url": "localhost:8000:evil"}, {"deliverable_url": "data:text/html,x"}):
            self.assertEqual(self.submit(**overrides).status_code, 400, overrides)
        self.submit()
        self.auth(self.lead)
        response = self.client.post(f"{self.url}review/", {"decision": "changes_requested"}, format="json")
        self.assertEqual(response.status_code, 400)
        response = self.client.post(f"{self.url}review/", {"decision": "maybe"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_draft_then_submit_with_files(self):
        self.auth(self.intern)
        response = self.client.put(f"{self.url}draft/", {"note": "wip"}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.client.get(self.url).json()["draft"]["note"], "wip")

        response = self.client.post(self.url, {
            "deliverable_url": "https://figma.com/file/x", "note": "done",
            "files": [SimpleUploadedFile("spec.pdf", PDF, "application/pdf")],
        }, format="multipart")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertIsNone(data["draft"])  # the draft became version 1
        file_info = data["current"]["files"][0]
        self.assertEqual(file_info["name"], "spec.pdf")

        download = self.client.get(file_info["download_url"])
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download["X-Content-Type-Options"], "nosniff")
        self.auth(self.outsider)
        self.assertEqual(self.client.get(file_info["download_url"]).status_code, 404)

    def test_bad_file_rejected(self):
        self.auth(self.intern)
        response = self.client.post(self.url, {
            "deliverable_url": "https://x.example", "note": "n",
            "files": [SimpleUploadedFile("evil.html", b"<script>", "text/html")],
        }, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(TaskSubmission.objects.exists())

    def test_other_users_draft_files_are_private(self):
        draft = TaskSubmission.objects.create(task=self.task, submitted_by=self.intern)
        stored = TaskSubmissionFile.objects.create(
            submission=draft, file=SimpleUploadedFile("a.pdf", PDF), original_name="a.pdf",
            content_type="application/pdf", size=len(PDF),
        )
        self.auth(self.lead)
        self.assertEqual(self.client.get(f"{self.url}files/{stored.id}/").status_code, 404)


class IdeaTests(Base):
    def test_ideas(self):
        url = f"/api/tasks/{self.task.id}/ideas/"
        self.auth(self.intern)
        response = self.client.post(url, {"body": "<b>Try</b> dark mode"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["body"], "Try dark mode")
        self.assertEqual(len(self.client.get(url).json()), 1)
        idea_id = response.json()["id"]
        self.auth(self.other_intern)
        self.assertEqual(self.client.delete(f"{url}{idea_id}/").status_code, 403)
        self.auth(self.lead)
        self.assertEqual(self.client.delete(f"{url}{idea_id}/").status_code, 204)
        self.assertFalse(TaskIdea.objects.exists())
        self.auth(self.outsider)
        self.assertEqual(self.client.get(url).status_code, 404)


class ListFieldTests(Base):
    def test_assigned_list_has_v2_fields(self):
        self.task.due_date = timezone.localdate() - timedelta(days=1)
        self.task.save()
        self.auth(self.intern)
        row = self.client.get("/api/tasks/assigned-to-me/").json()[0]
        self.assertEqual(row["team_info"], {"id": self.team.id, "name": "Design"})
        self.assertEqual(row["project_info"], {"id": self.project.id, "name": "FloHealth"})
        self.assertEqual(row["created_by_user"]["name"], "lead")
        self.assertEqual(row["ui_status"], "overdue")
        self.assertEqual(row["status"], Task.STATUS_IN_PROGRESS)  # unchanged legacy field

    def test_ui_status_values(self):
        from .serializers import ui_status

        cases = {
            Task.STATUS_DONE: "completed", Task.STATUS_BLOCKED: "inactive",
            Task.STATUS_IN_REVIEW: "active", Task.STATUS_TODO: "pending", Task.STATUS_BACKLOG: "pending",
        }
        for stored, expected in cases.items():
            self.task.status = stored
            self.assertEqual(ui_status(self.task), expected)

    def test_patch_accepts_ui_status_aliases(self):
        self.auth(self.lead)
        response = self.client.patch(f"/api/tasks/{self.task.id}/", {"status": "completed"}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.STATUS_DONE)
        response = self.client.patch(f"/api/tasks/{self.task.id}/", {"status": "overdue"}, format="json")
        self.assertEqual(response.status_code, 400)
