"""GET /api/usage/records/ — paginated, newest first, own records only."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from users.jwt_utils import make_access_token
from users.models import User

from .models import TokenUsageRecord

URL = "/api/usage/records/"
ROW_FIELDS = {
    "id",
    "provider",
    "model",
    "request_type",
    "prompt_tokens",
    "completion_tokens",
    "total_tokens",
    "estimated_cost_usd",
    "created_at",
}


class UsageRecordsPaginationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="usage@example.com", username="Usage", password_hash="x")
        self.other = User.objects.create(email="other@example.com", username="Other", password_hash="x")
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(self.user.id))}")
        now = timezone.now()
        # record i is i minutes old, so index 0 is the newest.
        self.records = [
            TokenUsageRecord.objects.create(
                user=self.user,
                provider="openai",
                model="gpt-4o-mini",
                request_type="chat_completion",
                prompt_tokens=i,
                completion_tokens=1,
                total_tokens=i + 1,
                created_at=now - timedelta(minutes=i),
            )
            for i in range(25)
        ]
        TokenUsageRecord.objects.create(
            user=self.other, provider="openai", model="m", request_type="embedding", created_at=now
        )

    def test_default_page_is_20_newest_first(self):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(
            body["pagination"],
            {
                "count": 25,
                "page": 1,
                "page_size": 20,
                "total_pages": 2,
                "has_next": True,
                "has_previous": False,
            },
        )
        ids = [row["id"] for row in body["results"]]
        self.assertEqual(ids, [str(r.id) for r in self.records[:20]])
        self.assertEqual(set(body["results"][0]), ROW_FIELDS)

    def test_second_page(self):
        body = self.client.get(URL, {"page": 2}).json()
        self.assertEqual([row["id"] for row in body["results"]], [str(r.id) for r in self.records[20:]])
        self.assertFalse(body["pagination"]["has_next"])
        self.assertTrue(body["pagination"]["has_previous"])

    def test_page_size_is_capped_at_100(self):
        body = self.client.get(URL, {"page_size": 500}).json()
        self.assertEqual(body["pagination"]["page_size"], 100)
        self.assertEqual(len(body["results"]), 25)

    def test_custom_page_size(self):
        body = self.client.get(URL, {"page_size": 10, "page": 3}).json()
        self.assertEqual(len(body["results"]), 5)
        self.assertEqual(body["pagination"]["total_pages"], 3)

    def test_non_integer_page_is_400_detail(self):
        response = self.client.get(URL, {"page": "two"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.json())

    def test_empty(self):
        TokenUsageRecord.objects.filter(user=self.user).delete()
        body = self.client.get(URL).json()
        self.assertEqual(body["results"], [])
        self.assertEqual(body["pagination"]["count"], 0)
        self.assertEqual(body["pagination"]["total_pages"], 0)

    def test_requires_auth(self):
        response = APIClient().get(URL)
        self.assertEqual(response.status_code, 401)
        self.assertIn("detail", response.json())
