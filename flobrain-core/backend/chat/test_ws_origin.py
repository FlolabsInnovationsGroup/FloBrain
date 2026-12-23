"""The chat WebSocket only accepts browser origins in WEBSOCKET_ALLOWED_ORIGINS."""
from channels.testing import WebsocketCommunicator
from django.test import TransactionTestCase, override_settings

from flobrain.asgi import application
from users.jwt_utils import make_access_token

from .test_support import close_quietly, fresh_channel_layer, make_room, make_user

FRONTEND = "https://app.flobrain.example"


@override_settings(WEBSOCKET_ALLOWED_ORIGINS=[FRONTEND, "localhost"])
class WebSocketOriginTests(TransactionTestCase):
    def setUp(self):
        fresh_channel_layer()
        self.user = make_user("ws-origin")
        self.room = make_room(self.user)

    async def _connect(self, origin):
        headers = [(b"host", b"api.flobrain.example")]
        if origin is not None:
            headers.append((b"origin", origin.encode()))
        communicator = WebsocketCommunicator(
            application,
            f"/ws/chat/{self.room.id}/?token={make_access_token(str(self.user.id))}",
            headers=headers,
        )
        try:
            connected, _ = await communicator.connect(timeout=3)
        finally:
            await close_quietly(communicator)
        return connected

    async def test_frontend_origin_on_another_domain_is_accepted(self):
        self.assertTrue(await self._connect(FRONTEND))

    async def test_unknown_origin_is_refused(self):
        self.assertFalse(await self._connect("https://evil.example"))

    async def test_missing_origin_is_refused(self):
        self.assertFalse(await self._connect(None))

    async def test_scheme_must_match(self):
        self.assertFalse(await self._connect("http://app.flobrain.example"))


class WebSocketOriginDefaultsTests(TransactionTestCase):
    def test_default_includes_cors_and_csrf_origins(self):
        import importlib
        import os
        from unittest import mock

        from flobrain import settings as project_settings

        env = {
            "CORS_ALLOWED_ORIGINS": "https://flobrain.ai",
            "CSRF_TRUSTED_ORIGINS": "https://admin.flobrain.ai",
            "WEBSOCKET_ALLOWED_ORIGINS": "",
        }
        try:
            with mock.patch.dict(os.environ, env):
                reloaded = importlib.reload(project_settings)
                origins = reloaded.WEBSOCKET_ALLOWED_ORIGINS
        finally:
            importlib.reload(project_settings)
        self.assertIn("https://flobrain.ai", origins)
        self.assertIn("https://admin.flobrain.ai", origins)
        self.assertIn("localhost", origins)
