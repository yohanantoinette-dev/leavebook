from django.db import migrations


class Migration(migrations.Migration):
    """Two changes were made side by side on different branches. This joins them again."""

    dependencies = [
        ("leave", "0002_annual_allowance_22"),
        ("leave", "0002_decision_unread"),
    ]

    operations = []
