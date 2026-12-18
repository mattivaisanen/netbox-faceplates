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

from .models import FaceplateLayout, PortPlacement

# Everything a copy takes over, besides placements and the picture.
COPIED_FIELDS = (
    'mode', 'rows', 'flow', 'group_size', 'adapter_ports', 'expected_ports', 'numbering_start', 'editor_blocks',
    'mirror_rows', 'label_side', 'label_per', 'label_size', 'port_kinds', 'description',
)


def copy_layout(source, **target):
    """
    A saved copy of `source` with `target` fields set (device_type=, device=,
    or name= and reference_type= for a template). The picture is copied as a
    file of its own, so deleting one layout never removes the other's picture.
    """
    with transaction.atomic():
        layout = FaceplateLayout(face=source.face, **target)
        for name in COPIED_FIELDS:
            setattr(layout, name, getattr(source, name))
        if source.image:
            source.image.open('rb')
            try:
                layout.image.save(source.image.name.rsplit('/', 1)[-1], ContentFile(source.image.read()), save=False)
            finally:
                source.image.close()
        layout.full_clean()
        layout.save()
        PortPlacement.objects.bulk_create(
            PortPlacement(layout=layout, kind=p.kind, name=p.name, x=p.x, y=p.y, width=p.width, height=p.height,
                          label_side=p.label_side)
            for p in source.placements.all()
        )
    return layout


def apply_template(template, device_type):
    """Copy a template into the device type's layout for its face, replacing the one there."""
    with transaction.atomic():
        FaceplateLayout.objects.filter(device_type=device_type, face=template.face).delete()
        return copy_layout(template, device_type=device_type)
