
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("dcim", "0251_fix_ltree_cascade_triggers"),
        ("extras", "0145_taggeditem_object_id_bigint"),
        ("netbox_faceplates", "0008_number_size_default"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="faceplatelayout",
            name="netbox_faceplates_layout_one_owner",
        ),
        migrations.AddField(
            model_name="faceplatelayout",
            name="name",
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name="faceplatelayout",
            name="reference_type",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                to="dcim.devicetype",
            ),
        ),
        migrations.AddConstraint(
            model_name="faceplatelayout",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("device__isnull", True), ("device_type__isnull", False)),
                    models.Q(("device__isnull", False), ("device_type__isnull", True)),
                    models.Q(
                        ("device__isnull", True),
                        ("device_type__isnull", True),
                        models.Q(("name", ""), _negated=True),
                    ),
                    _connector="OR",
                ),
                name="netbox_faceplates_layout_one_owner",
                violation_error_message="Choose a device type or a device, or give a template name.",
            ),
        ),
    ]
