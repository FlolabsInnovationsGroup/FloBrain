from unittest.mock import patch

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from users.models import User
from users.jwt_utils import make_access_token
from chat.models import ChatRoom, ChatRoomMember
from calendar_app.models import CalendarEvent, MeetingAttendee


@override_settings(
    LIVEKIT_URL="wss://test.livekit.cloud",
    LIVEKIT_API_KEY="test-key",
    LIVEKIT_API_SECRET="test-secret",
)
class LiveKitTokenTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create(
            username="Alice", email="alice@test.com", password_hash="unused"
        )
        self.other = User.objects.create(
            username="Bob", email="bob@test.com", password_hash="unused"
        )
        token = make_access_token(str(self.user.id))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    @patch("livekit_integration.views.api.AccessToken")
    def test_chat_member_receives_token(self, token_class):
        token_class.return_value.with_identity.return_value.with_name.return_value.with_ttl.return_value.with_grants.return_value.to_jwt.return_value = "signed-token"
        room = ChatRoom.objects.create(title="Test", created_by=self.user)
        ChatRoomMember.objects.create(room=room, user=self.user)

        response = self.client.post(
            "/api/livekit/token/", {"chat_room_id": room.id}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["token"], "signed-token")
        self.assertEqual(response.data["room"], f"flobrain-chat-{room.id}")

    def test_non_member_cannot_get_chat_token(self):
        room = ChatRoom.objects.create(title="Private", created_by=self.other)
        ChatRoomMember.objects.create(room=room, user=self.other)
        response = self.client.post(
            "/api/livekit/token/", {"chat_room_id": room.id}, format="json"
        )
        self.assertEqual(response.status_code, 404)

    def test_unauthenticated_request_rejected(self):
        self.client.credentials()
        response = self.client.post(
            "/api/livekit/token/", {"chat_room_id": 1}, format="json"
        )
        self.assertEqual(response.status_code, 401)

    @override_settings(LIVEKIT_URL="", LIVEKIT_API_KEY="", LIVEKIT_API_SECRET="")
    def test_missing_configuration_returns_503(self):
        room = ChatRoom.objects.create(title="Test", created_by=self.user)
        ChatRoomMember.objects.create(room=room, user=self.user)
        response = self.client.post(
            "/api/livekit/token/", {"chat_room_id": room.id}, format="json"
        )
        self.assertEqual(response.status_code, 503)

    @patch("livekit_integration.views.api.WebhookReceiver")
    def test_invalid_webhook_signature_rejected(self, receiver):
        receiver.return_value.receive.side_effect = ValueError("Invalid signature")
        response = self.client.post(
            "/api/livekit/webhook/",
            data='{"event":"room_started"}',
            content_type="application/json",
            HTTP_AUTHORIZATION="invalid",
        )
        self.assertEqual(response.status_code, 401)

from types import SimpleNamespace
from datetime import date, time
from unittest.mock import patch


class LiveKitCalendarAndWebhookTests(LiveKitTokenTests):

    @patch("livekit_integration.views.api.AccessToken")
    def test_meeting_owner_receives_token(self, token_class):
        token_class.return_value.with_identity.return_value.with_name.return_value.with_ttl.return_value.with_grants.return_value.to_jwt.return_value = "meeting-token"

        event = CalendarEvent.objects.create(
            title="Team Meeting",
            event_type=CalendarEvent.TYPE_MEETING,
            date=date.today(),
            start_time=time(10, 0),
            end_time=time(11, 0),
            owner=self.user,
        )

        response = self.client.post(
            "/api/livekit/token/",
            {"calendar_event_id": event.id},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["token"], "meeting-token")

    @patch("livekit_integration.views.api.WebhookReceiver")
    def test_room_started_webhook_creates_session(self, receiver):
        receiver.return_value.receive.return_value = SimpleNamespace(
            room=SimpleNamespace(name="flobrain-chat-123"),
            event="room_started",
        )

        response = self.client.post(
            "/api/livekit/webhook/",
            data='{"event":"room_started"}',
            content_type="application/json",
            HTTP_AUTHORIZATION="valid-signature",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            __import__(
                "livekit_integration.models",
                fromlist=["CallSession"]
            ).CallSession.objects.filter(
                room_name="flobrain-chat-123",
                status="active",
            ).exists()
        )

    def test_uninvited_user_cannot_get_meeting_token(self):
        event = CalendarEvent.objects.create(
            title="Private Meeting",
            event_type=CalendarEvent.TYPE_MEETING,
            date=date.today(),
            start_time=time(10, 0),
            end_time=time(11, 0),
            owner=self.other,
        )

        response = self.client.post(
            "/api/livekit/token/",
            {"calendar_event_id": event.id},
            format="json",
        )

        self.assertEqual(response.status_code, 404)

    def test_declined_attendee_cannot_get_meeting_token(self):
        event = CalendarEvent.objects.create(
            title="Declined Meeting",
            event_type=CalendarEvent.TYPE_MEETING,
            date=date.today(),
            start_time=time(10, 0),
            end_time=time(11, 0),
            owner=self.other,
        )
        MeetingAttendee.objects.create(
            event=event,
            user=self.user,
            response_status=MeetingAttendee.DECLINED,
        )

        response = self.client.post(
            "/api/livekit/token/",
            {"calendar_event_id": event.id},
            format="json",
        )

        self.assertEqual(response.status_code, 404)

    @patch("users.views.user_for_token", return_value=(None, None))
    def test_expired_login_token_is_rejected(self, mocked_auth):
        self.client.credentials(
            HTTP_AUTHORIZATION="Bearer expired-token"
        )

        response = self.client.post(
            "/api/livekit/token/",
            {"chat_room_id": 1},
            format="json",
        )

        self.assertEqual(response.status_code, 401)

    @patch("livekit_integration.views.api.WebhookReceiver")
    def test_room_started_updates_existing_session(self, receiver):
        from livekit_integration.models import CallSession

        session = CallSession.objects.create(
            room_name="flobrain-chat-456",
            created_by=self.user,
        )

        receiver.return_value.receive.return_value = SimpleNamespace(
            room=SimpleNamespace(name="flobrain-chat-456"),
            event="room_started",
        )

        response = self.client.post(
            "/api/livekit/webhook/",
            data='{"event":"room_started"}',
            content_type="application/json",
            HTTP_AUTHORIZATION="valid-signature",
        )

        session.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(session.started_at)

    @patch("livekit_integration.views.api.WebhookReceiver")
    def test_participant_history_is_preserved_after_leaving(self, receiver):
        from livekit_integration.models import CallSession

        session = CallSession.objects.create(
            room_name="flobrain-chat-789",
            created_by=self.user,
        )

        receiver.return_value.receive.side_effect = [
            SimpleNamespace(
                room=SimpleNamespace(name="flobrain-chat-789"),
                event="participant_joined",
                participant=SimpleNamespace(identity="user-123"),
            ),
            SimpleNamespace(
                room=SimpleNamespace(name="flobrain-chat-789"),
                event="participant_left",
                participant=SimpleNamespace(identity="user-123"),
            ),
        ]

        for _ in range(2):
            response = self.client.post(
                "/api/livekit/webhook/",
                data='{"event":"participant"}',
                content_type="application/json",
                HTTP_AUTHORIZATION="valid-signature",
            )
            self.assertEqual(response.status_code, 200)

        session.refresh_from_db()
        self.assertIn("user-123", session.participants)

    @patch("livekit_integration.views.api.WebhookReceiver")
    def test_room_finished_ends_active_session(self, receiver):
        from livekit_integration.models import CallSession

        session = CallSession.objects.create(
            room_name="flobrain-chat-finished",
            created_by=self.user,
        )

        receiver.return_value.receive.return_value = SimpleNamespace(
            room=SimpleNamespace(name="flobrain-chat-finished"),
            event="room_finished",
        )

        response = self.client.post(
            "/api/livekit/webhook/",
            data='{"event":"room_finished"}',
            content_type="application/json",
            HTTP_AUTHORIZATION="valid-signature",
        )

        session.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(session.status, CallSession.STATUS_ENDED)
        self.assertIsNotNone(session.ended_at)

    @patch("livekit_integration.views.api.WebhookReceiver")
    def test_egress_ended_marks_recording_completed(self, receiver):
        from livekit_integration.models import CallSession

        session = CallSession.objects.create(
            room_name="flobrain-chat-recording",
            created_by=self.user,
        )

        receiver.return_value.receive.return_value = SimpleNamespace(
            room=SimpleNamespace(name="flobrain-chat-recording"),
            event="egress_ended",
            egress_info=SimpleNamespace(egress_id="egress-123"),
        )

        response = self.client.post(
            "/api/livekit/webhook/",
            data='{"event":"egress_ended"}',
            content_type="application/json",
            HTTP_AUTHORIZATION="valid-signature",
        )

        session.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(session.recording_completed)
        self.assertEqual(session.recording_id, "egress-123")
