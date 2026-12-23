from django.urls import path

from .views import (
    ChatAttachmentDownloadView,
    ChatAttachmentUploadView,
    ChatRoomDetailView,
    DirectRoomView,
    ChatRoomListView,
    ChatRoomMembersView,
    ChatRoomMessagesView,
    ChatRoomResourceDetailView,
    ChatRoomResourceDownloadView,
    ChatRoomResourceListView,
)

urlpatterns = [
    path(
        "rooms/<int:room_id>/attachments/",
        ChatAttachmentUploadView.as_view(),
        name="chat-room-attachments",
    ),
    path(
        "rooms/<int:room_id>/attachments/<int:attachment_id>/download/",
        ChatAttachmentDownloadView.as_view(),
        name="chat-room-attachment-download",
    ),
    path("direct/", DirectRoomView.as_view(), name="chat-direct"),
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
    path(
        "rooms/<int:room_id>/resources/<int:resource_id>/download/",
        ChatRoomResourceDownloadView.as_view(),
        name="chat-room-resource-download",
    ),
]
