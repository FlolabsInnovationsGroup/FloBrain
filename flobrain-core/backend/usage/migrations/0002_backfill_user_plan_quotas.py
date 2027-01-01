from django.db import migrations
from django.utils import timezone


def create_missing_quotas(apps, schema_editor):
    User = apps.get_model("users", "User")
    UserPlanQuota = apps.get_model("usage", "UserPlanQuota")

    now = timezone.now()

    existing_user_ids = UserPlanQuota.objects.values_list(
        "user_id",
        flat=True,
    )

    UserPlanQuota.objects.bulk_create(
        [
            UserPlanQuota(
                user_id=user_id,
                plan_id="personal",
                period_reset_at=now,
            )
            for user_id in User.objects.exclude(
                id__in=existing_user_ids
            ).values_list("id", flat=True).iterator()
        ],
        batch_size=500,
        ignore_conflicts=True,
    )


class Migration(migrations.Migration):

    dependencies = [
        ("usage", "0001_initial"),
        ("users", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            create_missing_quotas,
            migrations.RunPython.noop,
        ),
    ]