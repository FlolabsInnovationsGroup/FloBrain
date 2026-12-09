
from datetime import time, timedelta

from django.utils import timezone
from rest_framework import status

from calendar_app.models import CalendarEvent, Todo

from .models import TimeEntry
from .support import TimeTrackingTestCase


class TimeEntryAPITests(TimeTrackingTestCase):
    """
    Tests for the new /api/time-entries/ endpoints.

    Covers CRUD operations, timer operations, Calendar integration,
    independent entries, manual entries, authentication and permissions.
    """

    BASE_URL = "/api/time-entries/"

    def create_todo(self, owner=None):
        return Todo.objects.create(
            title="Prepare documentation",
            owner=owner or self.ana,
        )

    def create_calendar_event(self, owner=None):
        return CalendarEvent.objects.create(
            title="Team Meeting",
            date=timezone.localdate(),
            start_time=time(9, 0),
            end_time=time(10, 0),
            owner=owner or self.ana,
        )

    def create_running_entry(self, user=None, **extra):
        user = user or self.ana

        self.auth(user)

        payload = {
            "description": "Working on a task",
            **extra,
        }

        response = self.client.post(
            self.BASE_URL,
            payload,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        return response

    def create_completed_entry(self, user=None, **extra):
        user = user or self.ana

        self.auth(user)

        end_time = timezone.now()
        start_time = end_time - timedelta(minutes=30)

        payload = {
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "status": TimeEntry.Status.COMPLETED,
            "description": "Manual work session",
            **extra,
        }

        response = self.client.post(
            self.BASE_URL,
            payload,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        return response

    # ---------------------------------------------------------
    # Authentication
    # ---------------------------------------------------------

    def test_list_requires_authentication(self):
        response = self.client.get(self.BASE_URL)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_create_requires_authentication(self):
        response = self.client.post(
            self.BASE_URL,
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    # ---------------------------------------------------------
    # Creating time entries
    # ---------------------------------------------------------

    def test_create_independent_running_entry(self):
        response = self.create_running_entry(
            description="Independent work session",
        )

        entry = TimeEntry.objects.get(id=response.data["id"])

        self.assertEqual(entry.user, self.ana)
        self.assertIsNone(entry.task)
        self.assertIsNone(entry.todo)
        self.assertIsNone(entry.calendar_event)
        self.assertEqual(entry.status, TimeEntry.Status.RUNNING)
        self.assertIsNone(entry.end_time)
        self.assertIsNone(entry.duration)
        self.assertTrue(entry.is_running)

    def test_create_task_linked_running_entry(self):
        response = self.create_running_entry(
            task_id=self.t1.id,
            description="Working on API development",
        )

        entry = TimeEntry.objects.get(id=response.data["id"])

        self.assertEqual(entry.task, self.t1)
        self.assertEqual(entry.user, self.ana)
        self.assertEqual(entry.status, TimeEntry.Status.RUNNING)

    def test_create_todo_linked_running_entry(self):
        todo = self.create_todo()

        response = self.create_running_entry(
            todo_id=todo.id,
            description="Working on To-Do",
        )

        entry = TimeEntry.objects.get(id=response.data["id"])

        self.assertEqual(entry.todo, todo)
        self.assertEqual(entry.status, TimeEntry.Status.RUNNING)

    def test_create_calendar_event_linked_running_entry(self):
        event = self.create_calendar_event()

        response = self.create_running_entry(
            calendar_event_id=event.id,
            description="Working on Calendar Event",
        )

        entry = TimeEntry.objects.get(id=response.data["id"])

        self.assertEqual(entry.calendar_event, event)
        self.assertEqual(entry.status, TimeEntry.Status.RUNNING)

    def test_create_completed_manual_entry(self):
        response = self.create_completed_entry()

        entry = TimeEntry.objects.get(id=response.data["id"])

        self.assertEqual(entry.status, TimeEntry.Status.COMPLETED)
        self.assertIsNotNone(entry.start_time)
        self.assertIsNotNone(entry.end_time)
        self.assertEqual(entry.duration, 1800)
        self.assertFalse(entry.is_running)

    def test_duration_is_calculated_by_server(self):
        end_time = timezone.now()
        start_time = end_time - timedelta(minutes=15)

        self.auth(self.ana)

        response = self.client.post(
            self.BASE_URL,
            {
                "start_time": start_time.isoformat(),
                "end_time": end_time.isoformat(),
                "status": TimeEntry.Status.COMPLETED,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        entry = TimeEntry.objects.get(id=response.data["id"])

        self.assertEqual(entry.duration, 900)

    # ---------------------------------------------------------
    # Relationship validation and permissions
    # ---------------------------------------------------------

    def test_cannot_link_multiple_work_items(self):
        todo = self.create_todo()

        self.auth(self.ana)

        response = self.client.post(
            self.BASE_URL,
            {
                "task_id": self.t1.id,
                "todo_id": todo.id,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_cannot_create_entry_for_inaccessible_task(self):
        self.auth(self.ana)

        response = self.client.post(
            self.BASE_URL,
            {
                "task_id": self.beta_task.id,
                "description": "Unauthorized task",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_cannot_link_another_users_todo(self):
        todo = self.create_todo(owner=self.ben)

        self.auth(self.ana)

        response = self.client.post(
            self.BASE_URL,
            {
                "todo_id": todo.id,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_cannot_link_another_users_calendar_event(self):
        event = self.create_calendar_event(owner=self.ben)

        self.auth(self.ana)

        response = self.client.post(
            self.BASE_URL,
            {
                "calendar_event_id": event.id,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # ---------------------------------------------------------
    # Timer operations
    # ---------------------------------------------------------

    def test_get_active_timer(self):
        created = self.create_running_entry()

        self.auth(self.ana)

        response = self.client.get(
            f"{self.BASE_URL}active/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["active_entry"]["id"],
            created.data["id"],
        )

    def test_active_timer_returns_null_when_none_exists(self):
        self.auth(self.ana)

        response = self.client.get(
            f"{self.BASE_URL}active/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertIsNone(response.data["active_entry"])

    def test_cannot_start_duplicate_running_timer(self):
        self.create_running_entry()

        self.auth(self.ana)

        response = self.client.post(
            self.BASE_URL,
            {
                "description": "Another timer",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT,
        )

    def test_stop_running_timer(self):
        created = self.create_running_entry()

        self.auth(self.ana)

        response = self.client.post(
            f"{self.BASE_URL}stop/",
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        entry = TimeEntry.objects.get(id=created.data["id"])

        self.assertEqual(entry.status, TimeEntry.Status.COMPLETED)
        self.assertIsNotNone(entry.end_time)
        self.assertIsNotNone(entry.duration)
        self.assertFalse(entry.is_running)

    def test_stop_returns_404_when_no_timer_is_running(self):
        self.auth(self.ana)

        response = self.client.post(
            f"{self.BASE_URL}stop/",
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    # ---------------------------------------------------------
    # Listing and retrieving entries
    # ---------------------------------------------------------

    def test_list_returns_only_authenticated_users_entries(self):
        self.create_running_entry(user=self.ana)

        self.auth(self.ben)

        response = self.client.get(self.BASE_URL)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 0)

    def test_list_returns_own_entries(self):
        self.create_running_entry(user=self.ana)

        self.auth(self.ana)

        response = self.client.get(self.BASE_URL)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)

    def test_retrieve_own_entry(self):
        created = self.create_running_entry()

        self.auth(self.ana)

        response = self.client.get(
            f"{self.BASE_URL}{created.data['id']}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["id"],
            created.data["id"],
        )

    def test_cannot_retrieve_another_users_entry(self):
        created = self.create_running_entry(user=self.ana)

        self.auth(self.ben)

        response = self.client.get(
            f"{self.BASE_URL}{created.data['id']}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    # ---------------------------------------------------------
    # Updating entries
    # ---------------------------------------------------------

    def test_patch_running_entry_description(self):
        created = self.create_running_entry()

        self.auth(self.ana)

        response = self.client.patch(
            f"{self.BASE_URL}{created.data['id']}/",
            {
                "description": "Updated work description",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        entry = TimeEntry.objects.get(id=created.data["id"])

        self.assertEqual(
            entry.description,
            "Updated work description",
        )

    def test_patch_completed_entry_recalculates_duration(self):
        created = self.create_completed_entry()

        entry_id = created.data["id"]

        new_end_time = timezone.now()
        new_start_time = new_end_time - timedelta(minutes=45)

        self.auth(self.ana)

        response = self.client.patch(
            f"{self.BASE_URL}{entry_id}/",
            {
                "start_time": new_start_time.isoformat(),
                "end_time": new_end_time.isoformat(),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

        entry = TimeEntry.objects.get(id=entry_id)

        self.assertEqual(entry.duration, 2700)
        self.assertEqual(entry.status, TimeEntry.Status.COMPLETED)

    def test_cannot_manually_change_timer_status(self):
        created = self.create_running_entry()

        self.auth(self.ana)

        response = self.client.patch(
            f"{self.BASE_URL}{created.data['id']}/",
            {
                "status": TimeEntry.Status.COMPLETED,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_cannot_set_end_time_on_running_entry(self):
        created = self.create_running_entry()

        self.auth(self.ana)

        response = self.client.patch(
            f"{self.BASE_URL}{created.data['id']}/",
            {
                "end_time": timezone.now().isoformat(),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_cannot_patch_another_users_entry(self):
        created = self.create_running_entry(user=self.ana)

        self.auth(self.ben)

        response = self.client.patch(
            f"{self.BASE_URL}{created.data['id']}/",
            {
                "description": "Unauthorized update",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    # ---------------------------------------------------------
    # Deleting entries
    # ---------------------------------------------------------

    def test_delete_own_entry(self):
        created = self.create_running_entry()

        entry_id = created.data["id"]

        self.auth(self.ana)

        response = self.client.delete(
            f"{self.BASE_URL}{entry_id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            TimeEntry.objects.filter(id=entry_id).exists()
        )

    def test_cannot_delete_another_users_entry(self):
        created = self.create_running_entry(user=self.ana)

        self.auth(self.ben)

        response = self.client.delete(
            f"{self.BASE_URL}{created.data['id']}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    # ---------------------------------------------------------
    # Invalid time values
    # ---------------------------------------------------------

    def test_reject_end_time_before_start_time(self):
        end_time = timezone.now()
        start_time = end_time + timedelta(minutes=10)

        self.auth(self.ana)

        response = self.client.post(
            self.BASE_URL,
            {
                "start_time": start_time.isoformat(),
                "end_time": end_time.isoformat(),
                "status": TimeEntry.Status.COMPLETED,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_reject_incorrect_manual_duration(self):
        end_time = timezone.now()
        start_time = end_time - timedelta(minutes=30)

        self.auth(self.ana)

        response = self.client.post(
            self.BASE_URL,
            {
                "start_time": start_time.isoformat(),
                "end_time": end_time.isoformat(),
                "duration": 100,
                "status": TimeEntry.Status.COMPLETED,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
