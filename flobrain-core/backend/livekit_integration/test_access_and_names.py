"""LiveKit meeting tokens follow the meetings API's access rule, and the name
other people see is never the user's email address."""
from datetime import date, datetime, time, timezone as dt_timezone
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from calendar_app.models import CalendarEvent, MeetingAttendee
from meetings import waiting
from teams.models import Team, TeamMember
from users.display import FALLBACK_NAME, public_name
from users.jwt_utils import make_access_token
from users.models import User

TOKEN_URL = "/api/livekit/token/"


def _user(email, username=None):
    return User.objects.create(email=email, username=username, password_hash="unused")


@override_settings(
    LIVEKIT_URL="wss://test.livekit.cloud",
    LIVEKIT_API_KEY="test-key",
    LIVEKIT_API_SECRET="test-secret-that-is-long-enough-for-hs256",
)
class MeetingTokenAccessTests(TestCase):
    def setUp(self):
        self.host = _user("host@example.com", "Hana Host")
        self.member = _user("member@example.com", "Tomi Member")
        self.outsider = _user("outsider@example.com", "Olu Outsider")
        self.team = Team.objects.create(name="Robotics", created_by=self.host)
        TeamMember.objects.create(team=self.team, user=self.host, role="lead")
        TeamMember.objects.create(team=self.team, user=self.member, role="member")
        self.event = CalendarEvent.objects.create(
            title="Robotics weekly",
            event_type=CalendarEvent.TYPE_MEETING,
            date=date.today(),
            start_time=time(10, 0),
            end_time=time(11, 0),
            owner=self.host,
            team=self.team,
        )
        self.client = APIClient()

    def request_token(self, user, event_id=None):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")
        return self.client.post(
            TOKEN_URL,
            {"calendar_event_id": self.event.id if event_id is None else event_id},
            format="json",
        )

    def test_team_member_who_can_see_the_meeting_gets_a_token(self):
        # The meetings API shows team meetings to members; joining must match.
        detail = self.client
        detail.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(self.member.id))}")
        self.assertEqual(detail.get(f"/api/meetings/{self.event.id}/").status_code, 200)

        response = self.request_token(self.member)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data["room"], f"flobrain-meeting-{self.event.id}")
        self.assertTrue(response.data["token"])

    def test_user_outside_the_team_gets_404(self):
        self.assertEqual(self.request_token(self.outsider).status_code, 404)

    def test_invitee_outside_the_team_gets_a_token(self):
        MeetingAttendee.objects.create(event=self.event, user=self.outsider)
        self.assertEqual(self.request_token(self.outsider).status_code, 200)

    def test_bad_meeting_ids_get_404(self):
        for bad in ("abc", -1, 999999, True, "1; drop table"):
            with self.subTest(bad=bad):
                self.assertEqual(self.request_token(self.member, bad).status_code, 404)

    def test_non_meeting_event_gets_404(self):
        self.event.event_type = "event"
        self.event.save()
        self.assertEqual(self.request_token(self.host).status_code, 404)

    @patch("livekit_integration.views.api.AccessToken")
    def test_call_name_is_the_users_name(self, token_class):
        chain = token_class.return_value.with_identity.return_value
        chain.with_name.return_value.with_ttl.return_value.with_grants.return_value.to_jwt.return_value = "t"
        self.request_token(self.member)
        chain.with_name.assert_called_once_with("Tomi Member")

    @patch("livekit_integration.views.api.AccessToken")
    def test_call_name_never_falls_back_to_email(self, token_class):
        chain = token_class.return_value.with_identity.return_value
        chain.with_name.return_value.with_ttl.return_value.with_grants.return_value.to_jwt.return_value = "t"
        nameless = _user("secret.person@example.com", "  ")
        TeamMember.objects.create(team=self.team, user=nameless, role="intern")
        self.assertEqual(self.request_token(nameless).status_code, 200)
        chain.with_name.assert_called_once_with(FALLBACK_NAME)


class PublicNameTests(TestCase):
    def test_public_name(self):
        self.assertEqual(public_name(_user("a@example.com", " Ada Lovelace ")), "Ada Lovelace")
        self.assertEqual(public_name(_user("b@example.com", None)), FALLBACK_NAME)
        self.assertEqual(public_name(None), FALLBACK_NAME)

    def test_meeting_detail_and_waiting_room_hide_emails(self):
        host = _user("hidden.host@example.com")
        guest = _user("hidden.guest@example.com")
        event = CalendarEvent.objects.create(
            title="Sync",
            event_type=CalendarEvent.TYPE_MEETING,
            date=date.today(),
            start_time=time(10, 0),
            end_time=time(11, 0),
            owner=host,
        )
        MeetingAttendee.objects.create(event=event, user=guest)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(guest.id))}")
        body = client.get(f"/api/meetings/{event.id}/").content.decode()
        self.assertNotIn("hidden.host@example.com", body)
        self.assertNotIn("hidden.guest@example.com", body)
        self.assertIn(FALLBACK_NAME, body)

        cache.clear()
        start = datetime.combine(date.today(), time(10, 0), tzinfo=dt_timezone.utc)
        state = waiting.mark_waiting(event.id, start, guest)
        entry = state[str(guest.id)]
        self.assertEqual(entry["name"], FALLBACK_NAME)
        self.assertNotIn("@", str(state))
