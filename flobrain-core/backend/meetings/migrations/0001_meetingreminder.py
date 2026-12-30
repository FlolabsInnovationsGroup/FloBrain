import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("calendar_app", "0004_calendarreminderlog"),
        ("users", "0005_account_security"),
    ]

    operations = [
        migrations.CreateModel(
            name="MeetingReminder",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("occurrence_start", models.DateTimeField()),
                ("minutes_before", models.PositiveSmallIntegerField(default=10)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "event",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="meeting_reminders",
                        to="calendar_app.calendarevent",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="meeting_reminders",
                        to="users.user",
                    ),
                ),
            ],
            options={
                "db_table": "meeting_reminders",
                "indexes": [
                    models.Index(fields=["occurrence_start"], name="meeting_reminder_occ_idx")
                ],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("event", "user", "occurrence_start"),
                        name="meeting_reminder_unique_occurrence",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("minutes_before__in", [5, 10, 15, 30])),
                        name="meeting_reminder_minutes_before_valid",
                    ),
                ],
            },
        ),
    ]
