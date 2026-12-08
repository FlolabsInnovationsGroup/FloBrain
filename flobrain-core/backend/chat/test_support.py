"""Shared fixtures for the chat API tests."""
from rest_framework.test import APIClient

from users.jwt_utils import make_access_token
from users.models import User

from .models import ChatRoom, ChatRoomMember


def make_user(name):
    return User.objects.create(
        username=name,
        email=f"{name.lower()}@example.test",
        password_hash="unused",
    )


def make_room(admin, *members, title="Room"):
    room = ChatRoom.objects.create(title=title, created_by=admin)
    ChatRoomMember.objects.create(room=room, user=admin, role=ChatRoomMember.ROLE_ADMIN)
    for member in members:
        ChatRoomMember.objects.create(room=room, user=member, role=ChatRoomMember.ROLE_MEMBER)
    return room


def client_for(user=None):
    client = APIClient()
    if user is not None:
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")
    return client
