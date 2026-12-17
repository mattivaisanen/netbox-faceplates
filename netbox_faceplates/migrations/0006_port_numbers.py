

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("netbox_faceplates", "0005_mirror_rows"),
    ]

    operations = [
        migrations.AddField(
            model_name="faceplatelayout",
            name="label_side",
            field=models.CharField(blank=True, max_length=10),
        ),
        migrations.AddField(
            model_name="portplacement",
            name="label_side",
            field=models.CharField(blank=True, max_length=10),
        ),
    ]
