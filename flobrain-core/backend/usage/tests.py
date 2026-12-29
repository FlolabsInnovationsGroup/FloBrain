from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from users.jwt_utils import make_access_token
from users.models import User
from brain.models import Chat, Message

from .models import TokenUsageRecord, UserPlanQuota, UserUsageSummary
from .services import (
    UsageLimitExceeded,
    check_user_quota,
    record_chat_usage,
)

URL = "/api/usage/records/"

ROW_FIELDS = {
    "id", "provider", "model", "request_type",
    "prompt_tokens", "completion_tokens",
    "total_tokens", "estimated_cost_usd", "created_at",
}


class UsageRecordsPaginationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(
            email="usage@example.com", username="Usage", password_hash="x"
        )
        self.other = User.objects.create(
            email="other@example.com", username="Other", password_hash="x"
        )
        self.client = APIClient()
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(self.user.id))}"
        )
        now = timezone.now()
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
            user=self.other, provider="openai", model="m",
            request_type="embedding", created_at=now,
        )

    def test_default_page_is_20_newest_first(self):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["pagination"]["count"], 25)
        self.assertEqual(body["pagination"]["page_size"], 20)
        ids = [row["id"] for row in body["results"]]
        self.assertEqual(ids, [str(r.id) for r in self.records[:20]])
        self.assertEqual(set(body["results"][0]), ROW_FIELDS)

    def test_second_page(self):
        body = self.client.get(URL, {"page": 2}).json()
        self.assertEqual(
            [row["id"] for row in body["results"]],
            [str(r.id) for r in self.records[20:]],
        )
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


class ChatUsageRecordingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(
            email="chat-usage@example.com",
            username="ChatUsage",
            password_hash="x",
        )
        self.chat = Chat.objects.create(user=self.user, title="Usage test")
        self.message = Message.objects.create(
            chat=self.chat,
            role=Message.ROLE_ASSISTANT,
            text="Test response",
        )

    def test_records_successful_chat_usage(self):
        record = record_chat_usage(
            self.user, self.chat, self.message, "test-model", 120
        )
        self.assertEqual(TokenUsageRecord.objects.count(), 1)
        self.assertEqual(record.user, self.user)
        self.assertEqual(record.chat, self.chat)
        self.assertEqual(record.message, self.message)
        self.assertEqual(record.total_tokens, 120)
        self.assertEqual(record.model, "test-model")

    def test_updates_configured_quota_counters(self):
        quota = UserPlanQuota.objects.create(
            user=self.user,
            monthly_token_limit=1000,
            monthly_request_limit=10,
            tokens_used_this_period=50,
            requests_used_this_period=2,
            period_reset_at=timezone.now() + timedelta(days=30),
        )
        record_chat_usage(
            self.user, self.chat, self.message, "test-model", 120
        )
        quota.refresh_from_db()
        self.assertEqual(quota.tokens_used_this_period, 170)
        self.assertEqual(quota.requests_used_this_period, 3)

    def test_updates_daily_and_monthly_summaries(self):
        record_chat_usage(
            self.user, self.chat, self.message, "test-model", 120
        )
        daily = UserUsageSummary.objects.get(
            user=self.user, period_type="daily"
        )
        monthly = UserUsageSummary.objects.get(
            user=self.user, period_type="monthly"
        )
        self.assertEqual(daily.total_tokens, 120)
        self.assertEqual(daily.request_count, 1)
        self.assertEqual(monthly.total_tokens, 120)
        self.assertEqual(monthly.request_count, 1)

    def test_multiple_requests_accumulate_summaries(self):
        for tokens in (100, 200):
            record_chat_usage(
                self.user, self.chat, self.message, "test-model", tokens
            )
        daily = UserUsageSummary.objects.get(
            user=self.user, period_type="daily"
        )
        monthly = UserUsageSummary.objects.get(
            user=self.user, period_type="monthly"
        )
        self.assertEqual(daily.total_tokens, 300)
        self.assertEqual(daily.request_count, 2)
        self.assertEqual(monthly.total_tokens, 300)
        self.assertEqual(monthly.request_count, 2)

    def test_zero_token_response_still_counts_as_request(self):
        record_chat_usage(
            self.user, self.chat, self.message, "test-model", 0
        )
        daily = UserUsageSummary.objects.get(
            user=self.user, period_type="daily"
        )
        self.assertEqual(daily.total_tokens, 0)
        self.assertEqual(daily.request_count, 1)


class UserQuotaTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(
            email="quota@example.com", username="Quota", password_hash="x"
        )

    def test_user_without_quota_is_allowed(self):
        check_user_quota(self.user)

    def test_token_limit_is_enforced(self):
        UserPlanQuota.objects.create(
            user=self.user,
            monthly_token_limit=1000,
            tokens_used_this_period=1000,
            period_reset_at=timezone.now() + timedelta(days=30),
        )
        with self.assertRaises(UsageLimitExceeded) as context:
            check_user_quota(self.user)
        self.assertEqual(context.exception.limit_type, "token")

    def test_request_limit_is_enforced(self):
        UserPlanQuota.objects.create(
            user=self.user,
            monthly_request_limit=5,
            requests_used_this_period=5,
            period_reset_at=timezone.now() + timedelta(days=30),
        )
        with self.assertRaises(UsageLimitExceeded) as context:
            check_user_quota(self.user)
        self.assertEqual(context.exception.limit_type, "request")

    def test_admin_override_bypasses_limits(self):
        UserPlanQuota.objects.create(
            user=self.user,
            monthly_token_limit=100,
            monthly_request_limit=1,
            tokens_used_this_period=100,
            requests_used_this_period=1,
            period_reset_at=timezone.now() + timedelta(days=30),
            admin_override=True,
        )
        check_user_quota(self.user)

    def test_expired_period_resets_counters(self):
        quota = UserPlanQuota.objects.create(
            user=self.user,
            monthly_token_limit=1000,
            monthly_request_limit=10,
            tokens_used_this_period=900,
            requests_used_this_period=9,
            period_reset_at=timezone.now() - timedelta(days=2),
        )
        check_user_quota(self.user)
        quota.refresh_from_db()
        self.assertEqual(quota.tokens_used_this_period, 0)
        self.assertEqual(quota.requests_used_this_period, 0)
        self.assertGreater(quota.period_reset_at, timezone.now())