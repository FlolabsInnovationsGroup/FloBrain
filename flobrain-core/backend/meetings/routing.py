from django.urls import path

from .consumers import WaitingRoomConsumer


websocket_urlpatterns = [
    path(
        "ws/meetings/<int:meeting_id>/waiting-room/",
        WaitingRoomConsumer.as_asgi(),
        name="meeting-waiting-room-websocket",
    ),
    path(
        "ws/meetings/<int:meeting_id>/waiting/",
        WaitingRoomConsumer.as_asgi(),
    ),
    path(
        "ws/meetings/<int:meeting_id>/",
        WaitingRoomConsumer.as_asgi(),
    ),
]
