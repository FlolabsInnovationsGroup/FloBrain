"""BE-16: /api/chat/rooms/{id}/resources/."""
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings

from docs.models import Document, DocumentAttachment

from .models import ChatRoomResource
from .test_support import client_for, make_room, make_user

_MEDIA = tempfile.mkdtemp(prefix="chat-res-tests-")


@override_settings(MEDIA_ROOT=_MEDIA)
class RoomResourceTests(TestCase):

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(_MEDIA, ignore_errors=True)

    def setUp(self):
        self.admin = make_user("Admin")
        self.member = make_user("Member")
        self.other_member = make_user("Other")
        self.outsider = make_user("Outsider")
        self.room = make_room(self.admin, self.member, self.other_member)
        self.url = f"/api/chat/rooms/{self.room.id}/resources/"
        self.doc = Document.objects.create(
            title="Design notes", content="<p>Spec</p>", owner=self.member
        )
        self.foreign_doc = Document.objects.create(title="Private", owner=self.outsider)
        self.attachment = DocumentAttachment.objects.create(
            name="brief.pdf",
            file=SimpleUploadedFile("brief.pdf", b"%PDF-1.4 test"),
            uploaded_by=self.member,
        )

    def link_doc(self, user=None):
        return client_for(user or self.member).post(
            self.url, {"document_id": self.doc.id}, format="json"
        )

    def test_requires_auth(self):
        self.assertEqual(client_for().get(self.url).status_code, 401)
        self.assertEqual(client_for().post(self.url, {"document_id": 1}, format="json").status_code, 401)

    def test_outsider_404(self):
        self.assertEqual(client_for(self.outsider).get(self.url).status_code, 404)
        response = client_for(self.outsider).post(
            self.url, {"document_id": self.foreign_doc.id}, format="json"
        )
        self.assertEqual(response.status_code, 404)

    def test_member_links_own_document(self):
        response = self.link_doc()
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.data["resource_type"], "document")
        self.assertEqual(response.data["title"], "Design notes")
        self.assertEqual(response.data["added_by"]["id"], str(self.member.id))

        listing = client_for(self.other_member).get(self.url)
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.data), 1)

    def test_member_links_own_attachment_without_exposing_url(self):
        response = client_for(self.member).post(
            self.url, {"attachment_id": self.attachment.id}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        detail = client_for(self.other_member).get(f"{self.url}{response.data['id']}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["attachment"]["name"], "brief.pdf")
        self.assertIsNone(detail.data["document"])
        self.assertNotIn("/media/", str(detail.content))
        self.assertNotIn("file", detail.data["attachment"])

    def test_members_can_download_linked_attachment(self):
        rid = client_for(self.member).post(
            self.url, {"attachment_id": self.attachment.id}, format="json"
        ).data["id"]
        download_url = f"{self.url}{rid}/download/"
        response = client_for(self.other_member).get(download_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), b"%PDF-1.4 test")
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(client_for(self.outsider).get(download_url).status_code, 404)
        self.assertEqual(client_for().get(download_url).status_code, 401)

    def test_download_of_document_resource_or_other_room_is_404(self):
        rid = self.link_doc().data["id"]
        self.assertEqual(client_for(self.member).get(f"{self.url}{rid}/download/").status_code, 404)
        att_rid = client_for(self.member).post(
            self.url, {"attachment_id": self.attachment.id}, format="json"
        ).data["id"]
        other_room = make_room(self.member)
        response = client_for(self.member).get(
            f"/api/chat/rooms/{other_room.id}/resources/{att_rid}/download/"
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data, {"detail": "Resource not found."})

    def test_cannot_link_someone_elses_document(self):
        response = client_for(self.member).post(
            self.url, {"document_id": self.foreign_doc.id}, format="json"
        )
        self.assertEqual(response.status_code, 404)
        self.assertFalse(ChatRoomResource.objects.exists())

    def test_validation(self):
        client = client_for(self.member)
        for body in (
            {},
            {"document_id": self.doc.id, "attachment_id": self.attachment.id},
            {"document_id": "abc"},
            {"document_id": 0},
        ):
            with self.subTest(body=body):
                self.assertEqual(client.post(self.url, body, format="json").status_code, 400)

    def test_duplicate_link_409(self):
        self.link_doc()
        self.assertEqual(self.link_doc().status_code, 409)
        self.assertEqual(ChatRoomResource.objects.count(), 1)

    def test_members_can_read_document_content(self):
        rid = self.link_doc().data["id"]
        detail = client_for(self.other_member).get(f"{self.url}{rid}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["document"]["content"], "<p>Spec</p>")
        self.assertEqual(client_for(self.outsider).get(f"{self.url}{rid}/").status_code, 404)

    def test_resource_from_other_room_is_404(self):
        rid = self.link_doc().data["id"]
        other_room = make_room(self.admin)
        response = client_for(self.admin).get(f"/api/chat/rooms/{other_room.id}/resources/{rid}/")
        self.assertEqual(response.status_code, 404)

    def test_delete_rules(self):
        rid = self.link_doc().data["id"]
        detail_url = f"{self.url}{rid}/"
        self.assertEqual(client_for(self.other_member).delete(detail_url).status_code, 403)
        self.assertEqual(client_for(self.outsider).delete(detail_url).status_code, 404)
        self.assertEqual(client_for(self.member).delete(detail_url).status_code, 204)

        rid = self.link_doc().data["id"]
        self.assertEqual(client_for(self.admin).delete(f"{self.url}{rid}/").status_code, 204)
        self.assertFalse(ChatRoomResource.objects.exists())

    def test_db_constraint_requires_exactly_one_target(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            ChatRoomResource.objects.create(room=self.room, added_by=self.member)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ChatRoomResource.objects.create(
                room=self.room, document=self.doc, attachment=self.attachment
            )
