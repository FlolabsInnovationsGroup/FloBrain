"""BE-04 resources, BE-05 progress updates (+ file security), BE-06 comment kinds."""
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import User

from .models import Board, Task, TaskComment, TaskProgressUpdate, TaskResource, TaskUpdateAttachment

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32

MEDIA = tempfile.mkdtemp(prefix="flobrain-test-media-")


def make_user(name):
    return User.objects.create(username=name, email=f"{name}@example.test", password_hash="x")


@override_settings(MEDIA_ROOT=MEDIA, TASK_UPDATE_FILE_MAX_BYTES=1024, TASK_UPDATE_MAX_FILES=2)
class CollabBase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.client = APIClient()
        self.lead = make_user("lead")
        self.member = make_user("member")
        self.other_member = make_user("other")
        self.outsider = make_user("outsider")
        self.team = Team.objects.create(name="Alpha", created_by=self.lead)
        for user, role in ((self.lead, "lead"), (self.member, "member"), (self.other_member, "member")):
            TeamMember.objects.create(team=self.team, user=user, role=role)
        board = Board.objects.create(name="Alpha Board", board_type=Board.BOARD_TYPE_TEAM, team=self.team)
        self.task = Task.objects.create(title="Task", board=board, created_by=self.lead)

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")


class ResourceTests(CollabBase):
    def url(self, rid=None):
        base = f"/api/tasks/{self.task.id}/resources/"
        return f"{base}{rid}/" if rid else base

    def test_member_adds_and_lists_resource(self):
        self.auth(self.member)
        response = self.client.post(
            self.url(), {"title": "Spec", "url": "https://example.com/spec", "notes": "v2"}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["created_by"]["id"], str(self.member.id))
        listed = self.client.get(self.url()).json()
        self.assertEqual([r["title"] for r in listed], ["Spec"])

    def test_dangerous_urls_rejected(self):
        self.auth(self.member)
        for bad in ("javascript:alert(1)", "data:text/html,x", "//evil.example/x", "not a url"):
            response = self.client.post(self.url(), {"title": "x", "url": bad}, format="json")
            self.assertEqual(response.status_code, 400, bad)
        self.assertFalse(TaskResource.objects.exists())

    def test_title_and_notes_are_sanitised(self):
        self.auth(self.member)
        response = self.client.post(
            self.url(),
            {"title": "<script>alert(1)</script>Doc", "url": "https://x.example",
             "notes": "<img src=x onerror=alert(1)>note"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["title"], "Doc")
        self.assertEqual(response.json()["notes"], "note")

    def test_outsider_gets_404_and_anonymous_401(self):
        self.auth(self.outsider)
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        self.client.credentials()
        self.assertEqual(self.client.get(self.url()).status_code, 401)

    def test_delete_rules(self):
        resource = TaskResource.objects.create(task=self.task, title="a", url="https://a.example",
                                               created_by=self.member)
        self.auth(self.other_member)
        self.assertEqual(self.client.delete(self.url(resource.id)).status_code, 403)
        self.auth(self.lead)
        self.assertEqual(self.client.delete(self.url(resource.id)).status_code, 204)

    def test_resource_of_other_task_is_404(self):
        other_task = Task.objects.create(title="Other", board=self.task.board, created_by=self.lead)
        resource = TaskResource.objects.create(task=other_task, title="a", url="https://a.example",
                                               created_by=self.member)
        self.auth(self.member)
        self.assertEqual(self.client.delete(self.url(resource.id)).status_code, 404)


class ProgressUpdateTests(CollabBase):
    def url(self, uid=None):
        base = f"/api/tasks/{self.task.id}/updates/"
        return f"{base}{uid}/" if uid else base

    def test_json_update_without_files(self):
        self.auth(self.member)
        response = self.client.post(
            self.url(), {"progress": "Half done", "next_steps": "Tests", "percent_complete": 50}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["percent_complete"], 50)
        self.assertEqual(len(self.client.get(self.url()).json()), 1)

    def test_validation(self):
        self.auth(self.member)
        self.assertEqual(self.client.post(self.url(), {}, format="json").status_code, 400)
        self.assertEqual(
            self.client.post(self.url(), {"progress": "x", "percent_complete": 101}, format="json").status_code,
            400,
        )
        self.assertEqual(
            self.client.post(self.url(), {"progress": "<script>x</script>"}, format="json").status_code, 400
        )

    def test_upload_and_authenticated_download(self):
        self.auth(self.member)
        response = self.client.post(
            self.url(),
            {"progress": "Report", "files": [SimpleUploadedFile("report.pdf", PDF, "application/pdf")]},
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.content)
        file_info = response.json()["files"][0]
        self.assertEqual(file_info["name"], "report.pdf")
        self.assertNotIn("/media/", file_info["download_url"])

        attachment = TaskUpdateAttachment.objects.get()
        self.assertNotIn("report", attachment.file.name)  # random storage name

        download = self.client.get(file_info["download_url"])
        self.assertEqual(download.status_code, 200)
        self.assertEqual(b"".join(download.streaming_content), PDF)
        self.assertEqual(download["Content-Type"], "application/pdf")
        self.assertEqual(download["X-Content-Type-Options"], "nosniff")
        self.assertIn("attachment", download["Content-Disposition"])

        self.auth(self.outsider)
        self.assertEqual(self.client.get(file_info["download_url"]).status_code, 404)
        self.client.credentials()
        self.assertEqual(self.client.get(file_info["download_url"]).status_code, 401)

    def test_rejects_disallowed_spoofed_large_and_too_many_files(self):
        self.auth(self.member)
        cases = [
            SimpleUploadedFile("evil.html", b"<script>alert(1)</script>", "text/html"),
            SimpleUploadedFile("evil.svg", b"<svg onload=alert(1)>", "image/svg+xml"),
            SimpleUploadedFile("fake.pdf", b"<script>alert(1)</script>", "application/pdf"),
            SimpleUploadedFile("big.pdf", PDF + b"x" * 2048, "application/pdf"),
            SimpleUploadedFile("bin.txt", b"abc\x00def", "text/plain"),
            SimpleUploadedFile("empty.png", b"", "image/png"),
        ]
        for upload in cases:
            response = self.client.post(self.url(), {"progress": "x", "files": [upload]}, format="multipart")
            self.assertEqual(response.status_code, 400, upload.name)
        files = [SimpleUploadedFile(f"{i}.png", PNG, "image/png") for i in range(3)]
        response = self.client.post(self.url(), {"progress": "x", "files": files}, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(TaskProgressUpdate.objects.exists())

    def test_path_traversal_filename_is_neutralised(self):
        self.auth(self.member)
        response = self.client.post(
            self.url(),
            {"progress": "x", "files": [SimpleUploadedFile("../../etc/passwd.txt", b"hello", "text/plain")]},
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.content)
        attachment = TaskUpdateAttachment.objects.get()
        self.assertEqual(attachment.original_name, "passwd.txt")
        self.assertTrue(attachment.file.name.startswith(f"task_updates/{self.task.id}/"))

    def test_delete_rules(self):
        update = TaskProgressUpdate.objects.create(task=self.task, author=self.member, progress="p")
        self.auth(self.other_member)
        self.assertEqual(self.client.delete(self.url(update.id)).status_code, 403)
        self.auth(self.member)
        self.assertEqual(self.client.delete(self.url(update.id)).status_code, 204)


class CommentKindTests(CollabBase):
    def url(self):
        return f"/api/tasks/{self.task.id}/comments/"

    def test_kind_defaults_to_general_and_can_be_set(self):
        self.auth(self.member)
        self.assertEqual(self.client.post(self.url(), {"body": "hi"}, format="json").json()["kind"], "general")
        response = self.client.post(self.url(), {"body": "stuck", "kind": "blocker"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["kind"], "blocker")

    def test_filter_by_kind(self):
        TaskComment.objects.create(task=self.task, author=self.member, body="q", kind="question")
        TaskComment.objects.create(task=self.task, author=self.member, body="f", kind="feedback")
        self.auth(self.member)
        data = self.client.get(self.url(), {"kind": "question"}).json()
        self.assertEqual([c["body"] for c in data], ["q"])
        self.assertEqual(self.client.get(self.url(), {"kind": "nope"}).status_code, 400)

    def test_invalid_kind_and_html_body(self):
        self.auth(self.member)
        self.assertEqual(
            self.client.post(self.url(), {"body": "x", "kind": "admin"}, format="json").status_code, 400
        )
        response = self.client.post(self.url(), {"body": "<b>ok</b><script>x()</script>"}, format="json")
        self.assertEqual(response.json()["body"], "ok")
