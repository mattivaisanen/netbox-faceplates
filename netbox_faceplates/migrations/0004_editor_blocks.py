

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("netbox_faceplates", "0003_expected_ports"),
    ]

    operations = [
        migrations.AddField(
            model_name="faceplatelayout",
            name="editor_blocks",
            field=models.JSONField(blank=True, default=list, editable=False),
        ),
    ]
