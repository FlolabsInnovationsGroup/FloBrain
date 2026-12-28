"""Account security (security report 2026-12-16, findings 5, 6 and 13).

- Store every email lower-case and make addresses unique regardless of case.
  If two accounts differ only by case, the migration stops and names how many,
  because merging accounts needs a person to decide; nothing is changed then.
- Add email_verified_at. Accounts that exist before this migration are treated
  as verified, so their Notion data keeps working; new accounts confirm by email.
- Add token_version (password change revokes earlier tokens) and RevokedSession.
- Create the global "team_lead" role, which (with "admin") may create teams, and
  give it to everyone who leads a team today so nobody loses access. Admins can
  review the list in the Django admin (User roles).
"""
import django.db.models.functions.text
from django.db import migrations, models
from django.db.models import Count
from django.db.models.functions import Lower
import django.utils.timezone
from django.utils import timezone


def lowercase_emails(apps, schema_editor):
    User = apps.get_model("users", "User")
    clashes = (
        User.objects.annotate(e=Lower("email")).values("e").annotate(n=Count("id")).filter(n__gt=1)
    )
    count = clashes.count()
    if count:
        raise RuntimeError(
            f"{count} email address(es) belong to more than one account when case is ignored. "
            "Merge or rename those accounts in the Django admin, then run migrate again. "
            "To list them: User.objects.annotate(e=Lower('email')).values('e')"
            ".annotate(n=Count('id')).filter(n__gt=1)"
        )
    for user in User.objects.exclude(email=Lower("email")).only("id", "email"):
        User.objects.filter(id=user.id).update(email=user.email.strip().lower())


def mark_existing_verified(apps, schema_editor):
    User = apps.get_model("users", "User")
    now = timezone.now()
    User.objects.filter(email_verified_at__isnull=True).update(email_verified_at=now)


def grant_team_lead_role(apps, schema_editor):
    Role = apps.get_model("users", "Role")
    UserRole = apps.get_model("users", "UserRole")
    TeamMember = apps.get_model("teams", "TeamMember")
    role, _ = Role.objects.get_or_create(
        name="team_lead",
        defaults={"description": "May create teams and see the full people directory."},
    )
    lead_ids = set(TeamMember.objects.filter(role="lead").values_list("user_id", flat=True))
    have = set(UserRole.objects.filter(role=role).values_list("user_id", flat=True))
    UserRole.objects.bulk_create(
        [UserRole(user_id=uid, role=role) for uid in lead_ids - have]
    )


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0004_userprofile'),
        ('teams', '0003_team_department_team_notion_team_id'),
    ]

    operations = [
        migrations.RunPython(lowercase_emails, migrations.RunPython.noop),
        migrations.CreateModel(
            name='RevokedSession',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('sid', models.CharField(max_length=64, unique=True)),
                ('expires_at', models.DateTimeField(db_index=True)),
            ],
            options={
                'db_table': 'revoked_sessions',
            },
        ),
        migrations.AddField(
            model_name='user',
            name='email_verified_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='blacklistedrefreshtoken',
            name='created_at',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AddField(
            model_name='user',
            name='token_version',
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.RunPython(mark_existing_verified, migrations.RunPython.noop),
        migrations.RunPython(grant_team_lead_role, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='user',
            constraint=models.UniqueConstraint(django.db.models.functions.text.Lower('email'), name='users_email_lower_unique'),
        ),
    ]
