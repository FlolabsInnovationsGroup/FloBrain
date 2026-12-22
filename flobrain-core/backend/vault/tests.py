"""FloVault API: visibility, search, upload safety, versions, approvals, stars, delete, download."""
import shutil
import tempfile

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from activity.models import ActivityLog
from projects.models import Project
from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import Role, User, UserRole

from .models import VaultDocument, VaultFile, VaultStar

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
MEDIA = tempfile.mkdtemp(prefix="flobrain-vault-test-")
FILES = "/api/vault/files/"


def make_user(name):
    return User.objects.create(username=name, email=f"{name}@example.test", password_hash="x")


@override_settings(MEDIA_ROOT=MEDIA, VAULT_FILE_MAX_BYTES=2048)
class VaultBase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.client = APIClient()
        self.lead = make_user("lead")
        self.member = make_user("member")
        self.outsider = make_user("outsider")
        self.team = Team.objects.create(name="UX/UI", created_by=self.lead)
        TeamMember.objects.create(team=self.team, user=self.lead, role="lead")
        TeamMember.objects.create(team=self.team, user=self.member, role="member")
        self.project = Project.objects.create(name="FloBrain", team=self.team, created_by=self.lead)
        self.other_team = Team.objects.create(name="Robotics", created_by=self.outsider)
        TeamMember.objects.create(team=self.other_team, user=self.outsider, role="lead")
        self.other_project = Project.objects.create(name="Arm", team=self.other_team, created_by=self.outsider)

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")

    def make_file(self, title="Design Spec", status="approved", version="v1", team=None, project=None,
                  document=None, tags=None, uploaded_by=None, with_bytes=True, **extra):
        team = team or self.team
        if document is None:
            document = VaultDocument.objects.create(
                team=team, project=project or (self.project if team == self.team else self.other_project),
                created_by=uploaded_by or self.member,
            )
        vault_file = VaultFile(
            document=document, title=title, file_name=f"{title}.pdf", file_type="PDF", version=version,
            status=status, uploaded_by=uploaded_by or self.member, tags=tags or [],
            content_type="application/pdf", size_bytes=len(PDF), **extra,
        )
        if with_bytes:
            vault_file.file.save("pdf", ContentFile(PDF), save=False)
        vault_file.refresh_search_text()
        vault_file.save()
        return vault_file

    def upload(self, **overrides):
        data = {
            "file": SimpleUploadedFile("spec.pdf", PDF, "application/pdf"),
            "file_name": "Onboarding Guide",
            "team": "UX/UI",
            "project": "FloBrain",
            "version": "v1",
            "tags": '["guide", "onboarding"]',
            "keywords": '["intro"]',
            "description": "How to start",
        }
        data.update(overrides)
        data = {k: v for k, v in data.items() if v is not None}
        return self.client.post(FILES, data, format="multipart")


class AccessTests(VaultBase):
    def test_every_endpoint_requires_auth(self):
        f = self.make_file()
        for method, url in [
            ("get", FILES), ("post", FILES), ("post", FILES + "duplicates/"),
            ("get", f"{FILES}{f.id}/"), ("patch", f"{FILES}{f.id}/"), ("delete", f"{FILES}{f.id}/"),
            ("get", f"{FILES}{f.id}/download/"), ("get", "/api/vault/filters/"),
            ("get", "/api/vault/approvals/"), ("post", f"/api/vault/approvals/{f.id}/"),
        ]:
            self.assertEqual(getattr(self.client, method)(url).status_code, 401, (method, url))

    def test_other_teams_files_are_404(self):
        foreign = self.make_file(title="Secret", team=self.other_team, uploaded_by=self.outsider)
        self.auth(self.member)
        self.assertEqual(self.client.get(f"{FILES}{foreign.id}/").status_code, 404)
        self.assertEqual(self.client.get(f"{FILES}{foreign.id}/download/").status_code, 404)
        self.assertEqual(self.client.patch(f"{FILES}{foreign.id}/", {"is_starred": True},
                                           format="json").status_code, 404)
        self.assertEqual(self.client.get(FILES).json()["count"], 0)

    def test_admin_sees_all(self):
        self.make_file(title="Secret", team=self.other_team, uploaded_by=self.outsider)
        admin = make_user("admin")
        UserRole.objects.create(user=admin, role=Role.objects.get_or_create(name="admin")[0])
        self.auth(admin)
        self.assertEqual(self.client.get(FILES).json()["count"], 1)

    def test_pending_hidden_from_lists_but_open_to_uploader_and_reviewer(self):
        pending = self.make_file(title="Draft Notes", status="pending", uploaded_by=self.member)
        other_member = make_user("other")
        TeamMember.objects.create(team=self.team, user=other_member, role="member")
        self.auth(self.member)
        self.assertEqual(self.client.get(FILES).json()["count"], 0)
        self.assertEqual(self.client.get(f"{FILES}{pending.id}/").status_code, 200)
        self.auth(self.lead)
        self.assertEqual(self.client.get(f"{FILES}{pending.id}/").status_code, 200)
        self.auth(other_member)
        self.assertEqual(self.client.get(f"{FILES}{pending.id}/").status_code, 404)


class SearchTests(VaultBase):
    def setUp(self):
        super().setUp()
        self.spec = self.make_file(title="Design Buddy Workspace Spec", tags=["spec"], version="v2.3")
        self.colors = self.make_file(title="Color Scales", status="outdated", version="v1")
        self.wip = self.make_file(title="Research Plan", status="wip", version="v10")
        self.auth(self.member)

    def titles(self, **params):
        response = self.client.get(FILES, params)
        self.assertEqual(response.status_code, 200, response.content)
        return {r["title"] for r in response.json()["results"]}

    def test_payload_shape(self):
        row = self.client.get(FILES, {"q": "buddy"}).json()["results"][0]
        self.assertEqual(row["id"], str(self.spec.id))
        self.assertEqual(row["team"], "UX/UI")
        self.assertEqual(row["project"], "FloBrain")
        self.assertEqual(row["uploaded_by"], "member")
        self.assertEqual(row["download_url"], f"/api/vault/files/{self.spec.id}/download/")
        self.assertFalse(row["can_remove"])
        for key in ("file_name", "file_type", "size_bytes", "is_starred", "document_owner", "uploaded_at",
                    "updated_at", "tags", "keywords", "description", "superseded_by", "review_note"):
            self.assertIn(key, row)

    def test_q_matches_any_term_keyword_matches_all(self):
        self.assertEqual(self.titles(q="find the color buddy"),
                         {"Design Buddy Workspace Spec", "Color Scales"})
        self.assertEqual(self.titles(keyword="design spec"), {"Design Buddy Workspace Spec"})
        self.assertEqual(self.titles(keyword="design color"), set())

    def test_filters(self):
        self.assertEqual(self.titles(status="outdated"), {"Color Scales"})
        self.assertEqual(self.titles(version="v2"), {"Design Buddy Workspace Spec"})
        self.assertEqual(self.titles(version="v1"), {"Color Scales"})  # not v10
        self.assertEqual(self.titles(team="ux/ui", project="FloBrain", file_type="pdf"),
                         {"Design Buddy Workspace Spec", "Color Scales", "Research Plan"})
        self.assertEqual(self.titles(project="Arm"), set())

    def test_ordering_and_validation(self):
        titles = [r["title"] for r in self.client.get(FILES, {"ordering": "title"}).json()["results"]]
        self.assertEqual(titles, sorted(titles))
        for params in ({"status": "pending"}, {"ordering": "password"}, {"q": "x" * 201}):
            self.assertEqual(self.client.get(FILES, params).status_code, 400, params)

    def test_filters_endpoint(self):
        data = self.client.get("/api/vault/filters/").json()
        self.assertEqual(data["teams"], ["UX/UI"])
        self.assertEqual(data["projects"], ["FloBrain"])
        self.assertIn("v2.3", data["versions"])
        self.assertIn("PDF", data["file_types"])
        self.assertEqual(data["statuses"], ["wip", "approved", "outdated"])


class UploadTests(VaultBase):
    def test_upload_creates_pending_file(self):
        self.auth(self.member)
        response = self.upload()
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["status"], "pending_approval")
        f = VaultFile.objects.get(id=response.json()["id"])
        self.assertEqual(f.status, "pending")
        self.assertEqual(f.file_name, "Onboarding Guide.pdf")
        self.assertEqual(f.file_type, "PDF")
        self.assertEqual(f.tags, ["guide", "onboarding"])
        self.assertNotIn("spec", f.file.name)
        self.assertTrue(f.file.name.startswith(f"vault/{f.document_id}/"))
        self.assertTrue(ActivityLog.objects.filter(activity_type="file_uploaded", actor=self.member).exists())

    def test_wip_upload_and_version_normalised(self):
        self.auth(self.member)
        response = self.upload(wip="true", version="2.1")
        self.assertEqual(response.json()["status"], "wip")
        self.assertEqual(VaultFile.objects.get().version, "v2.1")

    def test_link_only_upload(self):
        self.auth(self.member)
        response = self.upload(file=None, link_url="https://www.figma.com/file/abc")
        self.assertEqual(response.status_code, 201, response.content)
        f = VaultFile.objects.get()
        self.assertEqual(f.file_type, "Figma")
        self.assertIsNone(f.size_bytes)
        self.auth(self.lead)
        row = self.client.get(f"{FILES}{f.id}/").json()["file"]
        self.assertIsNone(row["download_url"])
        self.assertEqual(row["link_url"], "https://www.figma.com/file/abc")

    def test_rejects_bad_files(self):
        self.auth(self.member)
        cases = [
            SimpleUploadedFile("evil.html", b"<script>alert(1)</script>", "text/html"),
            SimpleUploadedFile("evil.svg", b"<svg onload=alert(1)>", "image/svg+xml"),
            SimpleUploadedFile("fake.pdf", b"MZ\x90\x00 not a pdf", "application/pdf"),
            SimpleUploadedFile("big.pdf", PDF + b"x" * 4096, "application/pdf"),
            SimpleUploadedFile("empty.pdf", b"", "application/pdf"),
            SimpleUploadedFile("noext", PDF, "application/pdf"),
        ]
        for upload in cases:
            self.assertEqual(self.upload(file=upload).status_code, 400, upload.name)
        self.assertEqual(self.upload(file=None).status_code, 400)
        self.assertEqual(self.upload(file=None, link_url="javascript:alert(1)").status_code, 400)
        self.assertFalse(VaultFile.objects.exists())

    def test_team_and_project_must_be_yours(self):
        self.auth(self.member)
        self.assertEqual(self.upload(team="Robotics", project="Arm").status_code, 400)
        self.assertEqual(self.upload(team=str(self.other_team.id)).status_code, 400)
        self.assertEqual(self.upload(project="Arm").status_code, 400)
        self.assertEqual(self.upload(version="latest").status_code, 400)
        self.assertEqual(self.upload(file_name="<script>x</script>").status_code, 400)
        self.assertFalse(VaultFile.objects.exists())

    def test_text_is_sanitised(self):
        self.auth(self.member)
        response = self.upload(
            file_name='<img src=x onerror="alert(1)">Guide',
            tags='["<b>ux</b>", "<script>steal()</script>ok", "UX"]',
            description="<i>Hello</i><script>x()</script>",
        )
        self.assertEqual(response.status_code, 201, response.content)
        f = VaultFile.objects.get()
        self.assertEqual(f.title, "Guide")
        self.assertEqual(f.tags, ["ux", "ok"])
        self.assertEqual(f.description, "Hello")

    def test_duplicates(self):
        self.make_file(title="Onboarding Guide")
        self.make_file(title="Onboarding Checklist")
        self.make_file(title="Onboarding Guide Draft", status="pending")
        self.make_file(title="Onboarding Guide", team=self.other_team, uploaded_by=self.outsider)
        self.auth(self.member)
        response = self.client.post(FILES + "duplicates/",
                                    {"file_name": "onboarding guide v2", "project": "FloBrain", "team": "UX/UI"},
                                    format="json")
        self.assertEqual(response.status_code, 200)
        titles = [m["title"] for m in response.json()["matches"]]
        self.assertEqual(titles, ["Onboarding Guide", "Onboarding Checklist"])

    def test_new_version_flow(self):
        original = self.make_file(title="Onboarding Guide", version="v1")
        self.auth(self.member)
        same_version = self.upload(mode="new_version", replaces=str(original.id), version="v1")
        self.assertEqual(same_version.status_code, 400)
        self.assertEqual(self.upload(mode="new_version").status_code, 400)  # replaces missing
        response = self.upload(mode="new_version", replaces=str(original.id), version="v2",
                               change_note="Updated screenshots")
        self.assertEqual(response.status_code, 201, response.content)
        new = VaultFile.objects.get(id=response.json()["id"])
        self.assertEqual(new.document_id, original.document_id)

        foreign = self.make_file(team=self.other_team, uploaded_by=self.outsider)
        self.assertEqual(self.upload(mode="new_version", replaces=str(foreign.id), version="v9").status_code, 400)


class ReviewTests(VaultBase):
    def test_approvals_list_and_can_review(self):
        self.make_file(title="Waiting", status="pending")
        self.make_file(title="Theirs", status="pending", team=self.other_team, uploaded_by=self.outsider)
        self.auth(self.member)
        self.assertEqual(self.client.get("/api/vault/approvals/").json(),
                         {"can_review": False, "count": 0, "results": []})
        self.auth(self.lead)
        data = self.client.get("/api/vault/approvals/").json()
        self.assertTrue(data["can_review"])
        self.assertEqual([r["title"] for r in data["results"]], ["Waiting"])

    def test_approve_marks_previous_version_outdated(self):
        v1 = self.make_file(title="Guide", version="v1", status="approved")
        v2 = self.make_file(title="Guide", version="v2", status="pending", document=v1.document)
        self.auth(self.member)
        self.assertEqual(self.client.post(f"/api/vault/approvals/{v2.id}/", {"decision": "approve"},
                                          format="json").status_code, 403)
        self.auth(self.lead)
        response = self.client.post(f"/api/vault/approvals/{v2.id}/", {"decision": "approve", "note": ""},
                                    format="json")
        self.assertEqual(response.status_code, 200, response.content)
        v1.refresh_from_db()
        v2.refresh_from_db()
        self.assertEqual(v2.status, "approved")
        self.assertEqual(v2.reviewed_by, self.lead)
        self.assertEqual(v1.status, "outdated")
        self.assertEqual(v1.superseded_by, v2)
        detail = self.client.get(f"{FILES}{v1.id}/").json()
        self.assertEqual(detail["file"]["superseded_by"], str(v2.id))
        self.assertEqual([v["version"] for v in detail["versions"]], ["v2", "v1"])
        again = self.client.post(f"/api/vault/approvals/{v2.id}/", {"decision": "approve"}, format="json")
        self.assertEqual(again.status_code, 409)

    def test_request_changes_needs_note(self):
        f = self.make_file(status="pending")
        self.auth(self.lead)
        url = f"/api/vault/approvals/{f.id}/"
        self.assertEqual(self.client.post(url, {"decision": "request_changes", "note": " "},
                                          format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {"decision": "reject"}, format="json").status_code, 400)
        response = self.client.post(url, {"decision": "request_changes", "note": "<b>Fix</b> the cover"},
                                    format="json")
        self.assertEqual(response.status_code, 200)
        f.refresh_from_db()
        self.assertEqual((f.status, f.review_note), ("wip", "Fix the cover"))

    def test_lead_cannot_approve_own_upload_but_admin_can(self):
        from users.models import Role, UserRole

        own = self.make_file(status="pending", uploaded_by=self.lead)
        self.auth(self.lead)
        response = self.client.post(f"/api/vault/approvals/{own.id}/", {"decision": "approve"}, format="json")
        self.assertEqual(response.status_code, 403)
        admin = make_user("admin")
        UserRole.objects.create(user=admin, role=Role.objects.get_or_create(name="admin")[0])
        self.auth(admin)
        response = self.client.post(f"/api/vault/approvals/{own.id}/", {"decision": "approve"}, format="json")
        self.assertEqual(response.status_code, 200, response.content)

    def test_outsider_review_is_404(self):
        f = self.make_file(status="pending")
        self.auth(self.outsider)
        self.assertEqual(self.client.post(f"/api/vault/approvals/{f.id}/", {"decision": "approve"},
                                          format="json").status_code, 404)


class FileActionTests(VaultBase):
    def test_star_is_per_user(self):
        f = self.make_file()
        self.auth(self.member)
        url = f"{FILES}{f.id}/"
        self.assertEqual(self.client.patch(url, {"is_starred": True}, format="json").status_code, 200)
        self.assertTrue(self.client.get(FILES).json()["results"][0]["is_starred"])
        self.auth(self.lead)
        self.assertFalse(self.client.get(FILES).json()["results"][0]["is_starred"])
        self.auth(self.member)
        self.client.patch(url, {"is_starred": False}, format="json")
        self.assertFalse(VaultStar.objects.exists())
        for body in ({"is_starred": "yes"}, {"title": "hack"}, {"is_starred": True, "status": "approved"}):
            self.assertEqual(self.client.patch(url, body, format="json").status_code, 400, body)

    def test_delete_permissions(self):
        f = self.make_file()
        stored = f.file.name
        self.auth(self.member)
        self.assertEqual(self.client.delete(f"{FILES}{f.id}/").status_code, 403)
        self.auth(self.lead)
        self.assertTrue(self.client.get(FILES).json()["results"][0]["can_remove"])
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.delete(f"{FILES}{f.id}/").status_code, 204)
        self.assertFalse(VaultFile.objects.exists())
        self.assertFalse(VaultDocument.objects.exists())
        self.assertFalse(f.file.storage.exists(stored))

    def test_download_headers(self):
        f = self.make_file()
        self.auth(self.member)
        response = self.client.get(f"{FILES}{f.id}/download/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), PDF)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertIn("sandbox", response["Content-Security-Policy"])
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(response["Cache-Control"], "private, no-store")

    def test_related_files(self):
        f = self.make_file(title="Main")
        self.make_file(title="Sibling")
        self.make_file(title="Hidden pending", status="pending")
        self.auth(self.member)
        related = self.client.get(f"{FILES}{f.id}/").json()["related"]
        self.assertEqual([r["title"] for r in related], ["Sibling"])
