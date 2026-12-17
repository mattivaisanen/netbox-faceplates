"""
Collects a device's ports (or a device type's port templates) with their
cable status, as plain PortInfo objects the renderer can draw without
further database queries.

A device's ports come with live status: connected, planned (planned or
decommissioning cable) or free, plus whether an interface is disabled.
Templates are always free. With details=True each port also carries what
the hover card shows (far end, cable, speed, LAG, ...); rack elevations
skip that, since nobody can hover over them.
"""
from dataclasses import dataclass, field

from django.urls import reverse
from django.utils.translation import gettext as _

from dcim.constants import NONCONNECTABLE_IFACE_TYPES
from dcim.models import (
    Cable,
    CablePath,
    ConsolePort,
    ConsolePortTemplate,
    ConsoleServerPort,
    ConsoleServerPortTemplate,
    FrontPort,
    FrontPortTemplate,
    Interface,
    InterfaceTemplate,
    ModuleBay,
    ModuleBayTemplate,
    PowerOutlet,
    PowerOutletTemplate,
    PowerPort,
    PowerPortTemplate,
    RearPort,
    RearPortTemplate,
)

from . import connectors
from .choices import PortKindChoices

# kind -> (device model, template model). Module bays are handled on their own.
PORT_MODELS = {
    PortKindChoices.INTERFACE: (Interface, InterfaceTemplate),
    PortKindChoices.FRONTPORT: (FrontPort, FrontPortTemplate),
    PortKindChoices.REARPORT: (RearPort, RearPortTemplate),
    PortKindChoices.CONSOLEPORT: (ConsolePort, ConsolePortTemplate),
    PortKindChoices.CONSOLESERVERPORT: (ConsoleServerPort, ConsoleServerPortTemplate),
    PortKindChoices.POWERPORT: (PowerPort, PowerPortTemplate),
    PortKindChoices.POWEROUTLET: (PowerOutlet, PowerOutletTemplate),
}

CONNECTED = 'connected'
PLANNED = 'planned'
FREE = 'free'


@dataclass
class PortInfo:
    kind: str
    name: str
    type: str = ''
    type_label: str = ''
    status: str = FREE
    disabled: bool = False
    # Name of the top-level module bay this port's module sits in, if any.
    bay: str = ''
    # Hover card content (details=True only).
    url: str = ''
    trace_url: str = ''
    rows: list = field(default_factory=list)
    # The cable in the port, for the card's type line ("via cable #9"): {'text', 'url'}, or None.
    cable: dict = None
    # Name used to match a device type's manual layout, when it differs from the
    # port's own name (a virtual chassis member's "Gi2/0/1" matches "Gi1/0/1").
    key: str = ''
    # The NetBox object, for "Connect cable" (details=True only): pk and "dcim.<model>".
    pk: int = None
    model: str = ''
    # Side its number is written on ('left', 'top', 'right', 'bottom'), or '' for none.
    label: str = ''
    label_size: float = 0  # its font size; 0: render.LABEL_SIZE

    @property
    def layout_name(self):
        return self.key or self.name

    @property
    def shape(self):
        return connectors.shape_for(self.kind, self.type)

    @property
    def body(self):
        return connectors.body_colour(self.type)

    def card(self):
        """What the hover card shows, as JSON-ready data."""
        return {
            'name': self.name,
            'kind_key': self.kind,
            'kind': str(dict(PortKindChoices.CHOICES).get(self.kind, self.kind)),
            'type': self.type_label,
            'status': self.status,
            'disabled': self.disabled,
            'url': self.url,
            'trace_url': self.trace_url,
            'rows': self.rows,
            'cable': self.cable,
            'pk': self.pk,
            'model': self.model,
        }


def _top_bay_name(module):
    """Name of the device-level bay a module (possibly nested) sits in."""
    bay = module.module_bay if module else None
    while bay is not None and bay.parent_id:
        bay = bay.parent
    return bay.name if bay else ''


def _cable_status(port):
    cable = port.cable
    if cable is not None:
        return CONNECTED if cable.status == 'connected' else PLANNED
    if getattr(port, 'mark_connected', False):
        return CONNECTED
    return FREE


def _speed(kbps):
    if not kbps:
        return ''
    for unit, size in (('Tbps', 1_000_000_000), ('Gbps', 1_000_000), ('Mbps', 1_000)):
        if kbps >= size:
            value = kbps / size
            return f'{value:g} {unit}'
    return f'{kbps} Kbps'


def _link(obj, user):
    """{'text', 'url'} for an object, or a 'restricted' text the user may not see."""
    if obj is None:
        return None
    perm = f'{obj._meta.app_label}.view_{obj._meta.model_name}'
    if user is not None and not user.has_perm(perm, obj):
        return {'text': _('Restricted'), 'url': ''}
    parent = getattr(obj, 'device', None) or getattr(obj, 'circuit', None) or getattr(obj, 'power_panel', None)
    text = f'{parent} › {obj}' if parent else str(obj)
    url = obj.get_absolute_url() if hasattr(obj, 'get_absolute_url') else ''
    return {'text': text, 'url': url}


def _this_port(obj, port):
    """A plain entry when a path end is the port itself: nothing is cabled beyond it."""
    if obj is port or (type(obj) is type(port) and obj.pk == port.pk):
        if isinstance(port, (FrontPort, RearPort)):
            return {'text': _('This port (nothing cabled beyond it)'), 'url': ''}
        return {'text': _('This port'), 'url': ''}
    return None


def _path_end(steps, last):
    """Terminations at the first or last step of a path, skipping cable steps."""
    ordered = reversed(steps) if last else steps
    for step in ordered:
        objects = [obj for obj in step if obj is not None and not isinstance(obj, Cable)]
        if objects:
            return objects
    return []


def _both_ends(kind, port):
    """
    [(label, objects)] for the two ends of the cable path through a port.
    Without a traced path (for example panel to panel with nothing beyond),
    the cables on both sides of a pass-through port.
    """
    path = CablePath.objects.filter(_nodes__contains=port).order_by('-is_complete').first()
    if path is not None:
        steps = path.path_objects
        return [(_('End A'), _path_end(steps, last=False)), (_('End B'), _path_end(steps, last=True))]
    if kind == PortKindChoices.FRONTPORT:
        other = [m.rear_port for m in port.mappings.select_related('rear_port')]
        return [(_('Front side'), port.link_peers), (_('Rear side'), [p for o in other for p in o.link_peers])]
    if kind == PortKindChoices.REARPORT:
        other = [m.front_port for m in port.mappings.select_related('front_port')]
        return [(_('Rear side'), port.link_peers), (_('Front side'), [p for o in other for p in o.link_peers])]
    return [(_('Far end'), port.link_peers)]


def _cable_of(port, user):
    """The card's cable mention: the cable (its label or number, linked), or "marked as connected"."""
    if port.cable is not None:
        return _link(port.cable, user)
    if getattr(port, 'mark_connected', False):
        return {'text': _('marked as connected'), 'url': ''}
    return None


def _card_rows(kind, port, user):
    """Label/value rows of a port's hover card. Empty values are left out."""
    rows = []

    def add(label, value=None, link=None):
        if value or link:
            link = link or {}
            rows.append({'label': label, 'text': value or link.get('text', ''), 'url': link.get('url', '')})

    def add_all(label, objects):
        for i, obj in enumerate(objects):
            add(label if i == 0 else '', link=_this_port(obj, port) or _link(obj, user))

    if kind == PortKindChoices.INTERFACE:
        # The far end: the end of the cable path where NetBox traces one, else the next hop.
        add_all(_('Far end'), port.connected_endpoints or port.link_peers or [])
    elif port.cable is not None or getattr(port, 'mark_connected', False):
        # Patch panel, console and power ports: both ends of what runs through the port.
        for label, objects in _both_ends(kind, port):
            add_all(label, objects)
    if kind == PortKindChoices.INTERFACE:
        add(_('Speed'), _speed(port.speed))
        if port.lag_id:
            add(_('LAG'), link=_link(port.lag, user))
        if not port.enabled:
            add(_('Enabled'), _('No'))
    if kind in (PortKindChoices.FRONTPORT, PortKindChoices.REARPORT):
        add(_('Positions'), str(port.positions) if port.positions and port.positions > 1 else '')
    if port.module_id:
        add(_('Module'), link=_link(port.module, user))
    add(_('Description'), port.description)
    return rows


def device_ports(device, kinds, user=None, details=True):
    """PortInfo for each port of these kinds on the device, natural name order."""
    result = []
    for kind in kinds:
        if kind == PortKindChoices.MODULEBAY:
            result.extend(_device_bays(device, user, details))
            continue
        model = PORT_MODELS[kind][0]
        queryset = model.objects.filter(device=device).select_related(
            'cable', 'module__module_bay__parent',
        )
        if kind == PortKindChoices.INTERFACE:
            queryset = queryset.exclude(type__in=NONCONNECTABLE_IFACE_TYPES).select_related('lag')
            if hasattr(model, 'channel'):
                queryset = queryset.filter(channel__isnull=True)
        if details:
            queryset = queryset.prefetch_related('cable__terminations__termination')
            if hasattr(model, '_path'):
                queryset = queryset.select_related('_path')
        layout_names = _layout_names(device, kind)
        for port in queryset:
            info = PortInfo(
                kind=kind, name=port.name, key=layout_names.get(port.name, ''), type=port.type or '',
                type_label=port.get_type_display() if port.type else '',
                status=_cable_status(port),
                disabled=kind == PortKindChoices.INTERFACE and not port.enabled,
                bay=_top_bay_name(port.module),
            )
            if details:
                info.pk, info.model = port.pk, f'dcim.{model._meta.model_name}'
                info.url = port.get_absolute_url()
                info.trace_url = reverse(f'dcim:{model._meta.model_name}_trace', args=[port.pk])
                info.rows = _card_rows(kind, port, user)
                info.cable = _cable_of(port, user)
            result.append(info)
    return result


def _device_bays(device, user, details):
    """Top-level module bays: 'connected' when a module is installed."""
    result = []
    bays = ModuleBay.objects.filter(device=device, parent__isnull=True).select_related('installed_module__module_type')
    for bay in bays:
        module = getattr(bay, 'installed_module', None)
        info = PortInfo(
            kind=PortKindChoices.MODULEBAY, name=bay.name,
            type_label=str(module.module_type) if module else _('Empty'),
            status=CONNECTED if module else FREE,
            disabled=not bay.enabled,
        )
        if details:
            info.url = bay.get_absolute_url()
            if module:
                info.rows = [{'label': _('Module'), 'text': str(module.module_type),
                              'url': module.get_absolute_url()}]
        result.append(info)
    return result


def _template_name(template, device=None):
    """A template's name with NetBox's placeholders filled in ({vc_position} gets its default)."""
    try:
        return template.resolve_name(device=device)
    except Exception:  # a placeholder that can't be filled without a module: show it as written
        return template.name


def _layout_names(device, kind):
    """
    {port name on this device: name in the device type's layouts} for templates
    whose names hold placeholders, so a virtual chassis member at position 2
    still matches a layout drawn with the default position.
    """
    names = {}
    templates = PORT_MODELS[kind][1].objects.filter(device_type=device.device_type, name__contains='{')
    for template in templates:
        own, default = _template_name(template, device), _template_name(template)
        if own != default:
            names[own] = default
    return names


def type_ports(device_type, kinds):
    """PortInfo for each port template of the device type, all free."""
    result = []
    for kind in kinds:
        if kind == PortKindChoices.MODULEBAY:
            for bay in ModuleBayTemplate.objects.filter(device_type=device_type):
                result.append(PortInfo(kind=kind, name=bay.name, type_label=_('Empty')))
            continue
        model = PORT_MODELS[kind][1]
        queryset = model.objects.filter(device_type=device_type)
        if kind == PortKindChoices.INTERFACE:
            queryset = queryset.exclude(type__in=NONCONNECTABLE_IFACE_TYPES)
        for template in queryset:
            result.append(PortInfo(
                kind=kind, name=_template_name(template), type=template.type or '',
                type_label=template.get_type_display() if template.type else '',
                disabled=kind == PortKindChoices.INTERFACE and not getattr(template, 'enabled', True),
            ))
    return result
