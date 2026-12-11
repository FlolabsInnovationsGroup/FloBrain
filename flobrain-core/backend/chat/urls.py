from django.urls import path

from .views import (
    ChatRoomDetailView,
    ChatRoomListView,
    ChatRoomMembersView,
    ChatRoomMessagesView,
    ChatRoomResourceDetailView,
    ChatRoomResourceListView,
)

urlpatterns = [
    path(
        "rooms/",
        ChatRoomListView.as_view(),
        name="chat-room-list",
    ),
    path(
        "rooms/<int:room_id>/",
        ChatRoomDetailView.as_view(),
        name="chat-room-detail",
    ),
    path(
        "rooms/<int:room_id>/messages/",
        ChatRoomMessagesView.as_view(),
        name="chat-room-messages",
    ),
    path(
        "rooms/<int:room_id>/members/",
        ChatRoomMembersView.as_view(),
        name="chat-room-members",
    ),
    path(
        "rooms/<int:room_id>/members/<uuid:user_id>/",
        ChatRoomMembersView.as_view(),
        name="chat-room-member-detail",
    ),
    path(
        "rooms/<int:room_id>/resources/",
        ChatRoomResourceListView.as_view(),
        name="chat-room-resources",
    ),
    path(
        "rooms/<int:room_id>/resources/<int:resource_id>/",
        ChatRoomResourceDetailView.as_view(),
        name="chat-room-resource-detail",
    ),
]
