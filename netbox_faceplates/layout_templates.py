"""
Layout templates: a named layout that belongs to no device type, e.g.
"48 copper + 4 SFP", made once and copied into any number of device types.

Applying a template copies it (settings, placed ports, picture and editor
blocks) into the device type's own layout, which can then be changed for
that type alone. Nothing stays linked: editing the template later changes
only types it is applied to afterwards. Ports are matched by name, so ports
of the type that the template doesn't place show as "not placed".
"""
from django.core.files.base import ContentFile
from django.db import transaction

from utilities.exceptions import PermissionsViolation

from .models import PLACEMENT_FIELDS, FaceplateLayout, PortPlacement

# Everything a copy takes over, besides placements and the picture.
COPIED_FIELDS = (
    'mode', 'rows', 'flow', 'group_size', 'adapter_ports', 'expected_ports', 'numbering_start', 'editor_blocks',
    'mirror_rows', 'label_side', 'label_per', 'label_size', 'port_kinds', 'description',
)


def check_may_add(layout, user):
    """
    Raise PermissionsViolation unless the user's add permission covers this
    saved layout. Called inside the transaction, as NetBox's own forms do.
    """
    if not FaceplateLayout.objects.restrict(user, 'add').filter(pk=layout.pk).exists():
        raise PermissionsViolation()


def copy_layout(source, user, **target):
    """
    A saved copy of `source` with `target` fields set (device_type=, device=,
    or name= and reference_type= for a template). The picture is copied as a
    file of its own, so deleting one layout never removes the other's picture.
    """
    layout = FaceplateLayout(face=source.face, **target)
    for name in COPIED_FIELDS:
        setattr(layout, name, getattr(source, name))
    placements = [
        PortPlacement(**{name: getattr(p, name) for name in PLACEMENT_FIELDS}) for p in source.placements.all()
    ]
    layout.placements_to_log = placements
    try:
        with transaction.atomic():
            if source.image:
                with source.image.storage.open(source.image.name, 'rb') as file:
                    layout.image.save(source.image.name.rsplit('/', 1)[-1], ContentFile(file.read()), save=False)
            layout.full_clean()
            layout.save()
            check_may_add(layout, user)
            for placement in placements:
                placement.layout = layout
            PortPlacement.objects.bulk_create(placements)
    except Exception:
        # The database undoes the copy by itself; its picture file has to be removed here.
        if layout.image:
            layout.image.storage.delete(layout.image.name)
        raise
    layout.placements_to_log = None  # saved now: later log entries read them from the database
    return layout


def apply_template(template, device_type, user):
    """Copy a template into the device type's layout for its face, replacing the one there."""
    with transaction.atomic():
        FaceplateLayout.objects.filter(device_type=device_type, face=template.face).delete()
        return copy_layout(template, user, device_type=device_type)
