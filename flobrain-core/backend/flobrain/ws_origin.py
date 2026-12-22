"""WebSocket Origin check driven by settings.WEBSOCKET_ALLOWED_ORIGINS."""
from channels.security.websocket import OriginValidator
from django.conf import settings


class SettingsOriginValidator(OriginValidator):
    """OriginValidator that reads the allowed origins on every connection.

    Reading lazily keeps the list in step with settings (and lets tests use
    override_settings) instead of freezing it when asgi.py is imported.
    """

    def __init__(self, application):
        self.application = application

    @property
    def allowed_origins(self):
        return settings.WEBSOCKET_ALLOWED_ORIGINS
