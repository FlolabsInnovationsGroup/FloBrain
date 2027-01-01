from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from usage.models import UserPlanQuota
from users.models import User


@receiver(post_save, sender=User)
def create_user_plan_quota(sender, instance, created, **kwargs):
    """Create a default quota record whenever a new user is registered."""
    if created:
        UserPlanQuota.objects.get_or_create(
            user=instance,
            defaults={
                "plan_id": "personal",
                "period_reset_at": timezone.now(),
            },
        )