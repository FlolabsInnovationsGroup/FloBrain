
from datetime import date, time

from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from users.models import User
from users.jwt_utils import make_access_token
from .models import CalendarEvent, Todo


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