"""Shared fixtures for the chat API tests."""
from rest_framework.test import APIClient

from users.jwt_utils import make_access_token
from users.models import User

from .models import ChatRoom, ChatRoomMember


def make_user(name, *, shared_team=True):
    """
    A user. By default everyone joins one shared team, so they can find
    (and add) each other: chat only lets you add people from your directory.
    """
    user = User.objects.create(
        username=name,
        email=f"{name.lower()}@example.test",
        password_hash="unused",
    )
    if shared_team:
        from teams.models import Team, TeamMember

        team = Team.objects.filter(name="Chat test team").first()
        if team is None:
            team = Team.objects.create(name="Chat test team", created_by=user)
        TeamMember.objects.create(team=team, user=user, role="member")
    return user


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


async def close_quietly(*communicators):
    """Disconnect test WebSocket clients, ignoring ones already closed.

    Always call it in ``finally``: an open socket keeps the Redis channel
    layer's receive lock bound to the test's event loop, which breaks the
    next WebSocket test (CI uses Redis, not the in-memory layer).
    """
    for communicator in communicators:
        try:
            await communicator.disconnect()
        except Exception:
            pass


def fresh_channel_layer():
    """Give the next test its own channel layer instance.

    Every test runs its sockets in a new event loop (async_to_sync), but
    the channel layer is a process-wide singleton. With Redis (as in CI)
    its receive lock is bound to the loop that first used it, so state
    left by one test must not leak into the next. Production processes
    have a single event loop and never need this.
    """
    from channels.layers import channel_layers

    channel_layers.backends = {}
