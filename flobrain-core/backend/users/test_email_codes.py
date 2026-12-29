import re
from datetime import timedelta
from unittest import mock

from django.contrib.auth.hashers import check_password, make_password
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from users.auth_security import LoginLockout
from users.email_codes import PASSWORD_RESET, VERIFY_EMAIL, send_code
from users.models import EmailCode, User
from users.tasks import send_password_reset_code

STRONG = "Correct-Horse-Battery-9"
NEW_PASSWORD = "Another-Strong-Pass-42"


def make_user(name, verified=True, password=STRONG):
    return User.objects.create(
        username=name,
        email=f"{name}@example.test",
        password_hash=make_password(password),
        email_verified_at=timezone.now() if verified else None,
    )


def last_code() -> str:
    match = re.search(r"^\s+(\d{6})$", mail.outbox[-1].body, re.M)
    assert match, mail.outbox[-1].body
    return match.group(1)


def wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06d}"


def age_codes(user, seconds):
    EmailCode.objects.filter(user=user).update(created_at=timezone.now() - timedelta(seconds=seconds))


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_HOST="smtp.example.test",
    DEFAULT_FROM_EMAIL="FloBrain <no-reply@flobrain.ai>",
)
class _Base(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        # Keep the per-IP auth throttle out of the way; it has its own tests.
        patcher = mock.patch("users.auth_security.AuthRateThrottle.allow_request", return_value=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")


class SignUpCodeTests(_Base):
    def register(self, email="new@example.test"):
        return self.client.post(
            "/api/auth/register/", {"name": "New Person", "email": email, "password": STRONG}, format="json"
        )

    def test_register_emails_a_code_and_the_code_confirms_the_address(self):
        response = self.register()
        self.assertEqual(response.status_code, 201, response.content)
        self.assertTrue(response.json()["email_code_sent"])
        self.assertEqual(mail.outbox[0].subject, "Your FloBrain confirmation code")
        self.auth(response.json()["access_token"])

        confirmed = self.client.post("/api/auth/verify-email/", {"code": last_code()}, format="json")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        self.assertTrue(User.objects.get().email_verified_at)

    def test_only_a_hash_of_the_code_is_stored(self):
        self.register()
        code = last_code()
        stored = EmailCode.objects.get()
        self.assertNotIn(code, stored.code_hash)
        self.assertEqual(len(stored.code_hash), 64)

    def test_code_needs_the_signed_in_user(self):
        self.register()
        self.client.credentials()
        response = self.client.post("/api/auth/verify-email/", {"code": last_code()}, format="json")
        self.assertEqual(response.status_code, 401)

    def test_malformed_codes_are_rejected_without_counting(self):
        token = self.register().json()["access_token"]
        self.auth(token)
        for bad in ["12345", "1234567", "abcdef", "<script>", "١٢٣٤٥٦"]:
            response = self.client.post("/api/auth/verify-email/", {"code": bad}, format="json")
            self.assertEqual(response.status_code, 400, bad)
        self.assertEqual(EmailCode.objects.get().attempts, 0)

    def test_five_wrong_guesses_kill_the_code(self):
        token = self.register().json()["access_token"]
        code = last_code()
        self.auth(token)
        for _ in range(5):
            self.assertEqual(
                self.client.post("/api/auth/verify-email/", {"code": wrong(code)}, format="json").status_code, 400
            )
        response = self.client.post("/api/auth/verify-email/", {"code": code}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIsNone(User.objects.get().email_verified_at)

    @override_settings(EMAIL_CODE_TTL_SECONDS=600)
    def test_expired_code_is_refused(self):
        token = self.register().json()["access_token"]
        code = last_code()
        EmailCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.auth(token)
        self.assertEqual(self.client.post("/api/auth/verify-email/", {"code": code}, format="json").status_code, 400)

    def test_resend_waits_a_minute_then_retires_the_old_code(self):
        token = self.register().json()["access_token"]
        first = last_code()
        self.auth(token)

        too_soon = self.client.post("/api/auth/verify-email/resend/")
        self.assertEqual(too_soon.status_code, 429)
        self.assertTrue(int(too_soon["Retry-After"]) > 0)

        age_codes(User.objects.get(), 61)
        self.assertEqual(self.client.post("/api/auth/verify-email/resend/").status_code, 200)
        second = last_code()
        if first != second:
            self.assertEqual(
                self.client.post("/api/auth/verify-email/", {"code": first}, format="json").status_code, 400
            )
        self.assertEqual(self.client.post("/api/auth/verify-email/", {"code": second}, format="json").status_code, 200)

    def test_at_most_five_codes_an_hour(self):
        user = make_user("busy", verified=False)
        for _ in range(5):
            self.assertTrue(send_code(user, VERIFY_EMAIL).sent)
            age_codes(user, 61)
        blocked = send_code(user, VERIFY_EMAIL)
        self.assertFalse(blocked.sent)
        self.assertIsNotNone(blocked.retry_after)

    def test_a_reset_code_cannot_confirm_the_email(self):
        user = make_user("mixed", verified=False)
        send_code(user, PASSWORD_RESET)
        from users.auth_security import issue_tokens

        self.auth(issue_tokens(user)["access_token"])
        response = self.client.post("/api/auth/verify-email/", {"code": last_code()}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_no_smtp_means_no_code_and_resend_says_so(self):
        with override_settings(EMAIL_HOST=""):
            response = self.register()
            self.assertFalse(response.json()["email_code_sent"])
            age_codes(User.objects.get(), 61)
            self.auth(response.json()["access_token"])
            self.assertEqual(self.client.post("/api/auth/verify-email/resend/").status_code, 503)


class PasswordResetTests(_Base):
    def setUp(self):
        super().setUp()
        # Run the worker task inline.
        patcher = mock.patch(
            "users.tasks.send_password_reset_code.delay", side_effect=lambda uid: send_password_reset_code(uid)
        )
        self.delay = patcher.start()
        self.addCleanup(patcher.stop)

    def request_reset(self, email):
        return self.client.post("/api/auth/password-reset/", {"email": email}, format="json")

    def verify(self, email, code):
        return self.client.post("/api/auth/password-reset/verify/", {"email": email, "code": code}, format="json")

    def confirm(self, token, password=NEW_PASSWORD):
        return self.client.post(
            "/api/auth/password-reset/confirm/", {"reset_token": token, "new_password": password}, format="json"
        )

    def test_full_reset_signs_out_old_sessions_and_sets_the_password(self):
        user = make_user("forgetful")
        from users.auth_security import issue_tokens

        old_access = issue_tokens(user)["access_token"]

        self.assertEqual(self.request_reset("Forgetful@Example.test").status_code, 200)
        self.assertEqual(mail.outbox[0].subject, "Your FloBrain password reset code")
        token = self.verify("forgetful@example.test", last_code()).json()["reset_token"]

        done = self.confirm(token)
        self.assertEqual(done.status_code, 200, done.content)
        self.assertIn("access_token", done.json())
        user.refresh_from_db()
        self.assertTrue(check_password(NEW_PASSWORD, user.password_hash))

        self.auth(old_access)
        self.assertEqual(self.client.get("/api/profile/").status_code, 401)
        self.client.credentials()
        signin = self.client.post(
            "/api/auth/signin/", {"email": "forgetful@example.test", "password": NEW_PASSWORD}, format="json"
        )
        self.assertEqual(signin.status_code, 200)

    def test_unknown_email_gets_the_same_answer_and_no_email(self):
        make_user("known")
        known = self.request_reset("known@example.test")
        unknown = self.request_reset("nobody@example.test")
        self.assertEqual(known.status_code, unknown.status_code)
        self.assertEqual(known.json(), unknown.json())
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.verify("nobody@example.test", "123456").status_code, 400)

    def test_wrong_code_counts_and_five_kill_it(self):
        make_user("target")
        self.request_reset("target@example.test")
        code = last_code()
        for _ in range(5):
            self.assertEqual(self.verify("target@example.test", wrong(code)).status_code, 400)
        self.assertEqual(self.verify("target@example.test", code).status_code, 400)

    def test_code_and_reset_token_work_only_once(self):
        make_user("once")
        self.request_reset("once@example.test")
        code = last_code()
        token = self.verify("once@example.test", code).json()["reset_token"]
        self.assertEqual(self.verify("once@example.test", code).status_code, 400)
        self.assertEqual(self.confirm(token).status_code, 200)
        self.assertEqual(self.confirm(token, "Yet-Another-Pass-77").status_code, 400)

    def test_weak_password_is_refused_and_token_stays_usable(self):
        make_user("weak")
        self.request_reset("weak@example.test")
        token = self.verify("weak@example.test", last_code()).json()["reset_token"]
        self.assertEqual(self.confirm(token, "password").status_code, 400)
        self.assertEqual(self.confirm(token).status_code, 200)

    def test_tampered_token_is_refused(self):
        make_user("tamper")
        self.request_reset("tamper@example.test")
        token = self.verify("tamper@example.test", last_code()).json()["reset_token"]
        self.assertEqual(self.confirm(token[:-2] + "xx").status_code, 400)

    @override_settings(EMAIL_CODE_TTL_SECONDS=600)
    def test_reset_token_expires(self):
        make_user("slow")
        self.request_reset("slow@example.test")
        token = self.verify("slow@example.test", last_code()).json()["reset_token"]
        with mock.patch("django.core.signing.time.time", return_value=timezone.now().timestamp() + 601):
            self.assertEqual(self.confirm(token).status_code, 400)

    def test_reset_confirms_the_email_and_clears_the_lockout(self):
        user = make_user("locked", verified=False)
        for _ in range(5):
            LoginLockout.record_failure(user.email)
        self.assertTrue(LoginLockout.is_locked(user.email))
        self.request_reset(user.email)
        token = self.verify(user.email, last_code()).json()["reset_token"]
        self.assertEqual(self.confirm(token).status_code, 200)
        user.refresh_from_db()
        self.assertIsNotNone(user.email_verified_at)
        self.assertFalse(LoginLockout.is_locked(user.email))

    def test_repeat_requests_inside_a_minute_send_one_email(self):
        make_user("eager")
        for _ in range(3):
            self.assertEqual(self.request_reset("eager@example.test").status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

    def test_bad_input_is_rejected(self):
        self.assertEqual(self.request_reset("not-an-email").status_code, 400)
        self.assertEqual(self.request_reset("a" * 300 + "@x.test").status_code, 400)
        self.assertEqual(self.verify("a@x.test", "12ab56").status_code, 400)
        self.assertEqual(self.confirm("").status_code, 400)

    def test_queue_failure_still_answers_the_same(self):
        make_user("offline")
        self.delay.side_effect = RuntimeError("broker down")
        response = self.request_reset("offline@example.test")
        self.assertEqual(response.status_code, 200)
