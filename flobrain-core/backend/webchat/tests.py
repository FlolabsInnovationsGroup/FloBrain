"""
Tests for the webchat public chat endpoint.
"""
from unittest.mock import MagicMock, patch

from django.test import TestCase
from rest_framework.test import APIClient

from .models import WebChatChannel

URL = "/api/v2/public/chat/{site_key}/messages"
ORIGIN = "https://spacebuddy.example.com"


def _make_channel(**kwargs):
    defaults = {
        "name": "Space Buddy",
        "allowed_origins": [ORIGIN],
        "system_prompt": "You are a helpful space assistant.",
        "is_active": True,
    }
    defaults.update(kwargs)
    return WebChatChannel.objects.create(**defaults)


def _mock_llm(reply="Hello from AI"):
    result = MagicMock()
    result.generated_response = reply
    adapter = MagicMock()
    adapter.generate.return_value = result
    return adapter


class PublicChatViewTests(TestCase):

    def setUp(self):
        self.client = APIClient()

    # --- channel lookup ---

    def test_unknown_site_key_returns_404(self):
        fake_key = "00000000-0000-0000-0000-000000000000"
        response = self.client.post(
            URL.format(site_key=fake_key),
            {"message": "hello"},
            format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_inactive_channel_returns_404(self):
        channel = _make_channel(is_active=False)
        response = self.client.post(
            URL.format(site_key=channel.site_key),
            {"message": "hello"},
            format="json",
            HTTP_ORIGIN=ORIGIN,
        )
        self.assertEqual(response.status_code, 404)

    # --- origin enforcement ---

    def test_disallowed_origin_returns_403(self):
        channel = _make_channel()
        response = self.client.post(
            URL.format(site_key=channel.site_key),
            {"message": "hello"},
            format="json",
            HTTP_ORIGIN="https://evil.example.com",
        )
        self.assertEqual(response.status_code, 403)

    def test_no_origin_header_is_allowed(self):
        """Non-browser callers (server-side) have no Origin; they pass through."""
        channel = _make_channel()
        with patch("webchat.views.get_llm_adapter", return_value=_mock_llm()):
            response = self.client.post(
                URL.format(site_key=channel.site_key),
                {"message": "hello"},
                format="json",
            )
        self.assertEqual(response.status_code, 200)

    # --- input validation ---

    def test_missing_message_returns_400(self):
        channel = _make_channel()
        response = self.client.post(
            URL.format(site_key=channel.site_key),
            {},
            format="json",
            HTTP_ORIGIN=ORIGIN,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("details", response.json())

    def test_empty_message_returns_400(self):
        channel = _make_channel()
        response = self.client.post(
            URL.format(site_key=channel.site_key),
            {"message": "   "},
            format="json",
            HTTP_ORIGIN=ORIGIN,
        )
        self.assertEqual(response.status_code, 400)

    def test_oversized_message_returns_400(self):
        channel = _make_channel()
        response = self.client.post(
            URL.format(site_key=channel.site_key),
            {"message": "x" * 2001},
            format="json",
            HTTP_ORIGIN=ORIGIN,
        )
        self.assertEqual(response.status_code, 400)

    # --- success ---

    def test_valid_request_returns_reply(self):
        channel = _make_channel()
        with patch("webchat.views.get_llm_adapter", return_value=_mock_llm("Mars is the fourth planet.")):
            response = self.client.post(
                URL.format(site_key=channel.site_key),
                {"message": "Take me to Mars"},
                format="json",
                HTTP_ORIGIN=ORIGIN,
            )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["reply"], "Mars is the fourth planet.")
        self.assertEqual(data["channel"], "Space Buddy")

    def test_response_has_cors_header(self):
        channel = _make_channel()
        with patch("webchat.views.get_llm_adapter", return_value=_mock_llm()):
            response = self.client.post(
                URL.format(site_key=channel.site_key),
                {"message": "hello"},
                format="json",
                HTTP_ORIGIN=ORIGIN,
            )
        self.assertEqual(response["Access-Control-Allow-Origin"], ORIGIN)

    def test_llm_failure_returns_503(self):
        channel = _make_channel()
        broken = MagicMock()
        broken.generate.side_effect = RuntimeError("LLM offline")
        with patch("webchat.views.get_llm_adapter", return_value=broken):
            response = self.client.post(
                URL.format(site_key=channel.site_key),
                {"message": "hello"},
                format="json",
                HTTP_ORIGIN=ORIGIN,
            )
        self.assertEqual(response.status_code, 503)

    # --- CORS preflight ---

    def test_options_preflight_returns_200_for_allowed_origin(self):
        channel = _make_channel()
        response = self.client.options(
            URL.format(site_key=channel.site_key),
            HTTP_ORIGIN=ORIGIN,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Access-Control-Allow-Origin"], ORIGIN)

    def test_options_preflight_returns_403_for_blocked_origin(self):
        channel = _make_channel()
        response = self.client.options(
            URL.format(site_key=channel.site_key),
            HTTP_ORIGIN="https://blocked.example.com",
        )
        self.assertEqual(response.status_code, 403)
