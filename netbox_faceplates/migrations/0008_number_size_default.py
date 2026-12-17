
import django.core.validators
from django.db import migrations, models


def smaller_default(apps, schema_editor):
    """Layouts still on the old default size (11) move to the new one (9)."""
    apps.get_model('netbox_faceplates', 'FaceplateLayout').objects.filter(label_size=11).update(label_size=9)


class Migration(migrations.Migration):

    dependencies = [
        ("netbox_faceplates", "0007_port_number_size"),
    ]

    operations = [
        migrations.AlterField(
            model_name="faceplatelayout",
            name="label_size",
            field=models.PositiveSmallIntegerField(
                default=9,
                validators=[
                    django.core.validators.MinValueValidator(6),
                    django.core.validators.MaxValueValidator(40),
                ],
            ),
        ),
        migrations.RunPython(smaller_default, migrations.RunPython.noop),
    ]
