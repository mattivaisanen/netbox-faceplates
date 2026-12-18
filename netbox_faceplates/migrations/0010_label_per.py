from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("netbox_faceplates", "0009_layout_templates"),
    ]

    operations = [
        migrations.AddField(
            model_name="faceplatelayout",
            name="label_per",
            field=models.CharField(default="adapter", max_length=10),
        ),
    ]
