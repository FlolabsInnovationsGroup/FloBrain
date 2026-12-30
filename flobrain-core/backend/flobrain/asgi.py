
"""
ASGI config for flobrain project.

It exposes the ASGI callable as a module-level variable named ``application``.
"""

import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "flobrain.settings")

from django.core.asgi import get_asgi_application

# Initialize Django before importing application routing.
django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter
from flobrain.ws_origin import SettingsOriginValidator

from chat.routing import websocket_urlpatterns as chat_websocket_urlpatterns
from meetings.routing import websocket_urlpatterns as meeting_websocket_urlpatterns


application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        # Origin must be the frontend (see WEBSOCKET_ALLOWED_ORIGINS), not
        # just the backend host; blocks cross-site WebSocket hijacking.
        "websocket": SettingsOriginValidator(
            URLRouter(
                chat_websocket_urlpatterns + meeting_websocket_urlpatterns
            )
        ),
    }
)