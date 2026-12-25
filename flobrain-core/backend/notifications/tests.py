from django.test import TestCase
from rest_framework.test import APIClient

from users.models import User
from users.jwt_utils import make_access_token

from notifications.models import Notification
from notifications.services import notify


class NotificationAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.user = User.objects.create(
            username="notificationuser",
            email="notificationuser@example.com",
            password_hash="unused",
        )

        self.other_user = User.objects.create(
            username="othernotificationuser",
            email="othernotificationuser@example.com",
            password_hash="unused",
        )

        self.notification1 = Notification.objects.create(
            user=self.user,
            type="task_assigned",
            title="New task assigned",
            message="You have been assigned a task.",
            link="/tasks/12",
        )

        self.notification2 = Notification.objects.create(
            user=self.user,
            type="calendar_invite",
            title="Calendar invitation",
            message="You have a new meeting invitation.",
            link="/calendar",
        )

        self.other_notification = Notification.objects.create(
            user=self.other_user,
            type="task_assigned",
            title="Private notification",
            message="This belongs to another user.",
            link="/tasks/99",
        )

    def authenticate(self, user=None):
        user = user or self.user
        token = make_access_token(str(user.id))
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token}"
        )

    def test_notifications_require_authentication(self):
        response = self.client.get("/api/notifications/")

        self.assertEqual(response.status_code, 401)

    def test_user_only_sees_their_notifications(self):
        self.authenticate()

        response = self.client.get("/api/notifications/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total"], 2)

        returned_ids = {
            item["id"] for item in response.data["results"]
        }

        self.assertIn(str(self.notification1.id), returned_ids)
        self.assertIn(str(self.notification2.id), returned_ids)
        self.assertNotIn(str(self.other_notification.id), returned_ids)

    def test_unread_filter_and_count(self):
        self.notification1.mark_read()
        self.authenticate()

        response = self.client.get("/api/notifications/?unread=true")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["unread_count"], 1)
        self.assertEqual(response.data["total"], 1)
        self.assertEqual(
            response.data["results"][0]["id"],
            str(self.notification2.id),
        )

    def test_user_can_mark_own_notification_read(self):
        self.authenticate()

        response = self.client.post(
            f"/api/notifications/{self.notification1.id}/read/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["read"])

        self.notification1.refresh_from_db()
        self.assertIsNotNone(self.notification1.read_at)

    def test_user_cannot_mark_other_users_notification_read(self):
        self.authenticate()

        response = self.client.post(
            f"/api/notifications/{self.other_notification.id}/read/"
        )

        self.assertEqual(response.status_code, 404)

    def test_read_all_only_marks_current_users_notifications(self):
        self.authenticate()

        response = self.client.post("/api/notifications/read-all/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["marked_read"], 2)

        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                read_at__isnull=True,
            ).count(),
            0,
        )

        self.other_notification.refresh_from_db()
        self.assertIsNone(self.other_notification.read_at)

    def test_user_can_delete_own_notification(self):
        self.authenticate()

        response = self.client.delete(
            f"/api/notifications/{self.notification1.id}/"
        )

        self.assertEqual(response.status_code, 204)
        self.assertFalse(
            Notification.objects.filter(
                id=self.notification1.id
            ).exists()
        )

    def test_user_cannot_delete_other_users_notification(self):
        self.authenticate()

        response = self.client.delete(
            f"/api/notifications/{self.other_notification.id}/"
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            Notification.objects.filter(
                id=self.other_notification.id
            ).exists()
        )

    def test_notify_helper_creates_notification(self):
        notification = notify(
            user=self.user,
            type="recognition",
            title="Great work!",
            message="You received recognition.",
            link="/leadership",
        )

        self.assertIsNotNone(notification)
        self.assertTrue(
            Notification.objects.filter(
                user=self.user,
                type="recognition",
            ).exists()
        )

    def test_notify_helper_rejects_external_link_without_raising(self):
        notification = notify(
            user=self.user,
            type="test",
            title="External link test",
            message="This should fail safely.",
            link="https://example.com",
        )

        self.assertIsNone(notification)