"""
Every JSON error response uses one format (DRF's native shape):

- non-field errors: {"detail": "<message>"} (optionally "code")
- validation errors: the field map as-is, {"field": ["msg", ...]}
- never "error"/"details"/"errors" wrappers, never exception text.
"""
import uuid
from unittest.mock import patch

from django.db import DatabaseError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import Role, User, UserRole

AUTH_DETAIL = "Authentication required. Valid Bearer token required."
LEGACY_KEYS = {"error", "errors", "details"}


class ErrorFormatAssertions:
    def assertDetail(self, response, status_code, detail=None):
        self.assertEqual(response.status_code, status_code, response.content)
        body = response.json()
        self.assertIn("detail", body)
        self.assertIsInstance(body["detail"], str)
        self.assertFalse(LEGACY_KEYS & set(body), body)
        self.assertLessEqual(set(body), {"detail", "code"}, body)
        if detail is not None:
            self.assertEqual(body["detail"], detail)
        return body

    def assertFieldErrors(self, response, status_code, *fields):
        self.assertEqual(response.status_code, status_code, response.content)
        body = response.json()
        self.assertFalse(LEGACY_KEYS & set(body), body)
        self.assertNotIn("detail", body)
        for field in fields:
            self.assertIn(field, body)
            self.assertIsInstance(body[field], list)
            self.assertTrue(all(isinstance(msg, str) for msg in body[field]), body)
        return body


class _Base(ErrorFormatAssertions, TestCase):
    def setUp(self):
        self.anon = APIClient()
        self.user = User.objects.create(
            email="fmt@example.com", username="Fmt", password_hash="x"
        )
        self.client = APIClient()
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(self.user.id))}"
        )


class UsersErrorFormatTests(_Base):
    def test_profile_401(self):
        self.assertDetail(self.anon.get("/api/profile/"), 401, AUTH_DETAIL)

    def test_register_validation_is_plain_field_map(self):
        response = self.anon.post(
            "/api/auth/register/", {"email": "not-an-email", "password": "x"}, format="json"
        )
        self.assertFieldErrors(response, 400, "name", "email", "password")

    def test_signin_bad_credentials_is_401_detail(self):
        response = self.anon.post(
            "/api/auth/signin/",
            {"email": "fmt@example.com", "password": "wrong-password"},
            format="json",
        )
        self.assertDetail(response, 401, "Invalid email or password.")

    def test_signin_missing_field_is_400_field_map(self):
        response = self.anon.post("/api/auth/signin/", {"email": "fmt@example.com"}, format="json")
        self.assertFieldErrors(response, 400, "password")

    def test_refresh_missing_token_is_field_error(self):
        response = self.anon.post("/api/auth/refresh/", {}, format="json")
        self.assertFieldErrors(response, 400, "refresh")

    def test_preference_404(self):
        response = self.client.patch(
            f"/api/settings/preferences/{uuid.uuid4()}/", {"value": "x"}, format="json"
        )
        self.assertDetail(response, 404)

    def test_register_database_error_does_not_leak_exception_text(self):
        secret = "relation users_user does not exist SECRET-DB-DETAIL"
        with patch(
            "users.views.RegisterSerializer.save", side_effect=DatabaseError(secret)
        ), self.assertLogs("users.views", level="ERROR"):
            response = self.anon.post(
                "/api/auth/register/",
                {"name": "New", "email": "new@example.com", "password": "long-enough-1"},
                format="json",
            )
        body = self.assertDetail(response, 500)
        self.assertNotIn("SECRET-DB-DETAIL", response.content.decode())
        self.assertNotIn("relation", body["detail"])

    @override_settings(DEBUG=True)
    def test_signin_crash_does_not_leak_exception_text_even_in_debug(self):
        with patch(
            "users.views.LoginSerializer.is_valid", side_effect=RuntimeError("SECRET-CRASH")
        ), self.assertLogs("users.views", level="ERROR"):
            response = self.anon.post(
                "/api/auth/signin/", {"email": "a@b.co", "password": "x"}, format="json"
            )
        self.assertDetail(response, 500)
        self.assertNotIn("SECRET-CRASH", response.content.decode())

    def test_preferences_crash_does_not_leak_exception_text(self):
        with patch(
            "users.views.UserPreferences.objects.filter", side_effect=RuntimeError("SECRET-PREFS")
        ), self.assertLogs("users.views", level="ERROR"):
            response = self.client.get("/api/settings/preferences/")
        self.assertDetail(response, 500)
        self.assertNotIn("SECRET-PREFS", response.content.decode())


class KeysErrorFormatTests(_Base):
    def test_list_401(self):
        self.assertDetail(self.anon.get("/api/keys/"), 401, AUTH_DETAIL)

    def test_delete_unknown_404(self):
        self.assertDetail(self.client.delete(f"/api/keys/{uuid.uuid4()}/"), 404)

    def test_create_validation_is_plain_field_map(self):
        self.assertFieldErrors(self.client.post("/api/keys/", {}, format="json"), 400, "api_key")

    @override_settings(MULTIMODAL_SERVICE_SECRET="svc-secret")
    def test_internal_resolve_403(self):
        response = self.anon.post(
            "/internal/credentials/resolve", {}, format="json", HTTP_AUTHORIZATION="Bearer wrong"
        )
        # Service-to-service contract: the external multimodal service reads
        # "error", so these endpoints send it next to the standard "detail".
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"error": "Access denied.", "detail": "Access denied."})


class BrainErrorFormatTests(_Base):
    def test_chats_401(self):
        self.assertDetail(self.anon.get("/api/brain/chats/"), 401, AUTH_DETAIL)

    def test_chat_404(self):
        self.assertDetail(self.client.get("/api/brain/chats/999999/"), 404)

    def test_feedback_404(self):
        response = self.client.post(
            "/api/brain/messages/999999/feedback/", {"rating": "up"}, format="json"
        )
        self.assertDetail(response, 404)


class TeamsErrorFormatTests(_Base):
    def setUp(self):
        super().setUp()
        from teams.testing import grant_team_lead

        grant_team_lead(self.user)
        self.team = Team.objects.create(name="Fmt team", created_by=self.user)
        self.outsider = User.objects.create(
            email="out@example.com", username="Out", password_hash="x"
        )
        TeamMember.objects.create(team=self.team, user=self.outsider, role="member")

    def test_list_401(self):
        self.assertDetail(self.anon.get("/api/teams/"), 401, AUTH_DETAIL)

    def test_unknown_team_404(self):
        self.assertDetail(self.client.get("/api/teams/999999/"), 404, "Team not found")

    def test_create_validation_is_plain_field_map(self):
        self.assertFieldErrors(self.client.post("/api/teams/", {"name": ""}, format="json"), 400, "name")

    def test_non_lead_add_member_403(self):
        outsider = APIClient()
        outsider.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(self.outsider.id))}"
        )
        response = outsider.post(
            f"/api/teams/{self.team.id}/members/", {"user_id": str(self.user.id)}, format="json"
        )
        self.assertDetail(response, 403)


class MemoryErrorFormatTests(_Base):
    def test_node_401(self):
        self.assertDetail(self.anon.get("/api/memory/nodes/x/"), 401, AUTH_DETAIL)

    def test_node_404(self):
        self.assertDetail(self.client.get(f"/api/memory/nodes/{uuid.uuid4()}/"), 404)

    def test_save_validation_is_plain_field_map(self):
        body = self.assertFieldErrors(
            self.client.post("/api/memory/save/", {}, format="json"), 400
        )
        self.assertTrue(body)


class ChatErrorFormatTests(_Base):
    def test_rooms_401(self):
        self.assertDetail(self.anon.get("/api/chat/rooms/"), 401, AUTH_DETAIL)

    def test_unknown_room_404(self):
        self.assertDetail(self.client.get("/api/chat/rooms/999999/"), 404, "Chat room not found.")

    def test_create_validation_is_plain_field_map(self):
        response = self.client.post("/api/chat/rooms/", {"title": "x" * 300}, format="json")
        self.assertFieldErrors(response, 400, "title")


class ModelRegistryErrorFormatTests(_Base):
    def test_401(self):
        self.assertDetail(self.anon.get("/api/model-registry/"), 401, AUTH_DETAIL)

    def test_404(self):
        self.assertDetail(self.client.get("/api/model-registry/999999/"), 404)

    def test_validation_is_plain_field_map(self):
        role, _ = Role.objects.get_or_create(name="admin")
        UserRole.objects.get_or_create(user=self.user, role=role)
        self.assertFieldErrors(
            self.client.post("/api/model-registry/", {}, format="json"), 400, "name"
        )

    def test_non_admin_write_403(self):
        self.assertDetail(self.client.post("/api/model-registry/", {}, format="json"), 403)


class UsageAndDashboardErrorFormatTests(_Base):
    def test_usage_401(self):
        self.assertDetail(self.anon.get("/api/usage/quota/"), 401, AUTH_DETAIL)

    def test_usage_quota_returns_default_quota(self):
        response = self.client.get("/api/usage/quota/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["plan_id"], "personal")

    def test_dashboard_401(self):
        self.assertDetail(self.anon.get("/api/dashboard/memory-activity/"), 401, AUTH_DETAIL)


class ContactErrorFormatTests(ErrorFormatAssertions, TestCase):
    def test_validation_is_plain_field_map_with_lists(self):
        with patch("contact.views.ContactRateThrottle.allow_request", return_value=True):
            response = APIClient().post(
                "/api/contact/",
                {"email": "nope"},
                format="json",
            )

        self.assertFieldErrors(response, 422, "email")

    def test_delivery_failure_is_detail(self):
        payload = {
            "name": "Ada",
            "email": "ada@example.com",
            "companyType": "other",
            "message": "Hello there, this is a message.",
        }

        with (
            patch("contact.views.ContactRateThrottle.allow_request", return_value=True),
            patch(
                "contact.views.ContactView._send_notification",
                side_effect=RuntimeError("SMTP-SECRET"),
            ),
            self.assertLogs("contact.views", level="ERROR"),
        ):
            response = APIClient().post(
                "/api/contact/",
                payload,
                format="json",
            )

        self.assertDetail(response, 503)
        self.assertNotIn("SMTP-SECRET", response.content.decode())