"""Flo-Chat file attachments: upload, send with a message (REST + WebSocket), download, cleanup."""
import shutil
import tempfile
from datetime import timedelta

from channels.testing import WebsocketCommunicator
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from flobrain.asgi import application
from users.jwt_utils import make_access_token

from .models import ChatAttachment, ChatRoomMember, Message
from .tasks import cleanup_orphan_chat_attachments
from .test_support import client_for, close_quietly, fresh_channel_layer, make_room, make_user
from .test_websockets_realtime import HEADERS, TIMEOUT, run

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
PDF = b"%PDF-1.4\n" + b"x" * 64
_MEDIA = tempfile.mkdtemp(prefix="chat-attach-tests-")


def png(name="photo.png", data=PNG):
    return SimpleUploadedFile(name, data, content_type="image/png")


def pdf(name="brief.pdf", data=PDF):
    return SimpleUploadedFile(name, data, content_type="application/pdf")


class _MediaMixin:
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(_MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.ana = make_user("Ana")
        self.ben = make_user("Ben")
        self.eve = make_user("Eve")
        self.room = make_room(self.ana, self.ben)

    def upload_url(self, room=None):
        return f"/api/chat/rooms/{(room or self.room).id}/attachments/"

    def messages_url(self):
        return f"/api/chat/rooms/{self.room.id}/messages/"

    def upload(self, user, file):
        return client_for(user).post(self.upload_url(), {"file": file}, format="multipart")


@override_settings(MEDIA_ROOT=_MEDIA)
class AttachmentApiTests(_MediaMixin, TestCase):
    def test_upload_returns_metadata(self):
        response = self.upload(self.ana, png("../../etc/My‮Roof.png"))
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["kind"], "image")
        self.assertEqual(data["content_type"], "image/png")
        self.assertEqual(data["size"], len(PNG))
        self.assertEqual(data["size_label"], "72 B")
        self.assertEqual(data["name"], "MyRoof.png")  # no path, no bidi override
        self.assertEqual(data["url"], f"/api/chat/rooms/{self.room.id}/attachments/{data['id']}/download/")
        stored = ChatAttachment.objects.get(id=data["id"])
        self.assertTrue(stored.file.name.startswith(f"chat_attachments/{self.room.id}/"))
        self.assertNotIn("Roof", stored.file.name)
        self.assertIsNone(stored.message_id)

    def test_requires_auth_and_membership(self):
        self.assertEqual(client_for().post(self.upload_url(), {"file": png()}).status_code, 401)
        self.assertEqual(self.upload(self.eve, png()).status_code, 404)

    def test_rejects_bad_magic_bytes_and_types(self):
        fake = self.upload(self.ana, png("evil.png", b"<html><script>alert(1)</script>"))
        self.assertEqual(fake.status_code, 400)
        self.assertIn("does not look like", str(fake.json()))
        self.assertEqual(self.upload(self.ana, SimpleUploadedFile("x.svg", b"<svg/>")).status_code, 400)
        self.assertEqual(self.upload(self.ana, SimpleUploadedFile("x.exe", b"MZ\x90")).status_code, 400)
        self.assertEqual(client_for(self.ana).post(self.upload_url(), {}, format="multipart").status_code, 400)
        self.assertFalse(ChatAttachment.objects.exists())

    @override_settings(CHAT_ATTACHMENT_MAX_BYTES=100)
    def test_rejects_oversize(self):
        response = self.upload(self.ana, pdf(data=b"%PDF-1.4\n" + b"x" * 200))
        self.assertEqual(response.status_code, 400)
        self.assertIn("larger than", str(response.json()))

    def test_send_with_attachments_over_rest(self):
        first = self.upload(self.ana, png()).json()["id"]
        second = self.upload(self.ana, pdf()).json()["id"]
        response = client_for(self.ana).post(
            self.messages_url(), {"content": "", "attachment_ids": [first, second]}, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["content"], "")
        self.assertEqual([a["id"] for a in data["attachments"]], [first, second])
        self.assertEqual(ChatAttachment.objects.filter(message_id=data["id"]).count(), 2)

        listed = client_for(self.ben).get(self.messages_url()).json()["results"]
        self.assertEqual([a["name"] for a in listed[-1]["attachments"]], ["photo.png", "brief.pdf"])

        # Already sent: can't be attached a second time.
        again = client_for(self.ana).post(
            self.messages_url(), {"content": "again", "attachment_ids": [first]}, format="json")
        self.assertEqual(again.status_code, 400)
        self.assertIn("attachment_ids", again.json()["details"])

    def test_send_validation(self):
        client = client_for(self.ana)
        self.assertEqual(client.post(self.messages_url(), {"content": "  "}, format="json").status_code, 400)
        self.assertEqual(client.post(self.messages_url(), {"content": "x", "attachment_ids": "1"},
                                     format="json").status_code, 400)
        too_many = list(range(1, 12))
        self.assertEqual(client.post(self.messages_url(), {"content": "x", "attachment_ids": too_many},
                                     format="json").status_code, 400)
        self.assertEqual(client_for(self.eve).post(self.messages_url(), {"content": "hi"},
                                                   format="json").status_code, 404)
        ok = client.post(self.messages_url(), {"content": "<b>hi</b>"}, format="json")
        self.assertEqual(ok.status_code, 201)
        self.assertEqual(ok.json()["content"], "hi")

    def test_cannot_attach_someone_elses_upload(self):
        bens = self.upload(self.ben, png()).json()["id"]
        response = client_for(self.ana).post(
            self.messages_url(), {"content": "mine now", "attachment_ids": [bens]}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Message.objects.filter(content="mine now").exists())  # rolled back
        self.assertIsNone(ChatAttachment.objects.get(id=bens).message_id)

    def test_cannot_attach_upload_from_another_room(self):
        other = make_room(self.ana, title="Other")
        other_id = client_for(self.ana).post(self.upload_url(other), {"file": png()},
                                             format="multipart").json()["id"]
        response = client_for(self.ana).post(
            self.messages_url(), {"content": "x", "attachment_ids": [other_id]}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_download_headers_and_access(self):
        image_id = self.upload(self.ana, png()).json()["id"]
        doc_id = self.upload(self.ana, pdf()).json()["id"]
        url = f"/api/chat/rooms/{self.room.id}/attachments/{{}}/download/"

        # Unsent uploads are private to the uploader.
        self.assertEqual(client_for(self.ben).get(url.format(image_id)).status_code, 404)
        client_for(self.ana).post(self.messages_url(), {"attachment_ids": [image_id, doc_id]}, format="json")

        image = client_for(self.ben).get(url.format(image_id))
        self.assertEqual(image.status_code, 200)
        self.assertEqual(b"".join(image.streaming_content), PNG)
        self.assertEqual(image["Content-Type"], "image/png")
        self.assertTrue(image["Content-Disposition"].startswith("inline"))
        self.assertEqual(image["X-Content-Type-Options"], "nosniff")
        self.assertIn("sandbox", image["Content-Security-Policy"])
        self.assertEqual(image["Cache-Control"], "private, no-store")

        doc = client_for(self.ben).get(url.format(doc_id))
        self.assertTrue(doc["Content-Disposition"].startswith("attachment"))
        self.assertIn('filename="brief.pdf"', doc["Content-Disposition"])

        self.assertEqual(client_for(self.eve).get(url.format(doc_id)).status_code, 404)
        self.assertEqual(client_for().get(url.format(doc_id)).status_code, 401)

    def test_member_who_left_loses_access(self):
        doc_id = self.upload(self.ana, pdf()).json()["id"]
        client_for(self.ana).post(self.messages_url(), {"attachment_ids": [doc_id]}, format="json")
        url = f"/api/chat/rooms/{self.room.id}/attachments/{doc_id}/download/"
        self.assertEqual(client_for(self.ben).get(url).status_code, 200)
        ChatRoomMember.objects.filter(room=self.room, user=self.ben).delete()
        self.assertEqual(client_for(self.ben).get(url).status_code, 404)
        self.assertEqual(self.upload(self.ben, png()).status_code, 404)

    def test_cleanup_removes_only_old_unsent_uploads(self):
        old_id = self.upload(self.ana, png()).json()["id"]
        fresh_id = self.upload(self.ana, png()).json()["id"]
        sent_id = self.upload(self.ana, pdf()).json()["id"]
        client_for(self.ana).post(self.messages_url(), {"attachment_ids": [sent_id]}, format="json")
        long_ago = timezone.now() - timedelta(hours=25)
        ChatAttachment.objects.filter(id__in=[old_id, sent_id]).update(created_at=long_ago)
        old_file = ChatAttachment.objects.get(id=old_id).file
        storage, name = old_file.storage, old_file.name

        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(cleanup_orphan_chat_attachments(), 1)
        self.assertEqual(set(ChatAttachment.objects.values_list("id", flat=True)), {fresh_id, sent_id})
        self.assertFalse(storage.exists(name))


@override_settings(MEDIA_ROOT=_MEDIA)
class AttachmentWebSocketTests(_MediaMixin, TransactionTestCase):
    def setUp(self):
        fresh_channel_layer()
        super().setUp()

    def comm(self, user):
        return WebsocketCommunicator(
            application, f"/ws/chat/{self.room.id}/?token={make_access_token(str(user.id))}", headers=HEADERS
        )

    def test_send_attachment_over_websocket(self):
        mine = self.upload(self.ana, png()).json()["id"]
        bens = self.upload(self.ben, pdf()).json()["id"]

        async def body():
            ana = self.comm(self.ana)
            ben = self.comm(self.ben)
            try:
                self.assertTrue((await ana.connect(timeout=TIMEOUT))[0])
                self.assertTrue((await ben.connect(timeout=TIMEOUT))[0])

                await ana.send_json_to({"content": "", "attachment_ids": [bens]})
                error = await ana.receive_json_from(timeout=TIMEOUT)
                self.assertEqual(error["event"], "error")

                await ana.send_json_to({"content": "", "attachment_ids": [mine]})
                frame = await ben.receive_json_from(timeout=TIMEOUT)
                self.assertEqual(frame["event"], "message.created")
                self.assertEqual(frame["content"], "")
                self.assertEqual([a["id"] for a in frame["attachments"]], [mine])
                self.assertEqual(frame["attachments"][0]["kind"], "image")

                await ana.send_json_to({"content": "plain"})
                await ana.receive_json_from(timeout=TIMEOUT)  # own echo of the first message
                plain = await ana.receive_json_from(timeout=TIMEOUT)
                self.assertEqual((plain["content"], plain["attachments"]), ("plain", []))
            finally:
                await close_quietly(ana, ben)

        run(body)
        self.assertEqual(ChatAttachment.objects.get(id=mine).message.content, "")
        self.assertIsNone(ChatAttachment.objects.get(id=bens).message_id)

    def test_rest_message_is_broadcast(self):
        async def body():
            from asgiref.sync import sync_to_async

            ben = self.comm(self.ben)
            try:
                self.assertTrue((await ben.connect(timeout=TIMEOUT))[0])
                response = await sync_to_async(client_for(self.ana).post)(
                    f"/api/chat/rooms/{self.room.id}/messages/", {"content": "via rest"}, format="json")
                self.assertEqual(response.status_code, 201)
                frame = await ben.receive_json_from(timeout=TIMEOUT)
                self.assertEqual((frame["event"], frame["content"]), ("message.created", "via rest"))
            finally:
                await close_quietly(ben)

        run(body)
