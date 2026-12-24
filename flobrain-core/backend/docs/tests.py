from unittest.mock import patch
"""Docs attachments are private: uploads are size-checked and only the owner can download."""
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from users.jwt_utils import make_access_token
from users.models import User

from .models import DocumentAttachment

LIST_URL = "/api/docs/attachments/"


def download_url(attachment_id):
    return f"/api/docs/attachments/{attachment_id}/download/"


class AttachmentPrivacyTests(TestCase):
    def setUp(self):
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        self.override = override_settings(MEDIA_ROOT=self.media)
        self.override.enable()
        self.addCleanup(self.override.disable)

        self.owner = User.objects.create(email="owner@example.com", username="Owner", password_hash="x")
        self.other = User.objects.create(email="other@example.com", username="Other", password_hash="x")
        self.client = APIClient()

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")

    def upload(self, name="notes.txt", content=b"hello", **extra):
        return self.client.post(
            LIST_URL,
            {"file": SimpleUploadedFile(name, content, content_type="text/plain"), **extra},
            format="multipart",
        )

    def test_file_url_is_the_authenticated_download_endpoint(self):
        self.auth(self.owner)
        response = self.upload()
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["file_url"], download_url(body["id"]))
        self.assertNotIn("/media/", body["file_url"])

    def test_owner_downloads_as_attachment_with_safe_headers(self):
        self.auth(self.owner)
        attachment_id = self.upload(name="page.html", content=b"<script>alert(1)</script>").json()["id"]
        response = self.client.get(download_url(attachment_id))
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertIn("sandbox", response["Content-Security-Policy"])
        self.assertEqual(b"".join(response.streaming_content), b"<script>alert(1)</script>")

    def test_other_users_get_404_and_anonymous_get_401(self):
        self.auth(self.owner)
        attachment_id = self.upload().json()["id"]
        self.auth(self.other)
        self.assertEqual(self.client.get(download_url(attachment_id)).status_code, 404)
        self.client.credentials()
        self.assertEqual(self.client.get(download_url(attachment_id)).status_code, 401)

    def test_media_files_are_not_served_publicly(self):
        self.auth(self.owner)
        self.upload()
        stored = DocumentAttachment.objects.get().file.name
        self.client.credentials()
        self.assertEqual(self.client.get(f"/media/{stored}").status_code, 404)

    @override_settings(DOCS_ATTACHMENT_MAX_BYTES=10)
    def test_rejects_too_large_and_empty_files(self):
        self.auth(self.owner)
        self.assertEqual(self.upload(content=b"x" * 11).status_code, 400)
        self.assertEqual(self.upload(content=b"").status_code, 400)
        self.assertFalse(DocumentAttachment.objects.exists())

    def test_display_name_is_cleaned(self):
        self.auth(self.owner)
        response = self.client.post(
            LIST_URL,
            {
                "file": SimpleUploadedFile("report.txt", b"data", content_type="text/plain"),
                "name": "../../etc/‮passwd.txt",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["name"], "passwd.txt")

class DocumentAskAITests(AttachmentPrivacyTests):
    ASK_URL = "/api/docs/attachments/ask/"

    def ask_ai(self, attachment_id=None, question="Summarize this document"):
        data = {"question": question}

        if attachment_id is not None:
            data["attachment_id"] = attachment_id

        return self.client.post(self.ASK_URL, data, format="json")

    def test_ask_ai_requires_authentication(self):
        response = self.ask_ai(attachment_id=1)
        self.assertEqual(response.status_code, 401)

    def test_ask_ai_requires_attachment_id_and_question(self):
        self.auth(self.owner)

        response = self.ask_ai()
        self.assertEqual(response.status_code, 400)

        response = self.client.post(
            self.ASK_URL,
            {"attachment_id": 1},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_other_user_cannot_ask_ai_about_attachment(self):
        self.auth(self.owner)
        attachment_id = self.upload(
            name="notes.txt",
            content=b"Private document content",
        ).json()["id"]

        self.auth(self.other)
        response = self.ask_ai(attachment_id=attachment_id)

        self.assertEqual(response.status_code, 404)

    @patch("docs.views.MultimodalLLMAdapter.generate")
    def test_owner_can_ask_ai_about_attachment(self, mock_generate):
        self.auth(self.owner)

        attachment_id = self.upload(
            name="notes.txt",
            content=b"This document is about project planning.",
        ).json()["id"]

        mock_generate.return_value.generated_response = "This document discusses project planning."
        mock_generate.return_value.model = "test-model"
        mock_generate.return_value.total_tokens = 20
        mock_generate.return_value.provider_request_id = "test-request"

        response = self.ask_ai(attachment_id=attachment_id)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["answer"], "This document discusses project planning.")
        self.assertEqual(body["attachment_id"], attachment_id)
        mock_generate.assert_called_once()

    @patch("docs.views.MultimodalLLMAdapter.generate")
    def test_ai_provider_error_returns_502(self, mock_generate):
        self.auth(self.owner)

        attachment_id = self.upload(
            name="notes.txt",
            content=b"Some document text.",
        ).json()["id"]

        mock_generate.return_value.generated_response = "Error: provider unavailable"
        mock_generate.return_value.model = "test-model"
        mock_generate.return_value.total_tokens = 0
        mock_generate.return_value.provider_request_id = None

        response = self.ask_ai(attachment_id=attachment_id)

        self.assertEqual(response.status_code, 502)
