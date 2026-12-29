"""Regression tests for the security report of 16 December 2026 (flobrain-core findings).

Each class names the finding it covers. The cloud-service findings (1-3) are tested
in flobrain-cloud/tests, finding 10 in flobrain/test_outbound.py.
"""
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from docs.models import DocumentAttachment
from memory.models import MemoryNode
from memory.tier_3 import node_vault_uri
from notifications.models import Notification
from notion_sync.models import NotionMember
from projects.models import Project
from tasks.models import Board, Task
from teams.models import Team, TeamMember
from teams.testing import grant_team_lead
from users.auth_security import AuthRateThrottle, make_verification_token
from users.jwt_utils import make_access_token
from users.models import BlacklistedRefreshToken, User

STRONG = "Correct-Horse-Battery-9"
from users.email_codes import SendResult


def make_user(name, verified=True, **extra):
    return User.objects.create(
        username=name,
        email=f"{name}@example.test",
        password_hash="x",
        email_verified_at=timezone.now() if verified else None,
        **extra,
    )


class _Base(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def auth(self, user_or_token):
        token = user_or_token if isinstance(user_or_token, str) else make_access_token(str(user_or_token.id))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def register(self, email, password=STRONG, name="Someone"):
        self.client.credentials()
        return self.client.post(
            "/api/auth/register/", {"name": name, "email": email, "password": password}, format="json"
        )

    def signin(self, email, password=STRONG):
        self.client.credentials()
        return self.client.post("/api/auth/signin/", {"email": email, "password": password}, format="json")


class TeamLeadSelfPromotionTests(_Base):
    """Finding 5: no self-issued lead role, no org-wide directory, no silent enrolment."""

    def setUp(self):
        super().setUp()
        self.mallory = make_user("mallory")
        self.alice = grant_team_lead(make_user("alice"))
        self.bob = make_user("bob")
        self.alpha = Team.objects.create(name="Alpha", created_by=self.alice)
        TeamMember.objects.create(team=self.alpha, user=self.alice, role="lead")
        TeamMember.objects.create(team=self.alpha, user=self.bob, role="intern")

    def test_ordinary_user_cannot_create_a_team(self):
        self.auth(self.mallory)
        response = self.client.post("/api/teams/", {"name": "m-team"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Team.objects.filter(name="m-team").exists())
        self.assertFalse(TeamMember.objects.filter(user=self.mallory, role="lead").exists())

    def test_ordinary_user_still_sees_only_themself(self):
        self.auth(self.mallory)
        response = self.client.get("/api/users/?page_size=100")
        self.assertEqual([r["name"] for r in response.json()["results"]], ["mallory"])

    def test_approved_team_lead_can_create_a_team(self):
        self.auth(self.alice)
        response = self.client.post("/api/teams/", {"name": "Beta"}, format="json")
        self.assertEqual(response.status_code, 201, response.content)

    def test_profile_says_who_may_create_teams(self):
        self.auth(self.mallory)
        self.assertFalse(self.client.get("/api/profile/").json()["can_create_teams"])
        self.auth(self.alice)
        self.assertTrue(self.client.get("/api/profile/").json()["can_create_teams"])

    def test_lead_cannot_add_someone_they_cannot_see(self):
        plain_lead = make_user("plainlead")
        team = Team.objects.create(name="Gamma", created_by=self.alice)
        TeamMember.objects.create(team=team, user=plain_lead, role="lead")
        self.auth(plain_lead)
        response = self.client.post(
            f"/api/teams/{team.id}/members/", {"user_id": str(self.bob.id), "role": "intern"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(TeamMember.objects.filter(team=team, user=self.bob).exists())

    def test_added_user_is_notified(self):
        team = Team.objects.create(name="Delta", created_by=self.alice)
        TeamMember.objects.create(team=team, user=self.alice, role="lead")
        self.auth(self.alice)
        response = self.client.post(
            f"/api/teams/{team.id}/members/", {"user_id": str(self.mallory.id), "role": "member"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        note = Notification.objects.get(user=self.mallory, type="team_added")
        self.assertIn("Delta", note.message)

    def test_intern_list_does_not_leak_another_teams_project_name(self):
        secret = Project.objects.create(name="Confidential Acquisition", team=self.alpha, created_by=self.alice)
        board = Board.objects.create(team=self.alpha, board_type=Board.BOARD_TYPE_TEAM, name="Alpha Board")
        Task.objects.create(title="Deck", board=board, project=secret, assigned_to=self.bob, created_by=self.alice)
        other = Team.objects.create(name="Other", created_by=self.alice)
        other_lead = make_user("otherlead")
        TeamMember.objects.create(team=other, user=other_lead, role="lead")
        TeamMember.objects.create(team=other, user=self.bob, role="intern")
        self.auth(other_lead)
        rows = [r for r in self.client.get("/api/interns/").json() if r["team_id"] == other.id]
        self.assertEqual(len(rows), 1)
        self.assertNotEqual(rows[0]["project"], "Confidential Acquisition")


class EmailIdentityTests(_Base):
    """Finding 6: emails are case-insensitive and Notion data needs a confirmed address."""

    def test_email_is_stored_lower_case_and_case_variants_are_refused(self):
        self.assertEqual(self.register("Victim@Example.test").status_code, 201)
        self.assertEqual(User.objects.get().email, "victim@example.test")
        response = self.register("VICTIM@example.test")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(User.objects.count(), 1)

    def test_sign_in_ignores_case(self):
        self.register("person@example.test")
        self.assertEqual(self.signin("PERSON@Example.TEST").status_code, 200)

    def test_new_accounts_start_unverified_and_get_no_notion_data(self):
        NotionMember.objects.create(notion_id="m1", name="Victim", email="victim@example.test")
        with mock.patch("users.email_codes.send_code", return_value=SendResult(sent=True)) as send:
            self.register("victim@example.test")
        send.assert_called_once()
        user = User.objects.get()
        self.assertIsNone(user.email_verified_at)
        from notion_sync.services import member_for_user, tasks_for_user
        from notion_sync.sync import link_members_to_users

        link_members_to_users()
        self.assertIsNone(NotionMember.objects.get().user_id)
        self.assertIsNone(member_for_user(user))
        self.assertFalse(tasks_for_user(user).exists())

    def test_confirmation_link_verifies_and_links_notion(self):
        NotionMember.objects.create(notion_id="m1", name="Owner", email="owner@example.test")
        user = make_user("owner", verified=False)
        response = self.client.post(
            "/api/auth/verify-email/", {"token": make_verification_token(user)}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        user.refresh_from_db()
        self.assertIsNotNone(user.email_verified_at)
        self.assertEqual(NotionMember.objects.get().user_id, user.id)

    def test_bad_or_stale_links_are_refused(self):
        user = make_user("owner", verified=False)
        token = make_verification_token(user)
        self.assertEqual(self.client.post("/api/auth/verify-email/", {"token": "x" + token}, format="json").status_code, 400)
        # A link sent to an old address stops working after the email changes.
        User.objects.filter(id=user.id).update(email="new@example.test")
        self.assertEqual(self.client.post("/api/auth/verify-email/", {"token": token}, format="json").status_code, 400)

    def test_changing_email_needs_confirmation_again(self):
        user = make_user("owner")
        self.auth(user)
        with mock.patch("users.email_codes.send_code", return_value=SendResult(sent=True)) as send:
            response = self.client.patch("/api/profile/", {"email": "Other@Example.test"}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(response.json()["email_verified"])
        send.assert_called_once()
        user.refresh_from_db()
        self.assertEqual(user.email, "other@example.test")

    def test_profile_email_must_be_unique_ignoring_case(self):
        make_user("taken")
        user = make_user("owner")
        self.auth(user)
        response = self.client.patch("/api/profile/", {"email": "TAKEN@example.test"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_resend_confirmation(self):
        user = make_user("owner", verified=False)
        self.auth(user)
        with mock.patch("users.email_codes.send_code", return_value=SendResult(sent=True)) as send:
            self.assertEqual(self.client.post("/api/auth/verify-email/resend/").status_code, 200)
        send.assert_called_once()


class MemoryVaultUriTests(_Base):
    """Finding 7: a client can't point memory deletion at someone else's archive object."""

    def test_save_refuses_reserved_metadata_keys(self):
        user = make_user("attacker")
        self.auth(user)
        for key in ("vault_uri", "minhash_signature"):
            response = self.client.post(
                "/api/memory/save/",
                {"content": "benign", "metadata": {key: "s3://flobrain-cold-vault/archive/node_victim_deadbeef.zst.enc"}},
                format="json",
            )
            self.assertEqual(response.status_code, 400, response.content)

    @override_settings(MEMORY_COLD_STORAGE_BUCKET="flobrain-cold-vault")
    def test_only_the_nodes_own_archive_key_is_trusted(self):
        own = "s3://flobrain-cold-vault/archive/node_abc123_0123abcd.zst.enc"
        self.assertEqual(node_vault_uri("abc123", {"vault_uri": own}), own)
        for forged in (
            "s3://flobrain-cold-vault/archive/node_victim_0123abcd.zst.enc",
            "s3://other-bucket/archive/node_abc123_0123abcd.zst.enc",
            "s3://flobrain-cold-vault/archive/node_abc123_0123abcd.zst.enc/../x",
            "s3://flobrain-cold-vault/secrets.txt",
        ):
            self.assertIsNone(node_vault_uri("abc123", {"vault_uri": forged}), forged)

    @override_settings(MEMORY_COLD_STORAGE_BUCKET="flobrain-cold-vault")
    def test_deleting_a_node_with_a_forged_uri_deletes_nothing_in_s3(self):
        user = make_user("attacker")
        node = MemoryNode.objects.create(
            id="n1",
            owner_id=str(user.id),
            content="x",
            metadata={"vault_uri": "s3://flobrain-cold-vault/archive/node_victim_deadbeef.zst.enc"},
        )
        self.auth(user)
        with mock.patch("memory.views.delete_from_cold_storage") as delete, \
             self.captureOnCommitCallbacks(execute=True), \
             mock.patch("memory.views.delete_vectors"), mock.patch("memory.views.evict_from_active_buffer"):
            response = self.client.delete(f"/api/memory/nodes/{node.id}/")
        self.assertIn(response.status_code, (200, 204), response.content)
        delete.assert_not_called()


class SignInBruteForceTests(_Base):
    """Finding 8: sign-in lockout, per-IP limit and the password policy."""

    def setUp(self):
        super().setUp()
        self.register("target@example.test")

    @override_settings(LOGIN_MAX_FAILURES=5)
    def test_account_locks_after_repeated_failures(self):
        for _ in range(5):
            self.assertEqual(self.signin("target@example.test", "wrong-password").status_code, 401)
        locked = self.signin("target@example.test")
        self.assertEqual(locked.status_code, 429)
        self.assertIn("Retry-After", locked)
        # The lock is per address, case-insensitively.
        self.assertEqual(self.signin("TARGET@example.test").status_code, 429)

    def test_success_resets_the_counter(self):
        for _ in range(3):
            self.signin("target@example.test", "wrong-password")
        self.assertEqual(self.signin("target@example.test").status_code, 200)
        for _ in range(3):
            self.signin("target@example.test", "wrong-password")
        self.assertEqual(self.signin("target@example.test").status_code, 200)

    def test_auth_endpoints_are_rate_limited_per_ip(self):
        cache.clear()  # forget the sign-up in setUp
        with mock.patch.dict(AuthRateThrottle.THROTTLE_RATES, {"auth": "3/min"}):
            codes = [self.signin(f"nobody{i}@example.test", "x").status_code for i in range(4)]
        self.assertEqual(codes, [401, 401, 401, 429])

    def test_weak_passwords_are_refused(self):
        for weak in ("12345678", "password", "short"):
            response = self.register(f"new-{weak}@example.test", password=weak)
            self.assertEqual(response.status_code, 400, weak)
            self.assertIn("password", response.json())

    def test_change_password_checks_strength(self):
        token = self.signin("target@example.test").json()["access_token"]
        self.auth(token)
        response = self.client.post(
            "/api/profile/change-password/",
            {"current_password": STRONG, "new_password": "12345678"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)


class LegacyTaskAssignmentTests(_Base):
    """Finding 9: the legacy kanban PATCH follows the V2 assignment rules."""

    def test_personal_task_cannot_be_pushed_to_an_unrelated_user(self):
        owner = make_user("owner")
        stranger = make_user("stranger")
        board = Board.objects.create(name="Mine", board_type=Board.BOARD_TYPE_PERSONAL, owner=owner)
        task = Task.objects.create(title="Mine", board=board, created_by=owner)
        self.auth(owner)
        response = self.client.patch(
            f"/api/tasks/personal/tasks/{task.id}/", {"assigned_to": str(stranger.id)}, format="json"
        )
        self.assertEqual(response.status_code, 400, response.content)
        self.auth(stranger)
        titles = [t["title"] for t in self.client.get("/api/tasks/assigned-to-me/").json()]
        self.assertNotIn("Mine", titles)

    def test_team_member_cannot_reassign_a_team_task(self):
        lead, intern = make_user("lead"), make_user("intern")
        team = Team.objects.create(name="T", created_by=lead)
        TeamMember.objects.create(team=team, user=lead, role="lead")
        TeamMember.objects.create(team=team, user=intern, role="intern")
        board = Board.objects.create(team=team, board_type=Board.BOARD_TYPE_TEAM, name="T Board")
        task = Task.objects.create(title="Team", board=board, created_by=lead, assigned_to=lead)
        self.auth(intern)
        response = self.client.patch(
            f"/api/tasks/teams/{team.id}/tasks/{task.id}/", {"assigned_to": str(intern.id)}, format="json"
        )
        self.assertEqual(response.status_code, 403)
        task.refresh_from_db()
        self.assertEqual(task.assigned_to_id, lead.id)


class AttachmentUploadTests(_Base):
    """Finding 12: allowed types only, content must match, random storage names."""

    def upload(self, name, content, content_type="application/octet-stream"):
        return self.client.post(
            "/api/docs/attachments/",
            {"file": SimpleUploadedFile(name, content, content_type=content_type)},
            format="multipart",
        )

    def setUp(self):
        super().setUp()
        self.user = make_user("owner")
        self.auth(self.user)

    def test_html_and_svg_are_refused(self):
        for name, body in (("page.html", b"<script>alert(1)</script>"), ("x.svg", b"<svg onload=alert(1)>")):
            self.assertEqual(self.upload(name, body, "text/html").status_code, 400, name)
        self.assertEqual(DocumentAttachment.objects.count(), 0)

    def test_content_must_match_the_extension(self):
        self.assertEqual(self.upload("report.pdf", b"<html><script>alert(1)</script>").status_code, 400)
        self.assertEqual(self.upload("notes.txt", b"<!DOCTYPE html><script>x</script>").status_code, 400)
        self.assertEqual(self.upload("notes.txt", b"\x00\x01binary").status_code, 400)

    def test_valid_files_are_stored_under_a_random_name(self):
        for name, body in (("Q3 Report.pdf", b"%PDF-1.7 data"), ("notes.txt", "café".encode()), ("holiday.png", b"\x89PNG\r\n\x1a\nxx")):
            response = self.upload(name, body)
            self.assertEqual(response.status_code, 201, (name, response.content))
            attachment = DocumentAttachment.objects.get(id=response.json()["id"])
            self.assertEqual(attachment.name, name)
            self.assertNotIn(name.rsplit(".", 1)[0], attachment.file.name)
            self.assertRegex(attachment.file.name, r"^attachments/\d{4}/\d{2}/[0-9a-f]{32}\.[a-z]+$")
            attachment.file.delete(save=False)


class TokenRevocationTests(_Base):
    """Finding 13: sign-out and password change end sessions; refresh tokens rotate."""

    def setUp(self):
        super().setUp()
        self.register("me@example.test")
        self.tokens = self.signin("me@example.test").json()

    def get_profile(self, access):
        self.auth(access)
        return self.client.get("/api/profile/").status_code

    def refresh(self, token):
        self.client.credentials()
        return self.client.post("/api/auth/refresh/", {"refresh": token}, format="json")

    def test_sign_out_revokes_the_access_token(self):
        access, refresh = self.tokens["access_token"], self.tokens["refresh_token"]
        self.assertEqual(self.get_profile(access), 200)
        self.auth(access)
        self.assertEqual(self.client.post("/api/auth/signout/", {"refresh_token": refresh}, format="json").status_code, 200)
        self.assertEqual(self.get_profile(access), 401)
        self.assertEqual(self.refresh(refresh).status_code, 401)

    def test_refresh_rotates_the_refresh_token(self):
        response = self.refresh(self.tokens["refresh_token"])
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertNotEqual(body["refresh"], self.tokens["refresh_token"])
        self.assertEqual(self.get_profile(body["access"]), 200)
        self.assertEqual(self.refresh(body["refresh"]).status_code, 200)

    @override_settings(REFRESH_REUSE_GRACE_SECONDS=30)
    def test_reusing_a_rotated_refresh_token_ends_the_session(self):
        first = self.refresh(self.tokens["refresh_token"]).json()
        BlacklistedRefreshToken.objects.update(created_at=timezone.now() - timedelta(minutes=5))
        self.assertEqual(self.refresh(self.tokens["refresh_token"]).status_code, 401)
        # Everything issued in that session is now refused, including the new tokens.
        self.assertEqual(self.get_profile(first["access"]), 401)
        self.assertEqual(self.refresh(first["refresh"]).status_code, 401)

    @override_settings(REFRESH_REUSE_GRACE_SECONDS=30)
    def test_two_tabs_refreshing_together_do_not_end_the_session(self):
        first = self.refresh(self.tokens["refresh_token"]).json()
        self.assertEqual(self.refresh(self.tokens["refresh_token"]).status_code, 401)
        self.assertEqual(self.get_profile(first["access"]), 200)

    def test_only_one_of_two_racing_refreshes_gets_new_tokens(self):
        from users import views

        # Simulate the other request winning between the reuse check and the insert.
        with mock.patch.object(views, "_retire_for_rotation", return_value=False):
            self.assertEqual(self.refresh(self.tokens["refresh_token"]).status_code, 401)
        # The real helper refuses a token that is already retired.
        from users.jwt_utils import decode_token

        token = self.tokens["refresh_token"]
        payload = decode_token(token)
        self.assertTrue(views._retire_for_rotation(token, payload))
        self.assertFalse(views._retire_for_rotation(token, payload))

    def test_password_change_revokes_every_earlier_token(self):
        other_device = self.signin("me@example.test").json()
        self.auth(self.tokens["access_token"])
        response = self.client.post(
            "/api/profile/change-password/",
            {"current_password": STRONG, "new_password": "Another-Strong-Pass-42"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        fresh = response.json()
        for old in (self.tokens["access_token"], other_device["access_token"]):
            self.assertEqual(self.get_profile(old), 401)
        self.assertEqual(self.refresh(other_device["refresh_token"]).status_code, 401)
        # The device that changed the password keeps working with the returned tokens.
        self.assertEqual(self.get_profile(fresh["access_token"]), 200)
        self.assertEqual(self.refresh(fresh["refresh_token"]).status_code, 200)

    def test_tokens_from_before_this_change_still_work_until_they_expire(self):
        user = User.objects.get()
        legacy = make_access_token(str(user.id))  # no session id
        self.assertEqual(self.get_profile(legacy), 200)


class EmailSenderTests(_Base):
    """Emails go out from EMAIL_FROM, never from the SMTP username (an SES access key)."""

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        EMAIL_HOST="email-smtp.us-east-1.amazonaws.com",
        EMAIL_HOST_USER="AKIAEXAMPLEKEY",
        DEFAULT_FROM_EMAIL="FloBrain <no-reply@flobrain.ai>",
        FRONTEND_URL="https://www.flobrain.ai",
    )
    def test_code_email_uses_the_configured_sender(self):
        from django.core import mail

        from users.email_codes import VERIFY_EMAIL, send_code

        user = make_user("newcomer", verified=False)
        self.assertTrue(send_code(user, VERIFY_EMAIL).sent)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].from_email, "FloBrain <no-reply@flobrain.ai>")
