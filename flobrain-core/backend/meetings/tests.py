from datetime import date, time, timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from calendar_app.models import CalendarEvent, MeetingAttendee
from chat.models import ChatRoom
from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import User


MEETINGS = "/api/meetings/"


def make_user(name):
    return User.objects.create(
        email=f"{name}@example.com",
        username=name,
        password_hash="x",
    )


class MeetingsApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.host = make_user("host")
        self.invitee = make_user("invitee")
        self.team_user = make_user("teamuser")
        self.outsider = make_user("outsider")

        self.team = Team.objects.create(
            name="Engineering",
            color="#336699",
            created_by=self.host,
        )
        TeamMember.objects.create(
            team=self.team,
            user=self.host,
            role="lead",
        )
        TeamMember.objects.create(
            team=self.team,
            user=self.team_user,
            role="member",
        )

        self.event = CalendarEvent.objects.create(
            title="Sprint planning",
            event_type="meeting",
            date=date(2026, 12, 30),
            start_time=time(10, 0),
            end_time=time(11, 0),
            timezone="UTC",
            owner=self.host,
            team=self.team,
            join_url="https://meet.google.com/test-link",
            conference_provider="google_meet",
        )

        MeetingAttendee.objects.create(
            event=self.event,
            user=self.invitee,
        )

    def auth(self, user):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}"
        )

    def test_list_requires_authentication(self):
        response = self.client.get(
            MEETINGS,
            {"from": "2026-12-01", "to": "2026-12-31"},
        )
        self.assertEqual(response.status_code, 401)

    def test_host_can_list_meeting(self):
        self.auth(self.host)
        response = self.client.get(
            MEETINGS,
            {"from": "2026-12-01", "to": "2026-12-31"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(
            response.json()["results"][0]["title"],
            "Sprint planning",
        )

    def test_invitee_can_view_detail(self):
        self.auth(self.invitee)
        response = self.client.get(f"{MEETINGS}{self.event.id}/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["my_role"], "attendee")

    def test_team_member_can_view_detail(self):
        self.auth(self.team_user)
        response = self.client.get(f"{MEETINGS}{self.event.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["my_role"], "team_member")

    def test_outsider_gets_404(self):
        self.auth(self.outsider)
        response = self.client.get(f"{MEETINGS}{self.event.id}/")
        self.assertEqual(response.status_code, 404)

    def test_list_pagination(self):
        self.auth(self.host)
        response = self.client.get(
            MEETINGS,
            {
                "from": "2026-12-01",
                "to": "2026-12-31",
                "limit": "1",
                "offset": "0",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 1)

    def test_invalid_limit_rejected(self):
        self.auth(self.host)
        response = self.client.get(
            MEETINGS,
            {
                "from": "2026-12-01",
                "to": "2026-12-31",
                "limit": "101",
            },
        )
        self.assertEqual(response.status_code, 400)

    def test_invalid_date_range_rejected(self):
        self.auth(self.host)
        response = self.client.get(
            MEETINGS,
            {"from": "2026-12-31", "to": "2026-12-01"},
        )
        self.assertEqual(response.status_code, 400)

    def test_team_filter(self):
        self.auth(self.host)
        response = self.client.get(
            MEETINGS,
            {
                "from": "2026-12-01",
                "to": "2026-12-31",
                "team": str(self.team.id),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)

    def test_preferences_get_and_put(self):
        self.auth(self.invitee)

        payload = {
            "microphone_id": "mic-1",
            "speaker_id": "speaker-1",
            "camera_id": "camera-1",
            "mute_microphone_on_join": True,
            "turn_off_video_on_join": False,
        }

        response = self.client.put(
            f"{MEETINGS}preferences/",
            payload,
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), payload)

        response = self.client.get(f"{MEETINGS}preferences/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), payload)

    def test_preferences_reject_unknown_fields(self):
        self.auth(self.invitee)
        response = self.client.put(
            f"{MEETINGS}preferences/",
            {"unexpected": True},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_preferences_reject_invalid_boolean(self):
        self.auth(self.invitee)
        response = self.client.put(
            f"{MEETINGS}preferences/",
            {"mute_microphone_on_join": "yes"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_calendar_endpoint(self):
        self.auth(self.host)
        response = self.client.get(
            f"{MEETINGS}calendar/",
            {"month": "2026-12"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["month"], "2026-12")

    def test_teams_endpoint(self):
        self.auth(self.host)
        response = self.client.get(f"{MEETINGS}teams/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["name"], "Engineering")

    def test_upcoming_endpoint(self):
        self.auth(self.host)
        response = self.client.get(f"{MEETINGS}upcoming/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("total_count", response.json())


class MeetingChatApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.host = make_user("chat_host")
        self.invitee = make_user("chat_invitee")
        self.other_invitee = make_user("chat_other_invitee")
        self.outsider = make_user("chat_outsider")

        self.event = CalendarEvent.objects.create(
            title="Meeting Chat Test",
            event_type="meeting",
            date=date(2026, 12, 30),
            start_time=time(10, 0),
            end_time=time(11, 0),
            timezone="UTC",
            owner=self.host,
        )

        MeetingAttendee.objects.create(
            event=self.event,
            user=self.invitee,
        )
        MeetingAttendee.objects.create(
            event=self.event,
            user=self.other_invitee,
        )

        self.at = "2026-12-30T10:00:00Z"
        self.url = f"{MEETINGS}{self.event.id}/chat/"

    def auth(self, user):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}"
        )

    def send(self, payload):
        return self.client.post(
            self.url,
            payload,
            format="json",
        )

    def get_chat(self, channel="group", extra=None):
        params = {
            "at": self.at,
            "channel": channel,
        }

        if extra:
            params.update(extra)

        return self.client.get(self.url, params)

    def test_chat_requires_authentication(self):
        response = self.get_chat()
        self.assertEqual(response.status_code, 401)

    def test_host_can_send_and_invitee_can_read_group_messages(self):
        self.auth(self.host)

        response = self.send({
            "occurrence_start": self.at,
            "channel": "group",
            "text": "Hello everyone!",
        })

        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["text"], "Hello everyone!")

        self.auth(self.invitee)

        response = self.get_chat()

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(response.json()["results"]), 1)
        self.assertEqual(
            response.json()["results"][0]["text"],
            "Hello everyone!",
        )

    def test_personal_messages_are_private(self):
        self.auth(self.host)

        response = self.send({
            "occurrence_start": self.at,
            "channel": "personal",
            "text": "Private discussion",
            "to_user_id": str(self.invitee.id),
        })

        self.assertEqual(response.status_code, 201, response.content)

        # The intended recipient can read the conversation.
        self.auth(self.invitee)

        response = self.get_chat(
            channel="personal",
            extra={"with": str(self.host.id)},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 1)
        self.assertEqual(
            response.json()["results"][0]["text"],
            "Private discussion",
        )

        # Personal messages must not appear in group chat.
        response = self.get_chat(channel="group")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 0)

    def test_other_invitee_cannot_read_someone_elses_personal_messages(self):
        self.auth(self.host)

        self.send({
            "occurrence_start": self.at,
            "channel": "personal",
            "text": "Private discussion",
            "to_user_id": str(self.invitee.id),
        })

        self.auth(self.other_invitee)

        response = self.get_chat(
            channel="personal",
            extra={"with": str(self.host.id)},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 0)

    def test_outsider_gets_404(self):
        self.auth(self.outsider)

        response = self.get_chat()
        self.assertEqual(response.status_code, 404)

        response = self.send({
            "occurrence_start": self.at,
            "channel": "group",
            "text": "Unauthorized message",
        })

        self.assertEqual(response.status_code, 404)

    def test_declined_invitee_gets_404(self):
        declined = make_user("declined_invitee")

        MeetingAttendee.objects.create(
            event=self.event,
            user=declined,
            response_status=MeetingAttendee.DECLINED,
        )

        self.auth(declined)

        response = self.get_chat()
        self.assertEqual(response.status_code, 404)

    def test_unknown_fields_are_rejected(self):
        self.auth(self.host)

        response = self.send({
            "occurrence_start": self.at,
            "channel": "group",
            "text": "Hello",
            "unexpected": True,
        })

        self.assertEqual(response.status_code, 400)

    def test_personal_message_requires_recipient(self):
        self.auth(self.host)

        response = self.send({
            "occurrence_start": self.at,
            "channel": "personal",
            "text": "Private message",
        })

        self.assertEqual(response.status_code, 400)

    def test_personal_message_rejects_non_invited_recipient(self):
        self.auth(self.host)

        response = self.send({
            "occurrence_start": self.at,
            "channel": "personal",
            "text": "Private message",
            "to_user_id": str(self.outsider.id),
        })

        self.assertEqual(response.status_code, 404)

    def test_message_longer_than_2000_characters_is_rejected(self):
        self.auth(self.host)

        response = self.send({
            "occurrence_start": self.at,
            "channel": "group",
            "text": "x" * 2001,
        })

        self.assertEqual(response.status_code, 400)

    def test_message_html_is_removed(self):
        self.auth(self.host)

        response = self.send({
            "occurrence_start": self.at,
            "channel": "group",
            "text": "<b>Hello everyone</b>",
        })

        self.assertEqual(response.status_code, 201, response.content)
        self.assertNotIn("<b>", response.json()["text"])
        self.assertNotIn("</b>", response.json()["text"])

    def test_invalid_channel_is_rejected(self):
        self.auth(self.host)

        response = self.send({
            "occurrence_start": self.at,
            "channel": "unknown",
            "text": "Hello",
        })

        self.assertEqual(response.status_code, 400)

    def test_invalid_occurrence_is_rejected(self):
        self.auth(self.host)

        response = self.client.post(
            self.url,
            {
                "occurrence_start": "2026-12-30T12:00:00Z",
                "channel": "group",
                "text": "Hello",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 404)

    def test_messages_are_persisted(self):
        self.auth(self.host)

        response = self.send({
            "occurrence_start": self.at,
            "channel": "group",
            "text": "Saved message",
        })

        self.assertEqual(response.status_code, 201)

        room = ChatRoom.objects.get(
            meeting_event=self.event,
        )

        self.assertEqual(room.messages.count(), 1)
        self.assertEqual(room.messages.first().content, "Saved message")

    def test_recurring_meeting_chat_uses_occurrence_start(self):
        self.event.recurrence = "FREQ=DAILY;COUNT=3"
        self.event.save(update_fields=["recurrence"])

        second_occurrence = "2026-12-31T10:00:00Z"

        self.auth(self.host)

        response = self.client.post(
            self.url,
            {
                "occurrence_start": second_occurrence,
                "channel": "group",
                "text": "Second occurrence message",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.content)

        room = ChatRoom.objects.get(
            meeting_event=self.event,
            occurrence_start__date=date(2026, 12, 31),
        )

        self.assertEqual(
            room.messages.get().content,
            "Second occurrence message",
        )