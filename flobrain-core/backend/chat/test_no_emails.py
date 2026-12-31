"""Flo-Chat never shows a user's email address: names, @handles and
direct-message titles fall back to non-identifying values."""
from importlib import import_module

from django.apps import apps as django_apps
from django.core.cache import cache
from django.test import TestCase

from calendar_app.serializers import _person as calendar_person
from users.display import FALLBACK_NAME
from users.models import User

from .models import ChatRoom, Message
from .serializers import display_name, handle, person
from .test_support import client_for, make_room, make_user

SECRET = "private.person"


def nameless_user():
    user = make_user("tmp")
    user.username = None
    user.email = f"{SECRET}@example.test"
    user.save()
    return user


class HelperTests(TestCase):
    def test_named_user(self):
        user = make_user("Ada Lovelace")
        self.assertEqual(display_name(user), "Ada Lovelace")
        self.assertEqual(handle(user), "@adalovelace")

    def test_nameless_user_never_shows_email(self):
        user = nameless_user()
        self.assertEqual(display_name(user), FALLBACK_NAME)
        self.assertEqual(handle(user), f"@user-{user.id.hex[:8]}")
        self.assertNotIn(SECRET, str(person(user, online_ids=set())))
        self.assertNotIn(SECRET, str(calendar_person(user)))

    def test_system_sender_name_is_unchanged(self):
        self.assertEqual(display_name(None), "FloBrain")


class ApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.ana = make_user("Ana")
        self.hidden = nameless_user()

    def test_direct_message_title_and_peer_hide_email(self):
        response = client_for(self.ana).post(
            "/api/chat/direct/", {"user_id": str(self.hidden.id)}, format="json"
        )
        self.assertIn(response.status_code, (200, 201), response.content)
        self.assertNotIn(SECRET, response.content.decode())
        room = ChatRoom.objects.get(kind=ChatRoom.KIND_DIRECT)
        self.assertEqual(room.title, f"Ana & {FALLBACK_NAME}")

    def test_room_members_and_messages_hide_email(self):
        room = make_room(self.ana, self.hidden)
        Message.objects.create(room=room, sender=self.hidden, content="hello")
        client = client_for(self.ana)
        for url in (
            f"/api/chat/rooms/{room.id}/",
            f"/api/chat/rooms/{room.id}/messages/",
        ):
            with self.subTest(url=url):
                response = client.get(url)
                self.assertEqual(response.status_code, 200, response.content)
                self.assertNotIn(SECRET, response.content.decode())


class MigrationTests(TestCase):
    def test_existing_direct_titles_are_rebuilt_without_emails(self):
        ana = make_user("Ana")
        hidden = nameless_user()
        key = ":".join(sorted([str(ana.id), str(hidden.id)]))
        room = ChatRoom.objects.create(
            title=f"Ana & {SECRET}@example.test",
            created_by=ana,
            kind=ChatRoom.KIND_DIRECT,
            direct_key=key,
        )
        group = make_room(ana, title="Mail me at team@example.test")

        migration = import_module("chat.migrations.0005_direct_titles_without_emails")
        migration.rename_direct_rooms(django_apps, None)

        room.refresh_from_db()
        group.refresh_from_db()
        self.assertEqual(room.title, f"Ana & {FALLBACK_NAME}")
        # Group rooms keep the title their members chose.
        self.assertEqual(group.title, "Mail me at team@example.test")
        self.assertTrue(User.objects.filter(id=hidden.id).exists())
