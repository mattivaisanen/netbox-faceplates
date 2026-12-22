"""
The plugin's two tables.

FaceplateLayout says how one face (front or rear) of a device type, or of a
single device, is drawn: either automatically from a few settings, or
manually from port areas placed over a picture. PortPlacement holds those
areas.

Ports are matched by kind and name, never by foreign key: a device type's
templates and every device's real ports share names, so one layout fits
all devices of the type, and no NetBox row is referenced.
"""
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from netbox.models import NetBoxModel

from .choices import (
    FaceChoices,
    FlowChoices,
    LabelPerChoices,
    LabelSideChoices,
    ModeChoices,
    NumberingChoices,
    PortKindChoices,
)

# A placement's own values, for the change log and for copies.
PLACEMENT_FIELDS = ('kind', 'name', 'x', 'y', 'width', 'height', 'label_side')


def layout_image_path(instance, filename):
    return f'faceplates/{filename}'


class FaceplateLayout(NetBoxModel):
    # A layout belongs to a device type or to one device. A template belongs to
    # neither: it has a name instead, and is copied into a device type's own
    # layout when applied (see layout_templates.py). Exactly one of the three is set.
    name = models.CharField(
        verbose_name=_('template name'), max_length=100, blank=True,
        help_text=_('For templates only, for example "48 copper + 4 SFP". To use a template, apply it to a '
                    'device type.'),
    )
    reference_type = models.ForeignKey(
        to='dcim.DeviceType', on_delete=models.SET_NULL, related_name='+', blank=True, null=True,
        verbose_name=_('reference device type'),
        help_text=_('For templates only. The editor shows the ports and the picture of this device type.'),
    )
    device_type = models.ForeignKey(
        to='dcim.DeviceType', on_delete=models.CASCADE, related_name='+', blank=True, null=True,
        verbose_name=_('device type'), help_text=_('This layout is used for all devices of this type'),
    )
    device = models.ForeignKey(
        to='dcim.Device', on_delete=models.CASCADE, related_name='+', blank=True, null=True,
        verbose_name=_('device'), help_text=_('This layout is used only for this device, instead of the '
                                              'layout of its device type'),
    )
    face = models.CharField(verbose_name=_('face'), max_length=10, choices=FaceChoices, default=FaceChoices.FRONT)
    mode = models.CharField(verbose_name=_('mode'), max_length=10, choices=ModeChoices, default=ModeChoices.AUTO)
    image = models.ImageField(
        verbose_name=_('picture'), upload_to=layout_image_path, blank=True,
        help_text=_('For manual layouts only. The ports are placed on this picture. Leave blank to use the '
                    'picture of the device type.'),
    )

    # Auto layout settings. Empty means "work it out".
    rows = models.PositiveSmallIntegerField(
        verbose_name=_('rows'), blank=True, null=True, validators=[MinValueValidator(1), MaxValueValidator(12)],
        help_text=_('The number of port rows in each block. Leave blank to use as few rows as possible.'),
    )
    flow = models.CharField(
        verbose_name=_('port order'), max_length=12, choices=FlowChoices, default=FlowChoices.VERTICAL,
    )
    group_size = models.PositiveSmallIntegerField(
        verbose_name=_('group size'), blank=True, null=True, validators=[MinValueValidator(1), MaxValueValidator(96)],
        help_text=_('The number of ports between gaps, for example 8 on a 48-port switch. Leave blank for no '
                    'gaps.'),
    )
    adapter_ports = models.PositiveSmallIntegerField(
        verbose_name=_('ports per adapter'), blank=True, null=True,
        validators=[MinValueValidator(1), MaxValueValidator(12)],
        help_text=_('The number of consecutive ports that are shown as one adapter, for example 2 for duplex '
                    'LC (port 1 above port 2). Leave blank to show single ports.'),
    )
    expected_ports = models.PositiveSmallIntegerField(
        verbose_name=_('expected ports'), blank=True, null=True,
        validators=[MinValueValidator(1), MaxValueValidator(1000)],
        help_text=_('The number of port positions on the hardware. Positions without a port in NetBox are '
                    'shown as empty. Leave blank to show only the ports in NetBox.'),
    )
    numbering_start = models.CharField(
        verbose_name=_('numbering starts'), max_length=10, choices=NumberingChoices, default=NumberingChoices.TOP,
        help_text=_('The position of port 1 in each column.'),
    )
    port_kinds = ArrayField(
        base_field=models.CharField(max_length=20, choices=PortKindChoices), blank=True, default=list,
        verbose_name=_('port types'),
        help_text=_('The types of ports on this face. Leave blank to use the default setting of the plugin.'),
    )
    label_side = models.CharField(
        verbose_name=_('side'), max_length=10, choices=LabelSideChoices, blank=True,
        help_text=_('For automatic layouts only. The port numbers are shown on this side. For manual '
                    'layouts, set the side of each port in the editor.'),
    )
    label_per = models.CharField(
        verbose_name=_('number'), max_length=10, choices=LabelPerChoices, default=LabelPerChoices.ADAPTER,
        help_text=_('Used only when "ports per adapter" is set. Show one number for each adapter (for '
                    'example, 1-48 on 48 duplex adapters), or one number for each port (for example, 1-96), '
                    'above and below each adapter.'),
    )
    label_size = models.PositiveSmallIntegerField(
        verbose_name=_('size'), default=9, validators=[MinValueValidator(6), MaxValueValidator(40)],
        help_text=_('The font size of the port numbers. The unit is relative to the faceplate: a 1U '
                    'faceplate is 92 units high.'),
    )
    mirror_rows = models.BooleanField(
        verbose_name=_('turn lower ports upside down'), default=True,
        help_text=_('Show the lower RJ45 port of each pair upside down, with the latch at the bottom, as on '
                    'most switches.'),
    )
    description = models.CharField(verbose_name=_('description'), max_length=200, blank=True)
    # The layout editor's blocks (ports, rows, order, groups, gaps), so re-editing
    # shows the same settings. Only the editor reads it; drawing uses placements.
    editor_blocks = models.JSONField(verbose_name=_('editor blocks'), default=list, blank=True, editable=False)

    # Placements about to be saved with a new layout, whose log entry is written before they are.
    placements_to_log = None

    class Meta:
        ordering = ('device_type', 'device', 'face')
        verbose_name = _('faceplate layout')
        verbose_name_plural = _('faceplate layouts')
        constraints = (
            models.CheckConstraint(
                condition=Q(device_type__isnull=False, device__isnull=True)
                | Q(device_type__isnull=True, device__isnull=False)
                | (Q(device_type__isnull=True, device__isnull=True) & ~Q(name='')),
                name='netbox_faceplates_layout_one_owner',
                violation_error_message=_('Choose a device type or a device, or give a template name.'),
            ),
            models.UniqueConstraint(
                fields=('device_type', 'face'), condition=Q(device_type__isnull=False),
                name='netbox_faceplates_layout_unique_type_face',
                violation_error_message=_('This device type already has a layout for this face.'),
            ),
            models.UniqueConstraint(
                fields=('device', 'face'), condition=Q(device__isnull=False),
                name='netbox_faceplates_layout_unique_device_face',
                violation_error_message=_('This device already has a layout for this face.'),
            ),
        )

    def __str__(self):
        return f'{self.owner or self.name} ({self.get_face_display().lower()})'

    def get_absolute_url(self):
        return reverse('plugins:netbox_faceplates:faceplatelayout', args=[self.pk])

    @property
    def owner(self):
        return self.device or self.device_type

    @property
    def is_template(self):
        return not self.device_type_id and not self.device_id

    @property
    def device_type_for_images(self):
        """The device type whose ports, picture and size this layout uses (a template's reference type)."""
        if self.device_id:
            return self.device.device_type
        return self.device_type or self.reference_type

    def serialize_object(self, exclude=None):
        """
        Adds the port positions to the change log, so a bad save can be read
        back. They are rows of their own and have no log entries themselves.
        """
        data = super().serialize_object(exclude=exclude)
        if 'port_placements' not in (exclude or ()):
            placements = self.placements_to_log
            if placements is None:
                placements = self.placements.all() if self.pk else ()
            data['port_placements'] = [
                {name: getattr(p, name) for name in PLACEMENT_FIELDS}
                for p in sorted(placements, key=lambda p: (p.kind, p.name))
            ]
        return data

    def clean(self):
        super().clean()
        owners = bool(self.device_type_id) + bool(self.device_id)
        if owners > 1 or (owners == 0 and not self.name):
            raise ValidationError(_('Choose a device type or a device, or give a template name.'))
        if owners and self.name:
            raise ValidationError({'name': _('Only templates have a name. Clear the device type and the device.')})
        if self.is_template and self.mode == ModeChoices.MANUAL and not self.reference_type_id:
            raise ValidationError({'reference_type': _('A manual template must have a reference device type.')})


class PortPlacement(models.Model):
    """Where one port sits in a manual layout, as fractions (0-1) of the face."""
    layout = models.ForeignKey(to=FaceplateLayout, on_delete=models.CASCADE, related_name='placements')
    kind = models.CharField(verbose_name=_('type'), max_length=20, choices=PortKindChoices)
    name = models.CharField(verbose_name=_('port name'), max_length=64)
    x = models.FloatField(validators=[MinValueValidator(0), MaxValueValidator(1)])
    y = models.FloatField(validators=[MinValueValidator(0), MaxValueValidator(1)])
    width = models.FloatField(validators=[MinValueValidator(0), MaxValueValidator(1)])
    height = models.FloatField(validators=[MinValueValidator(0), MaxValueValidator(1)])
    # The port's number written next to it, on this side; empty for none.
    label_side = models.CharField(max_length=10, choices=LabelSideChoices, blank=True)

    class Meta:
        ordering = ('layout', 'kind', 'name')
        verbose_name = _('port placement')
        verbose_name_plural = _('port placements')
        constraints = (
            models.UniqueConstraint(fields=('layout', 'kind', 'name'), name='netbox_faceplates_placement_unique'),
        )

    def __str__(self):
        return f'{self.kind} {self.name}'
