import calendar

from django.db import transaction
from django.utils import timezone

from .models import TokenUsageRecord, UserPlanQuota, UserUsageSummary


class UsageLimitExceeded(Exception):
    """Raised when a user has reached a configured usage limit."""

    def __init__(self, limit_type):
        self.limit_type = limit_type
        super().__init__(f"Monthly {limit_type} limit reached.")


def _advance_reset_date(reset_at, now):
    """Advance a quota reset date by whole calendar months."""
    while reset_at <= now:
        month = reset_at.month
        year = reset_at.year

        if month == 12:
            month = 1
            year += 1
        else:
            month += 1

        day = min(reset_at.day, calendar.monthrange(year, month)[1])
        reset_at = reset_at.replace(year=year, month=month, day=day)

    return reset_at


def _refresh_quota_period(quota, now):
    """Reset counters when the configured quota period has expired."""
    if quota.period_reset_at <= now:
        quota.tokens_used_this_period = 0
        quota.requests_used_this_period = 0
        quota.period_reset_at = _advance_reset_date(
            quota.period_reset_at,
            now,
        )
        quota.save(
            update_fields=[
                "tokens_used_this_period",
                "requests_used_this_period",
                "period_reset_at",
                "updated_at",
            ]
        )


def check_user_quota(user):
    """Check configured limits before sending a company-key AI request."""
    with transaction.atomic():
        quota = (
            UserPlanQuota.objects
            .select_for_update()
            .filter(user=user)
            .first()
        )

        # Quota creation and backfill are handled separately.
        # Do not silently grant unlimited access when a record is missing.
        if quota is None:
            raise RuntimeError(
                f"UserPlanQuota is missing for user {user.pk}."
            )

        _refresh_quota_period(quota, timezone.now())

        if quota.admin_override:
            return

        if (
            quota.monthly_token_limit is not None
            and quota.tokens_used_this_period >= quota.monthly_token_limit
        ):
            raise UsageLimitExceeded("token")

        if (
            quota.monthly_request_limit is not None
            and quota.requests_used_this_period >= quota.monthly_request_limit
        ):
            raise UsageLimitExceeded("request")


def _update_usage_summaries(
    user,
    total_tokens,
    prompt_tokens,
    completion_tokens,
    now,
):
    """Update daily and monthly usage summaries."""
    today = timezone.localdate(now)

    periods = [
        ("daily", today, today),
        (
            "monthly",
            today.replace(day=1),
            today.replace(
                day=calendar.monthrange(today.year, today.month)[1]
            ),
        ),
    ]

    for period_type, period_start, period_end in periods:
        summary = (
            UserUsageSummary.objects
            .select_for_update()
            .filter(
                user=user,
                period_start=period_start,
                period_type=period_type,
            )
            .first()
        )

        if summary is None:
            UserUsageSummary.objects.create(
                user=user,
                period_start=period_start,
                period_end=period_end,
                period_type=period_type,
                total_tokens=total_tokens,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                request_count=1,
            )
        else:
            summary.total_tokens += total_tokens
            summary.prompt_tokens += prompt_tokens
            summary.completion_tokens += completion_tokens
            summary.request_count += 1
            summary.period_end = period_end
            summary.save(
                update_fields=[
                    "total_tokens",
                    "prompt_tokens",
                    "completion_tokens",
                    "request_count",
                    "period_end",
                    "updated_at",
                ]
            )


def record_chat_usage(
    user,
    chat,
    message,
    model,
    total_tokens,
    prompt_tokens=0,
    completion_tokens=0,
    credential_source="platform",
):
    """
    Record successful chat usage.

    Customer-key requests are recorded for usage reporting but do not
    consume the user's monthly platform quota.
    """
    total_tokens = max(0, int(total_tokens or 0))
    prompt_tokens = max(0, int(prompt_tokens or 0))
    completion_tokens = max(0, int(completion_tokens or 0))
    now = timezone.now()

    with transaction.atomic():
        quota = None

        if credential_source != "customer":
            quota = (
                UserPlanQuota.objects
                .select_for_update()
                .filter(user=user)
                .first()
            )

            if quota:
                _refresh_quota_period(quota, now)

        record = TokenUsageRecord.objects.create(
            user=user,
            chat=chat,
            message=message,
            provider="openai",
            model=model or "unknown",
            request_type="chat_completion",
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            metadata={
                "token_count_source": "multimodal_service",
                "credential_source": credential_source,
            },
        )

        if quota:
            quota.tokens_used_this_period += total_tokens
            quota.requests_used_this_period += 1
            quota.save(
                update_fields=[
                    "tokens_used_this_period",
                    "requests_used_this_period",
                    "updated_at",
                ]
            )

        _update_usage_summaries(
            user=user,
            total_tokens=total_tokens,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            now=now,
        )

    return record