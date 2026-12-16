import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("masterclasses", "0001_initial"),
        ("users", "0004_userprofile"),
    ]

    operations = [
        # Remove the unique constraint before removing its user field.
        migrations.RemoveConstraint(
            model_name="masterclassassignment",
            name="mclass_assign_user_masterclass_uniq",
        ),

        # Remove the old integer-based foreign keys.
        migrations.RemoveField(
            model_name="masterclassassignment",
            name="assigned_by",
        ),
        migrations.RemoveField(
            model_name="masterclassassignment",
            name="user",
        ),

        # Recreate both foreign keys using users.User (UUID).
        migrations.AddField(
            model_name="masterclassassignment",
            name="assigned_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="masterclasses_assigned_by",
                to="users.user",
            ),
        ),
        migrations.AddField(
            model_name="masterclassassignment",
            name="user",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="masterclass_assignments",
                to="users.user",
            ),
        ),

        # Restore the unique constraint.
        migrations.AddConstraint(
            model_name="masterclassassignment",
            constraint=models.UniqueConstraint(
                fields=("user", "masterclass"),
                name="mclass_assign_user_masterclass_uniq",
            ),
        ),
    ]