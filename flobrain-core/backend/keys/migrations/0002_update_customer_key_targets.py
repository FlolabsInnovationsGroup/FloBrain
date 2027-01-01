from django.db import migrations


def update_customer_key_targets(apps, schema_editor):
    CredentialVersion = apps.get_model("keys", "CredentialVersion")

    old_targets = [
        {"operation": "generate_text", "model": "gpt-4o-mini"},
        {"operation": "transcribe_audio", "model": "gpt-4o-mini-transcribe"},
    ]

    new_targets = [
        {"operation": "generate_text", "model": "gpt-6-luna"},
    ]

    versions = CredentialVersion.objects.filter(
        credential__source="customer",
        permitted_targets=old_targets,
    )

    versions.update(permitted_targets=new_targets)


def reverse_update_customer_key_targets(apps, schema_editor):
    CredentialVersion = apps.get_model("keys", "CredentialVersion")

    old_targets = [
        {"operation": "generate_text", "model": "gpt-4o-mini"},
        {"operation": "transcribe_audio", "model": "gpt-4o-mini-transcribe"},
    ]

    new_targets = [
        {"operation": "generate_text", "model": "gpt-6-luna"},
    ]

    CredentialVersion.objects.filter(
        credential__source="customer",
        permitted_targets=new_targets,
    ).update(permitted_targets=old_targets)


class Migration(migrations.Migration):

    dependencies = [
        ("keys", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            update_customer_key_targets,
            reverse_update_customer_key_targets,
        ),
    ]