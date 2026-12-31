"""Direct-message rooms were titled "<name> & <name>", where a missing name
fell back to the email address. Rebuild those titles without emails."""
from django.db import migrations

FALLBACK_NAME = "FloBrain user"  # users.display.FALLBACK_NAME


def _name(user):
    name = (user.username or "").strip() if user else ""
    return name or FALLBACK_NAME


def rename_direct_rooms(apps, schema_editor):
    ChatRoom = apps.get_model("chat", "ChatRoom")
    User = apps.get_model("users", "User")
    rooms = ChatRoom.objects.filter(kind="direct", title__contains="@").exclude(direct_key=None)
    for room in rooms.iterator():
        ids = [part for part in room.direct_key.split(":") if part]
        users = {str(u.id): u for u in User.objects.filter(id__in=ids)}
        # Creator first, as when the room was made.
        first = str(room.created_by_id)
        order = [first] + [i for i in ids if i != first]
        room.title = " & ".join(_name(users.get(i)) for i in order)[:255]
        room.save(update_fields=["title"])


class Migration(migrations.Migration):
    dependencies = [
        ("chat", "0004_chatattachment"),
        ("users", "0006_email_codes"),
    ]

    operations = [migrations.RunPython(rename_direct_rooms, migrations.RunPython.noop)]
