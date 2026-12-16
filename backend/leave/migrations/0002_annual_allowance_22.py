from django.db import migrations, models


def raise_to_22(apps, schema_editor):
    """Existing people on the old standard move to the new one. Individual amounts stay."""
    apps.get_model("leave", "User").objects.filter(annual_allowance=20).update(annual_allowance=22)


class Migration(migrations.Migration):
    dependencies = [("leave", "0001_initial")]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="annual_allowance",
            field=models.PositiveSmallIntegerField(default=22),
        ),
        # Undoing this keeps 22, because it cannot know who had 20 before.
        migrations.RunPython(raise_to_22, migrations.RunPython.noop),
    ]
