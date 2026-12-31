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
        self.user = User.objects.create(
            email="usage@example.com",
            username="Usage",
            password_hash="x",
        )
        self.other = User.objects.create(
            email="other@example.com",
            username="Other",
            password_hash="x",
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
                model="gpt-6-luna",
                request_type="chat_completion",
                prompt_tokens=i,
                completion_tokens=1,
                total_tokens=i + 1,
                created_at=now - timedelta(minutes=i),
            )
            for i in range(25)
        ]

        TokenUsageRecord.objects.create(
            user=self.other,
            provider="openai",
            model="m",
            request_type="embedding",
            created_at=now,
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

        self.chat = Chat.objects.create(
            user=self.user,
            title="Usage test",
        )

        self.message = Message.objects.create(
            chat=self.chat,
            role=Message.ROLE_ASSISTANT,
            text="Test response",
        )

        # The user creation signal should create this automatically.
        self.quota = UserPlanQuota.objects.get(user=self.user)

    def test_records_successful_chat_usage(self):
        record = record_chat_usage(
            self.user,
            self.chat,
            self.message,
            "gpt-6-luna",
            120,
            prompt_tokens=70,
            completion_tokens=50,
        )

        self.assertEqual(TokenUsageRecord.objects.count(), 1)
        self.assertEqual(record.user, self.user)
        self.assertEqual(record.chat, self.chat)
        self.assertEqual(record.message, self.message)
        self.assertEqual(record.total_tokens, 120)
        self.assertEqual(record.prompt_tokens, 70)
        self.assertEqual(record.completion_tokens, 50)
        self.assertEqual(record.model, "gpt-6-luna")

    def test_updates_configured_quota_counters(self):
        self.quota.monthly_token_limit = 1000
        self.quota.monthly_request_limit = 10
        self.quota.tokens_used_this_period = 50
        self.quota.requests_used_this_period = 2
        self.quota.period_reset_at = timezone.now() + timedelta(days=30)
        self.quota.save()

        record_chat_usage(
            self.user,
            self.chat,
            self.message,
            "gpt-6-luna",
            120,
            prompt_tokens=70,
            completion_tokens=50,
        )

        self.quota.refresh_from_db()

        self.assertEqual(self.quota.tokens_used_this_period, 170)
        self.assertEqual(self.quota.requests_used_this_period, 3)

    def test_updates_daily_and_monthly_token_breakdown(self):
        record_chat_usage(
            self.user,
            self.chat,
            self.message,
            "gpt-6-luna",
            120,
            prompt_tokens=70,
            completion_tokens=50,
        )

        daily = UserUsageSummary.objects.get(
            user=self.user,
            period_type="daily",
        )
        monthly = UserUsageSummary.objects.get(
            user=self.user,
            period_type="monthly",
        )

        for summary in (daily, monthly):
            self.assertEqual(summary.total_tokens, 120)
            self.assertEqual(summary.prompt_tokens, 70)
            self.assertEqual(summary.completion_tokens, 50)
            self.assertEqual(summary.request_count, 1)

    def test_multiple_requests_accumulate_summaries(self):
        record_chat_usage(
            self.user,
            self.chat,
            self.message,
            "gpt-6-luna",
            100,
            prompt_tokens=60,
            completion_tokens=40,
        )

        record_chat_usage(
            self.user,
            self.chat,
            self.message,
            "gpt-6-luna",
            200,
            prompt_tokens=120,
            completion_tokens=80,
        )

        daily = UserUsageSummary.objects.get(
            user=self.user,
            period_type="daily",
        )
        monthly = UserUsageSummary.objects.get(
            user=self.user,
            period_type="monthly",
        )

        for summary in (daily, monthly):
            self.assertEqual(summary.total_tokens, 300)
            self.assertEqual(summary.prompt_tokens, 180)
            self.assertEqual(summary.completion_tokens, 120)
            self.assertEqual(summary.request_count, 2)

    def test_zero_token_response_still_counts_as_request(self):
        record_chat_usage(
            self.user,
            self.chat,
            self.message,
            "gpt-6-luna",
            0,
            prompt_tokens=0,
            completion_tokens=0,
        )

        daily = UserUsageSummary.objects.get(
            user=self.user,
            period_type="daily",
        )

        self.assertEqual(daily.total_tokens, 0)
        self.assertEqual(daily.prompt_tokens, 0)
        self.assertEqual(daily.completion_tokens, 0)
        self.assertEqual(daily.request_count, 1)

    def test_customer_key_usage_does_not_increment_quota(self):
        self.quota.monthly_token_limit = 1000
        self.quota.monthly_request_limit = 10
        self.quota.tokens_used_this_period = 50
        self.quota.requests_used_this_period = 2
        self.quota.period_reset_at = timezone.now() + timedelta(days=30)
        self.quota.save()

        record = record_chat_usage(
            self.user,
            self.chat,
            self.message,
            "gpt-6-luna",
            120,
            prompt_tokens=70,
            completion_tokens=50,
            credential_source="customer",
        )

        self.quota.refresh_from_db()

        self.assertEqual(self.quota.tokens_used_this_period, 50)
        self.assertEqual(self.quota.requests_used_this_period, 2)

        self.assertEqual(record.total_tokens, 120)
        self.assertEqual(record.prompt_tokens, 70)
        self.assertEqual(record.completion_tokens, 50)
        self.assertEqual(record.metadata["credential_source"], "customer")

        # Customer-key usage must still appear in usage summaries.
        daily = UserUsageSummary.objects.get(
            user=self.user,
            period_type="daily",
        )

        self.assertEqual(daily.total_tokens, 120)
        self.assertEqual(daily.prompt_tokens, 70)
        self.assertEqual(daily.completion_tokens, 50)
        self.assertEqual(daily.request_count, 1)


class UserQuotaTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(
            email="quota@example.com",
            username="Quota",
            password_hash="x",
        )

        self.quota = UserPlanQuota.objects.get(user=self.user)

    def test_new_user_automatically_gets_quota(self):
        self.assertEqual(self.quota.user, self.user)
        self.assertEqual(self.quota.plan_id, "personal")

    def test_user_without_configured_limits_is_allowed(self):
        check_user_quota(self.user)

    def test_token_limit_is_enforced(self):
        self.quota.monthly_token_limit = 1000
        self.quota.tokens_used_this_period = 1000
        self.quota.period_reset_at = timezone.now() + timedelta(days=30)
        self.quota.save()

        with self.assertRaises(UsageLimitExceeded) as context:
            check_user_quota(self.user)

        self.assertEqual(context.exception.limit_type, "token")

    def test_request_limit_is_enforced(self):
        self.quota.monthly_request_limit = 5
        self.quota.requests_used_this_period = 5
        self.quota.period_reset_at = timezone.now() + timedelta(days=30)
        self.quota.save()

        with self.assertRaises(UsageLimitExceeded) as context:
            check_user_quota(self.user)

        self.assertEqual(context.exception.limit_type, "request")

    def test_admin_override_bypasses_limits(self):
        self.quota.monthly_token_limit = 100
        self.quota.monthly_request_limit = 1
        self.quota.tokens_used_this_period = 100
        self.quota.requests_used_this_period = 1
        self.quota.period_reset_at = timezone.now() + timedelta(days=30)
        self.quota.admin_override = True
        self.quota.save()

        check_user_quota(self.user)

    def test_expired_period_resets_counters(self):
        self.quota.monthly_token_limit = 1000
        self.quota.monthly_request_limit = 10
        self.quota.tokens_used_this_period = 900
        self.quota.requests_used_this_period = 9
        self.quota.period_reset_at = timezone.now() - timedelta(days=2)
        self.quota.save()

        check_user_quota(self.user)

        self.quota.refresh_from_db()

        self.assertEqual(self.quota.tokens_used_this_period, 0)
        self.assertEqual(self.quota.requests_used_this_period, 0)
        self.assertGreater(self.quota.period_reset_at, timezone.now())