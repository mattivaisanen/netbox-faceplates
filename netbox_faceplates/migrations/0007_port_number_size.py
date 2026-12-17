
import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("netbox_faceplates", "0006_port_numbers"),
    ]

    operations = [
        migrations.AddField(
            model_name="faceplatelayout",
            name="label_size",
            field=models.PositiveSmallIntegerField(
                default=11,
                validators=[
                    django.core.validators.MinValueValidator(6),
                    django.core.validators.MaxValueValidator(40),
                ],
            ),
        ),
    ]
