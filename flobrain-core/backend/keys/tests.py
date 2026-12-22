"""Saving a personal provider key needs CREDENTIAL_ENCRYPTION_KEY."""
import base64
import secrets

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from users.jwt_utils import make_access_token
from users.models import User

from .checks import credential_encryption_key_check
from .models import CredentialVersion, ProviderCredential

URL = "/api/keys/"
VALID_KEY = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()


class KeyEncryptionConfigTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="keys@example.com", username="Keys", password_hash="x")
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(self.user.id))}")
        self.body = {"provider": ProviderCredential.PROVIDER_CHOICES[0][0], "api_key": "sk-test-1234567890"}

    @override_settings(CREDENTIAL_ENCRYPTION_KEY="")
    def test_missing_key_gives_clear_503_and_stores_nothing(self):
        response = self.client.post(URL, self.body, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertIn("detail", response.json())
        self.assertNotIn("CREDENTIAL_ENCRYPTION_KEY", response.content.decode())
        self.assertFalse(ProviderCredential.objects.exists())
        self.assertFalse(CredentialVersion.objects.exists())

    @override_settings(CREDENTIAL_ENCRYPTION_KEY="not!valid!base64")
    def test_malformed_key_also_gives_503(self):
        self.assertEqual(self.client.post(URL, self.body, format="json").status_code, 503)
        self.assertFalse(ProviderCredential.objects.exists())

    @override_settings(CREDENTIAL_ENCRYPTION_KEY=VALID_KEY)
    def test_configured_key_stores_encrypted_value(self):
        response = self.client.post(URL, self.body, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("api_key", response.json())
        stored = CredentialVersion.objects.get().encrypted_key
        self.assertNotIn(b"sk-test-1234567890", bytes(stored))

    def test_system_check_warns_only_when_missing(self):
        with override_settings(CREDENTIAL_ENCRYPTION_KEY=""):
            self.assertEqual([w.id for w in credential_encryption_key_check(None)], ["keys.W001"])
        with override_settings(CREDENTIAL_ENCRYPTION_KEY="too-short"):
            self.assertEqual([w.id for w in credential_encryption_key_check(None)], ["keys.W001"])
        with override_settings(CREDENTIAL_ENCRYPTION_KEY=VALID_KEY):
            self.assertEqual(credential_encryption_key_check(None), [])


class UserKeyRenameAndListTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="owner@example.com", username="Owner", password_hash="x")
        self.other = User.objects.create(email="other@example.com", username="Other", password_hash="x")
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(self.user.id))}")
        self.cred = self._make_key(self.user, "Work key")

    def _make_key(self, user, label, state=CredentialVersion.STATE_ACTIVE):
        cred = ProviderCredential.objects.create(
            user=user,
            scope_id=str(user.id),
            provider=ProviderCredential.PROVIDER_OPENAI,
            source=ProviderCredential.SOURCE_CUSTOMER,
            label=label,
        )
        CredentialVersion.objects.create(credential=cred, version=1, encrypted_key=b"x", state=state)
        return cred

    def _url(self, cred):
        return f"{URL}{cred.id}/"

    # --- rename ---------------------------------------------------------

    def test_owner_can_rename(self):
        response = self.client.patch(self._url(self.cred), {"label": "  Personal  "}, format="json")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["label"], "Personal")
        self.assertEqual(body["id"], str(self.cred.id))
        self.assertEqual(body["state"], CredentialVersion.STATE_ACTIVE)
        self.assertNotIn("api_key", body)
        self.cred.refresh_from_db()
        self.assertEqual(self.cred.label, "Personal")

    def test_label_is_sanitized_and_can_be_cleared(self):
        response = self.client.patch(self._url(self.cred), {"label": "<b>Team</b> key"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("<", response.json()["label"])
        response = self.client.patch(self._url(self.cred), {"label": ""}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["label"], "")

    def test_label_too_long_is_a_field_error(self):
        response = self.client.patch(self._url(self.cred), {"label": "x" * 256}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("label", response.json())

    def test_label_is_required(self):
        response = self.client.patch(self._url(self.cred), {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("label", response.json())

    def test_other_fields_are_rejected(self):
        for body in ({"label": "a", "api_key": "sk-new-12345678"}, {"provider": "openai"}, {"label": "a", "state": "active"}):
            response = self.client.patch(self._url(self.cred), body, format="json")
            self.assertEqual(response.status_code, 400, body)
            extra = next(k for k in body if k != "label")
            self.assertIn(extra, response.json())
        self.cred.refresh_from_db()
        self.assertEqual(self.cred.label, "Work key")

    def test_other_users_key_is_404(self):
        theirs = self._make_key(self.other, "Theirs")
        response = self.client.patch(self._url(theirs), {"label": "Mine now"}, format="json")
        self.assertEqual(response.status_code, 404)
        self.assertIn("detail", response.json())
        theirs.refresh_from_db()
        self.assertEqual(theirs.label, "Theirs")

    def test_deleted_key_is_404(self):
        self.assertEqual(self.client.delete(self._url(self.cred)).status_code, 204)
        response = self.client.patch(self._url(self.cred), {"label": "Back"}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_rename_requires_auth(self):
        response = APIClient().patch(self._url(self.cred), {"label": "x"}, format="json")
        self.assertEqual(response.status_code, 401)

    # --- listing ----------------------------------------------------------

    def test_list_hides_deleted_keys(self):
        pending = self._make_key(self.user, "Pending", state=CredentialVersion.STATE_PENDING)
        gone = self._make_key(self.user, "Gone")
        self.assertEqual(self.client.delete(self._url(gone)).status_code, 204)
        self._make_key(self.other, "Not mine")

        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        ids = {row["id"] for row in response.json()}
        self.assertEqual(ids, {str(self.cred.id), str(pending.id)})
        self.assertTrue(all(row["state"] is not None for row in response.json()))
        # The soft-deleted row is still kept for audit.
        self.assertTrue(ProviderCredential.objects.filter(id=gone.id).exists())

    def test_list_keeps_key_with_a_live_older_version(self):
        CredentialVersion.objects.create(
            credential=self.cred, version=2, encrypted_key=b"y", state=CredentialVersion.STATE_DELETED
        )
        rows = self.client.get(URL).json()
        self.assertEqual([row["id"] for row in rows], [str(self.cred.id)])
        self.assertEqual(rows[0]["version"], 1)
