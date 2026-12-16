from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("webchat", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="webchatchannel",
            name="allowed_origins",
            field=models.JSONField(
                default=list,
                help_text='JSON array of allowed origins, e.g. ["https://spacebuddy.example.com"]',
            ),
        ),
        migrations.AlterField(
            model_name="webchatchannel",
            name="system_prompt",
            field=models.TextField(
                blank=True,
                help_text="Custom system prompt sent to the AI for this channel. Leave blank to use the default.",
            ),
        ),
    ]
