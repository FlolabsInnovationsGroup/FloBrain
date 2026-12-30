from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from unittest import mock
from urllib.parse import quote

from asgiref.sync import async_to_sync, sync_to_async
from channels.testing import WebsocketCommunicator
from django.core.cache import cache
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from calendar_app.models import CalendarEvent, MeetingAttendee
from chat.test_support import close_quietly, fresh_channel_layer
from flobrain.asgi import application
from users.jwt_utils import make_access_token
from users.models import User

MEETINGS = "/api/meetings/"
START = datetime(2026, 12, 30, 11, 0, tzinfo=dt_timezone.utc)


def make_user(name):
    return User.objects.create(
        email=f"{name}@example.com",
        username=name,
        password_hash="x",
    )


class WaitingRoomApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.host = make_user("host")
        self.ana = make_user("ana")
        self.ben = make_user("ben")
        self.outsider = make_user("outsider")

        self.event = CalendarEvent.objects.create(
            title="Design review",
            event_type="meeting",
            date=date(2026, 12, 30),
            start_time=time(11, 0),
            end_time=time(12, 0),
            timezone="UTC",
            owner=self.host,
            location="Room A",
            join_url="https://meet.google.com/design-review",
        )
        MeetingAttendee.objects.create(event=self.event, user=self.host)
        MeetingAttendee.objects.create(event=self.event, user=self.ana)
        MeetingAttendee.objects.create(event=self.event, user=self.ben)

        self.previous = CalendarEvent.objects.create(
            title="Earlier meeting",
            event_type="meeting",
            date=date(2026, 12, 30),
            start_time=time(10, 0),
            end_time=time(11, 0),
            timezone="UTC",
            owner=self.outsider,
            location="Room A",
        )

    def tearDown(self):
        cache.clear()

    def auth(self, user):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}"
        )

    def url(self):
        return f"{MEETINGS}{self.event.id}/waiting-room/"

    def at(self):
        return {"at": START.isoformat()}

    def test_requires_authentication_and_visibility(self):
        response = self.client.get(self.url(), self.at())
        self.assertEqual(response.status_code, 401)

        self.auth(self.outsider)
        response = self.client.get(self.url(), self.at())
        self.assertEqual(response.status_code, 404)

    def test_rejects_missing_or_invalid_occurrence(self):
        self.auth(self.ana)
        self.assertEqual(self.client.get(self.url()).status_code, 400)
        self.assertEqual(
            self.client.get(
                self.url(),
                {"at": "2026-12-30T11:00:00"},
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.get(
                self.url(),
                {"at": "2026-12-30T11:30:00+00:00"},
            ).status_code,
            404,
        )

    def test_reports_current_meeting_and_wait(self):
        self.auth(self.ana)
        now = datetime(2026, 12, 30, 10, 45, tzinfo=dt_timezone.utc)
        with mock.patch("django.utils.timezone.now", return_value=now):
            response = self.client.get(self.url(), self.at())

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["server_time"], now.isoformat())
        self.assertEqual(data["current_meeting"]["title"], "Earlier meeting")
        self.assertEqual(
            data["current_meeting"]["scheduled_end_at"],
            "2026-12-30T11:00:00+00:00",
        )
        self.assertEqual(data["estimated_wait_minutes"], 15)
        self.assertEqual(data["participants"], [])
        self.assertEqual(data["invited_count"], 3)

    def test_same_join_link_also_blocks_the_room(self):
        self.previous.location = "Elsewhere"
        self.previous.join_url = self.event.join_url
        self.previous.save(update_fields=["location", "join_url"])

        self.auth(self.ana)
        now = datetime(2026, 12, 30, 10, 55, tzinfo=dt_timezone.utc)
        with mock.patch("django.utils.timezone.now", return_value=now):
            data = self.client.get(self.url(), self.at()).json()
        self.assertEqual(data["current_meeting"]["title"], "Earlier meeting")
        self.assertEqual(data["estimated_wait_minutes"], 5)

    def test_room_is_free_once_earlier_meeting_ends(self):
        self.auth(self.ana)
        now = datetime(2026, 12, 30, 11, 0, tzinfo=dt_timezone.utc)
        with mock.patch("django.utils.timezone.now", return_value=now):
            data = self.client.get(self.url(), self.at()).json()
        self.assertIsNone(data["current_meeting"])
        self.assertEqual(data["estimated_wait_minutes"], 0)

    def test_participants_join_leave_and_put_self_first(self):
        now = datetime(2026, 12, 30, 10, 45, tzinfo=dt_timezone.utc)
        with mock.patch("django.utils.timezone.now", return_value=now):
            self.auth(self.ana)
            response = self.client.post(self.url(), self.at())
            self.assertEqual(response.status_code, 200)
            first = response.json()["participants"]
            self.assertEqual(len(first), 1)
            self.assertEqual(first[0]["name"], "ana")
            self.assertTrue(first[0]["is_you"])
            self.assertEqual(first[0]["initials"], "AN")

            self.auth(self.ben)
            self.client.post(self.url(), self.at())

            as_ben = self.client.get(self.url(), self.at()).json()["participants"]
            self.assertEqual([p["name"] for p in as_ben], ["ben", "ana"])
            self.assertEqual([p["is_you"] for p in as_ben], [True, False])

            self.auth(self.ana)
            as_ana = self.client.get(self.url(), self.at()).json()["participants"]
            self.assertEqual([p["name"] for p in as_ana], ["ana", "ben"])
            self.assertEqual([p["is_you"] for p in as_ana], [True, False])

            self.assertEqual(self.client.delete(self.url(), self.at()).status_code, 204)
            remaining = self.client.get(self.url(), self.at()).json()["participants"]
            self.assertEqual([p["name"] for p in remaining], ["ben"])

    def test_waiting_status_expires_after_sixty_seconds(self):
        now = datetime(2026, 12, 30, 10, 45, tzinfo=dt_timezone.utc)
        with mock.patch("django.utils.timezone.now", return_value=now):
            self.auth(self.ana)
            self.client.post(self.url(), self.at())

        later = now + timedelta(seconds=61)
        with mock.patch("django.utils.timezone.now", return_value=later):
            self.auth(self.ben)
            data = self.client.get(self.url(), self.at()).json()
        self.assertEqual(data["participants"], [])


class WaitingRoomWebSocketTests(TransactionTestCase):
    def setUp(self):
        fresh_channel_layer()
        cache.clear()
        self.host = make_user("host")
        self.ana = make_user("ana")
        self.ben = make_user("ben")
        self.event = CalendarEvent.objects.create(
            title="Design review",
            event_type="meeting",
            date=date(2026, 12, 30),
            start_time=time(11, 0),
            end_time=time(12, 0),
            timezone="UTC",
            owner=self.host,
            location="Room A",
        )
        MeetingAttendee.objects.create(event=self.event, user=self.ana)
        MeetingAttendee.objects.create(event=self.event, user=self.ben)

    def test_unauthorized_socket_is_rejected(self):
        async def body():
            comm = WebsocketCommunicator(
                application,
                f"/ws/meetings/{self.event.id}/waiting-room/?at={quote(START.isoformat())}",
                headers=[(b"host", b"localhost"), (b"origin", b"http://localhost")],
            )
            connected, code = await comm.connect(timeout=3)
            self.assertFalse(connected)
            self.assertEqual(code, 4401)
            await close_quietly(comm)

        async_to_sync(body)()

    def test_join_broadcasts_to_waiting_users(self):
        now = datetime(2026, 12, 30, 10, 45, tzinfo=dt_timezone.utc)

        async def body():
            path = f"/ws/meetings/{self.event.id}/waiting-room/?token={{token}}&at={quote(START.isoformat())}"
            headers = [(b"host", b"localhost"), (b"origin", b"http://localhost")]
            ana_ws = WebsocketCommunicator(
                application,
                path.format(token=make_access_token(str(self.ana.id))),
                headers=headers,
            )
            ben_ws = WebsocketCommunicator(
                application,
                path.format(token=make_access_token(str(self.ben.id))),
                headers=headers,
            )
            try:
                self.assertTrue((await ana_ws.connect(timeout=3))[0])
                self.assertTrue((await ben_ws.connect(timeout=3))[0])

                def post_as_ana():
                    client = APIClient()
                    client.credentials(
                        HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(self.ana.id))}"
                    )
                    return client.post(
                        f"{MEETINGS}{self.event.id}/waiting-room/",
                        {"at": START.isoformat()},
                        format="json",
                    )

                with mock.patch("django.utils.timezone.now", return_value=now):
                    response = await sync_to_async(post_as_ana, thread_sensitive=True)()
                self.assertEqual(response.status_code, 200)

                ana_frame = await ana_ws.receive_json_from(timeout=3)
                ben_frame = await ben_ws.receive_json_from(timeout=3)
                self.assertEqual(ana_frame["event"], "waiting_room.updated")
                self.assertEqual(
                    [p["name"] for p in ana_frame["participants"]],
                    ["ana"],
                )
                self.assertTrue(ana_frame["participants"][0]["is_you"])
                self.assertEqual(
                    ben_frame["participants"][0]["is_you"],
                    False,
                )
            finally:
                await close_quietly(ana_ws, ben_ws)

        async_to_sync(body)()
