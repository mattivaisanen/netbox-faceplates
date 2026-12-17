

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("netbox_faceplates", "0004_editor_blocks"),
    ]

    operations = [
        migrations.AddField(
            model_name="faceplatelayout",
            name="mirror_rows",
            field=models.BooleanField(default=True),
        ),
    ]
