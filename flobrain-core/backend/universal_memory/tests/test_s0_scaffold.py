"""Universal Memory tests for the S0 scaffold.

Owner seat: M1. Proves the app is registered but dark (ADR-010), the error
envelope (03-CONTRACTS.md section 1.1) and the pinned adapter contract
(04-INTERFACES.md section 6). No memory behaviour exists yet.
"""
import dataclasses
import importlib
import os
import runpy
import uuid
from unittest import mock

from django.apps import apps
from django.conf import settings
from django.test import SimpleTestCase, override_settings
from django.urls import resolve

from universal_memory import urls as um_urls
from universal_memory.adapters.base import (
    BaseMemoryAdapter,
    Capabilities,
    Checkpoint,
    NormalizedMessage,
    NormalizedRecord,
)
from universal_memory.api.envelope import error, unauthorized


class FeatureFlagTests(SimpleTestCase):
    def _reload_urls(self, enabled):
        self.addCleanup(importlib.reload, um_urls)
        with override_settings(UM_ENABLED=enabled):
            return importlib.reload(um_urls)

    def _settings_with(self, **env):
        """Evaluate settings.py on its own, without the local .env or the live settings."""
        clean = {k: v for k, v in os.environ.items() if not k.startswith("UM_")}
        with mock.patch.dict(os.environ, {**clean, "DEBUG": "True", **env}, clear=True):
            with mock.patch("dotenv.load_dotenv"):
                return runpy.run_path(str(settings.BASE_DIR / "flobrain" / "settings.py"))

    def test_app_is_installed(self):
        self.assertTrue(apps.is_installed("universal_memory"))

    def test_flag_is_off_by_default(self):
        self.assertIs(self._settings_with()["UM_ENABLED"], False)
        self.assertIs(self._settings_with(UM_ENABLED="True")["UM_ENABLED"], True)

    def test_no_routes_when_the_flag_is_off(self):
        module = self._reload_urls(False)
        self.assertEqual(module.urlpatterns, [])
        self.assertIsNot(module.urlpatterns, module.routes)

    def test_routes_are_mounted_when_the_flag_is_on(self):
        module = self._reload_urls(True)
        self.assertIs(module.urlpatterns, module.routes)

    def test_memory_urls_answer_404(self):
        self.assertEqual(self.client.get("/api/v2/me/memory/").status_code, 404)

    def test_public_chat_route_still_resolves(self):
        match = resolve(f"/api/v2/public/chat/{uuid.uuid4()}/messages/")
        self.assertEqual(match.url_name, "webchat_public_messages_slash")


class ErrorEnvelopeTests(SimpleTestCase):
    def test_detail_and_code_only(self):
        response = error(404, "not_found", "Not found.")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data, {"detail": "Not found.", "code": "not_found"})

    def test_field_errors_are_nested(self):
        response = error(
            400, "validation_error", "Invalid input.", errors={"content": ["This field is required."]}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data,
            {
                "detail": "Invalid input.",
                "code": "validation_error",
                "errors": {"content": ["This field is required."]},
            },
        )

    def test_unauthorized_carries_a_code(self):
        response = unauthorized()
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["code"], "authentication_required")
        self.assertTrue(response.data["detail"])


class _ListAdapter(BaseMemoryAdapter):
    """The smallest complete adapter: serves records from a list."""

    provider = "other"
    version = "1.0.0"

    def __init__(self, records):
        self._records = records

    def detect(self, entries, peek):
        return True

    def validate(self, manifest):
        return manifest

    def enumerate_records(self, manifest, checkpoint=None):
        start = checkpoint.position if checkpoint else 0
        for position, record in enumerate(self._records[start:], start + 1):
            yield record, Checkpoint(last_record_id=record.record_id, position=position)

    def capabilities(self):
        return Capabilities(self.provider, self.version, ("json",), ("paste",), (), ())


def _record(record_id):
    message = NormalizedMessage("m1", "user", "synthetic text", None, None, {})
    return NormalizedRecord(record_id, "other", "Title", None, None, (message,), "a.json", ())


class AdapterContractTests(SimpleTestCase):
    def test_incomplete_adapter_cannot_be_instantiated(self):
        class Incomplete(BaseMemoryAdapter):
            def detect(self, entries, peek):
                return False

        with self.assertRaises(TypeError):
            Incomplete()

    def test_interface_supports_resuming_from_a_checkpoint(self):
        adapter = _ListAdapter([_record("a"), _record("b"), _record("c")])
        _, checkpoint = next(adapter.enumerate_records(None))
        resumed = [r.record_id for r, _ in adapter.enumerate_records(None, checkpoint)]
        self.assertEqual(resumed, ["b", "c"])

    def test_records_are_immutable(self):
        with self.assertRaises(dataclasses.FrozenInstanceError):
            _record("a").title = "changed"
