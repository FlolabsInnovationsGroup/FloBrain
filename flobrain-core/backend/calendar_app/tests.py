
from datetime import date, time, timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status

from users.models import User
from users.jwt_utils import make_access_token
from .models import (
    CalendarEvent,
    Todo,
    CalendarReminderLog,
    MeetingAttendee,
)
from .tasks import send_calendar_reminders


class CalendarAPITestCase(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.user = User.objects.create(
            email="calendar_test@example.com",
            password_hash="test_password_hash",
        )

        self.other_user = User.objects.create(
            email="other_calendar_test@example.com",
            password_hash="test_password_hash",
        )

        token = make_access_token(str(self.user.id))
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token}"
        )

        self.events_url = "/api/calendar/events/"
        self.todos_url = "/api/calendar/todos/"

    def create_event(self, **overrides):
        data = {
            "title": "Test Calendar Event",
            "event_type": "work",
            "date": "2026-12-10",
            "start_time": "10:00:00",
            "end_time": "11:00:00",
        }
        data.update(overrides)

        return CalendarEvent.objects.create(
            owner=self.user,
            **data,
        )

    # -------------------------
    # Calendar Event Tests
    # -------------------------

    def test_create_life_event(self):
        response = self.client.post(
            self.events_url,
            {
                "title": "Personal Appointment",
                "event_type": "life",
                "date": "2026-12-10",
                "start_time": "10:00:00",
                "end_time": "11:00:00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["event_type"], "life")

    def test_create_event_defaults_to_work(self):
        response = self.client.post(
            self.events_url,
            {
                "title": "Work Meeting",
                "date": "2026-12-10",
                "start_time": "10:00:00",
                "end_time": "11:00:00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["event_type"], "work")

    def test_filter_events_by_type(self):
        self.create_event(
            title="Work Meeting",
            event_type="work",
        )
        self.create_event(
            title="Personal Appointment",
            event_type="life",
        )

        response = self.client.get(
            self.events_url,
            {"event_type": "life"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["event_type"], "life")

    def test_filter_events_by_month(self):
        self.create_event(date=date(2026, 12, 10))
        self.create_event(date=date(2027, 1, 10))

        response = self.client.get(
            self.events_url,
            {"month": "2026-12"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_reject_invalid_event_type(self):
        response = self.client.get(
            self.events_url,
            {"event_type": "personal"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_update_event(self):
        event = self.create_event()

        response = self.client.patch(
            f"{self.events_url}{event.id}/",
            {"event_type": "life", "title": "Updated Event"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["event_type"], "life")
        self.assertEqual(response.data["title"], "Updated Event")

    def test_delete_event(self):
        event = self.create_event()

        response = self.client.delete(
            f"{self.events_url}{event.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertFalse(
            CalendarEvent.objects.filter(id=event.id).exists()
        )

    def test_user_cannot_access_another_users_event(self):
        event = CalendarEvent.objects.create(
            owner=self.other_user,
            title="Private Event",
            event_type="work",
            date=date(2026, 12, 10),
            start_time=time(10, 0),
            end_time=time(11, 0),
        )

        response = self.client.patch(
            f"{self.events_url}{event.id}/",
            {"title": "Unauthorized Update"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # -------------------------
    # Todo Tests
    # -------------------------

    def test_create_todo(self):
        response = self.client.post(
            self.todos_url,
            {"title": "Complete Calendar API"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["title"], "Complete Calendar API")
        self.assertFalse(response.data["completed"])

    def test_update_todo(self):
        todo = Todo.objects.create(
            owner=self.user,
            title="Original Todo",
        )

        response = self.client.patch(
            f"{self.todos_url}{todo.id}/",
            {"completed": True},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["completed"])

    def test_delete_todo(self):
        todo = Todo.objects.create(
            owner=self.user,
            title="Todo to Delete",
        )

        response = self.client.delete(
            f"{self.todos_url}{todo.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertFalse(
            Todo.objects.filter(id=todo.id).exists()
        )

    def test_user_cannot_access_another_users_todo(self):
        todo = Todo.objects.create(
            owner=self.other_user,
            title="Private Todo",
        )

        response = self.client.patch(
            f"{self.todos_url}{todo.id}/",
            {"title": "Unauthorized Update"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_calendar_requires_authentication(self):
        self.client.credentials()

        response = self.client.get(self.events_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


class CalendarEventTeamTests(TestCase):
    """team_id follows the GET /api/teams/ rule: members and the team's creator."""

    def setUp(self):
        from teams.models import Team

        self.client = APIClient()
        self.user = User.objects.create(
            email="cal_team_owner@example.com",
            password_hash="x",
        )
        self.stranger = User.objects.create(
            email="cal_team_stranger@example.com",
            password_hash="x",
        )
        self.team = Team.objects.create(
            name="Creators only",
            created_by=self.user,
        )
        self.payload = {
            "title": "Team sync",
            "event_type": "work",
            "date": "2026-12-10",
            "start_time": "10:00:00",
            "end_time": "11:00:00",
            "team_id": self.team.id,
        }

    def _as(self, user):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}"
        )

    def test_team_creator_who_is_not_a_member_can_attach_team(self):
        self._as(self.user)

        response = self.client.post(
            "/api/calendar/events/",
            self.payload,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.content,
        )
        self.assertEqual(response.json()["team_id"], self.team.id)

    def test_outsider_cannot_attach_team(self):
        self._as(self.stranger)

        response = self.client.post(
            "/api/calendar/events/",
            self.payload,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("team_id", response.json())


class CalendarReminderTaskTests(TestCase):
    """Tests for calendar reminder email delivery."""

    def setUp(self):
        self.user = User.objects.create(
            email="reminder_owner@example.com",
            password_hash="test_password_hash",
        )

        self.event = CalendarEvent.objects.create(
            owner=self.user,
            title="Reminder Test Event",
            event_type="work",
            date=timezone.now().date(),
            start_time=time(10, 0),
            end_time=time(11, 0),
            timezone="UTC",
            reminders=[0],
        )

    def make_due_event(self):
        """Set the event start time two minutes in the past."""
        now = timezone.now()

        self.event.date = now.date()
        self.event.start_time = (
            now - timedelta(minutes=2)
        ).time().replace(tzinfo=None)
        self.event.end_time = (
            now + timedelta(minutes=30)
        ).time().replace(tzinfo=None)
        self.event.timezone = "UTC"
        self.event.reminders = [0]
        self.event.save()

    @patch("calendar_app.tasks.send_mail")
    def test_due_reminder_sends_to_event_owner(self, mock_send_mail):
        self.make_due_event()

        send_calendar_reminders()

        mock_send_mail.assert_called_once()

        self.assertEqual(
            mock_send_mail.call_args.kwargs["recipient_list"],
            [self.user.email],
        )

        self.assertEqual(
            CalendarReminderLog.objects.filter(
                event=self.event,
                recipient_email=self.user.email,
            ).count(),
            1,
        )

    @patch("calendar_app.tasks.send_mail")
    def test_accepted_attendee_receives_reminder(self, mock_send_mail):
        self.make_due_event()

        attendee_user = User.objects.create(
            email="accepted_attendee@example.com",
            password_hash="test_password_hash",
        )

        MeetingAttendee.objects.create(
            event=self.event,
            user=attendee_user,
            response_status=MeetingAttendee.ACCEPTED,
        )

        send_calendar_reminders()

        recipients = [
            call.kwargs["recipient_list"][0]
            for call in mock_send_mail.call_args_list
        ]

        self.assertIn(attendee_user.email, recipients)

    @patch("calendar_app.tasks.send_mail")
    def test_declined_attendee_does_not_receive_reminder(
        self,
        mock_send_mail,
    ):
        self.make_due_event()

        attendee_user = User.objects.create(
            email="declined_attendee@example.com",
            password_hash="test_password_hash",
        )

        MeetingAttendee.objects.create(
            event=self.event,
            user=attendee_user,
            response_status=MeetingAttendee.DECLINED,
        )

        send_calendar_reminders()

        recipients = [
            call.kwargs["recipient_list"][0]
            for call in mock_send_mail.call_args_list
        ]

        self.assertNotIn(attendee_user.email, recipients)

    @patch("calendar_app.tasks.send_mail")
    def test_successful_reminder_is_not_sent_twice(
        self,
        mock_send_mail,
    ):
        self.make_due_event()

        send_calendar_reminders()
        send_calendar_reminders()

        self.assertEqual(mock_send_mail.call_count, 1)

        self.assertEqual(
            CalendarReminderLog.objects.filter(
                event=self.event,
                recipient_email=self.user.email,
            ).count(),
            1,
        )

    @patch(
        "calendar_app.tasks.send_mail",
        side_effect=Exception("SMTP failure"),
    )
    def test_failed_email_does_not_create_reminder_log(
        self,
        mock_send_mail,
    ):
        self.make_due_event()

        send_calendar_reminders()

        self.assertTrue(mock_send_mail.called)

        self.assertFalse(
            CalendarReminderLog.objects.filter(
                event=self.event,
                recipient_email=self.user.email,
            ).exists()
        )
