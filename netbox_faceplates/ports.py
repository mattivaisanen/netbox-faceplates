"""
Collects a device's ports (or a device type's port templates) with their
cable status, as plain PortInfo objects the renderer can draw without
further database queries.

A device's ports come with live status: connected, planned (planned or
decommissioning cable) or free, plus whether an interface is disabled.
Templates are always free. With details=True each port also carries what
the hover card shows (far end, cable, speed, LAG, ...); rack elevations
skip that, since nobody can hover over them.

Ports the user may not view are returned too, marked hidden: the layout
needs them to put every other port in its right place. layouts.build_face
takes them out once the places are known, so they are never named.
"""
from dataclasses import dataclass, field

from django.db.models import prefetch_related_objects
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
    Module,
    ModuleBay,
    ModuleBayTemplate,
    PowerOutlet,
    PowerOutletTemplate,
    PowerPort,
    PowerPortTemplate,
    RearPort,
    RearPortTemplate,
)
from dcim.utils import object_to_path_node

from . import connectors
from .choices import PortKindChoices
from .links import Links, ref_of, ref_of_node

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
    # The user may not view this port. Only its place on the face may be used.
    hidden: bool = False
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


def _hidden_test(queryset, user):
    """A function telling whether the user may not view an object of this queryset. At most one query."""
    allowed = queryset.restrict(user, 'view')
    if allowed is queryset:  # NetBox returns the queryset itself when nothing is restricted
        return lambda obj: False
    visible = set(allowed.order_by().values_list('pk', flat=True))
    return lambda obj: obj.pk not in visible


def _this_port(ref, port):
    """A plain entry when a path end is the port itself: nothing is cabled beyond it."""
    if ref == ref_of(port):
        if isinstance(port, (FrontPort, RearPort)):
            return {'text': _('This port (no cable is connected to it)'), 'url': ''}
        return {'text': _('This port'), 'url': ''}
    return None


def _path_end(steps, last):
    """Terminations at the first or last step of CablePath.path, skipping cable steps."""
    for step in reversed(steps) if last else steps:
        refs = [ref for ref in map(ref_of_node, step) if ref[0] is not Cable]
        if refs:
            return refs
    return []


def _paths_through(ports):
    """{port pk: CablePath.path} for the ports (of one model) on a cable path, complete paths first. One query."""
    nodes = {object_to_path_node(port): port.pk for port in ports}
    result = {}
    if nodes:
        paths = CablePath.objects.filter(_nodes__overlap=list(nodes)).order_by('-is_complete', 'pk')
        for path, path_nodes in paths.values_list('path', '_nodes'):
            for node in path_nodes:
                if node in nodes:
                    result.setdefault(nodes[node], path)
    return result


def _peers(port):
    return [ref_of(peer) for peer in port.link_peers or [] if peer is not None]


def _far_end(interface):
    """The far end of an interface: the end of its cable path where NetBox traces one, else the next hop."""
    path = interface.path
    if path is not None and path.is_complete:
        return [(_('Other end'), [ref_of_node(node) for node in path.path[-1]])]
    return [(_('Other end'), _peers(interface))]


def _both_ends(kind, port, path):
    """
    [(label, refs)] for the two ends of the cable path through a port.
    Without a traced path (for example panel to panel with nothing beyond),
    the cables on both sides of a pass-through port.
    """
    if path is not None:
        return [(_('End A'), _path_end(path, last=False)), (_('End B'), _path_end(path, last=True))]
    if kind == PortKindChoices.FRONTPORT:
        return [(_('Front side'), _peers(port)),
                (_('Rear side'), [ref for m in port.mappings.all() for ref in _peers(m.rear_port)])]
    if kind == PortKindChoices.REARPORT:
        return [(_('Rear side'), _peers(port)),
                (_('Front side'), [ref for m in port.mappings.all() for ref in _peers(m.front_port)])]
    return [(_('Other end'), _peers(port))]


def _ends_of(kind, ports):
    """{port pk: [(label, refs)]}: what each port's cable leads to. A few queries for any number of ports."""
    if kind == PortKindChoices.INTERFACE:
        return {port.pk: _far_end(port) for port in ports}
    cabled = [port for port in ports if port.cable_id or getattr(port, 'mark_connected', False)]
    paths = _paths_through(cabled)
    other_side = {PortKindChoices.FRONTPORT: 'rear_port', PortKindChoices.REARPORT: 'front_port'}.get(kind)
    if other_side:
        without_path = [port for port in cabled if port.pk not in paths]
        prefetch_related_objects(without_path, f'mappings__{other_side}__cable__terminations__termination')
    return {port.pk: _both_ends(kind, port, paths.get(port.pk)) for port in cabled}


def _cable_of(port, links):
    """The card's cable mention: the cable (its label or number, linked), or "marked as connected"."""
    if port.cable is not None:
        return links.get(ref_of(port.cable))
    if getattr(port, 'mark_connected', False):
        return {'text': _('marked as connected'), 'url': ''}
    return None


def _card_rows(kind, port, ends, links):
    """Label/value rows of a port's hover card. Empty values are left out."""
    rows = []

    def add(label, value=None, link=None):
        if value or link:
            link = link or {}
            rows.append({'label': label, 'text': value or link.get('text', ''), 'url': link.get('url', '')})

    for label, refs in ends:
        for i, ref in enumerate(refs):
            add(label if i == 0 else '', link=_this_port(ref, port) or links.get(ref))
    if kind == PortKindChoices.INTERFACE:
        add(_('Speed'), _speed(port.speed))
        if port.lag_id:
            add(_('LAG'), link=links.get((Interface, port.lag_id)))
        if not port.enabled:
            add(_('Enabled'), _('No'))
    if kind in (PortKindChoices.FRONTPORT, PortKindChoices.REARPORT):
        add(_('Positions'), str(port.positions) if port.positions and port.positions > 1 else '')
    if port.module_id:
        add(_('Module'), link=links.get((Module, port.module_id)))
    add(_('Description'), port.description)
    return rows


def _add_details(kind, pairs, user):
    """Fill in the hover card content of (port, PortInfo) pairs, all of one kind."""
    ends = _ends_of(kind, [port for port, _info in pairs])
    links = Links(user)
    for port, _info in pairs:
        links.want(ref for _label, refs in ends.get(port.pk, ()) for ref in refs)
        links.want([(Cable, port.cable_id)] if port.cable_id else [])
        links.want([(Module, port.module_id)] if port.module_id else [])
        links.want([(Interface, port.lag_id)] if getattr(port, 'lag_id', None) else [])
    links.load()
    for port, info in pairs:
        model_name = port._meta.model_name
        info.pk, info.model = port.pk, f'dcim.{model_name}'
        info.url = port.get_absolute_url()
        info.trace_url = reverse(f'dcim:{model_name}_trace', args=[port.pk])
        info.rows = _card_rows(kind, port, ends.get(port.pk, ()), links)
        info.cable = _cable_of(port, links)


def device_ports(device, kinds, user, details=True):
    """PortInfo for each port of these kinds on the device, natural name order."""
    result = []
    for kind in kinds:
        if kind == PortKindChoices.MODULEBAY:
            result.extend(_device_bays(device, user, details))
            continue
        model = PORT_MODELS[kind][0]
        queryset = model.objects.filter(device=device)
        is_hidden = _hidden_test(queryset, user)
        queryset = queryset.select_related('cable', 'module__module_bay__parent')
        if kind == PortKindChoices.INTERFACE:
            queryset = queryset.exclude(type__in=NONCONNECTABLE_IFACE_TYPES)
            if hasattr(model, 'channel'):
                queryset = queryset.filter(channel__isnull=True)
            if details:
                queryset = queryset.select_related('_path')
        if details:
            queryset = queryset.prefetch_related('cable__terminations__termination')
        layout_names = _layout_names(device, kind)
        pairs = []
        for port in queryset:
            info = PortInfo(
                kind=kind, name=port.name, key=layout_names.get(port.name, ''), type=port.type or '',
                type_label=port.get_type_display() if port.type else '',
                status=_cable_status(port),
                disabled=kind == PortKindChoices.INTERFACE and not port.enabled,
                hidden=is_hidden(port),
                bay=_top_bay_name(port.module),
            )
            pairs.append((port, info))
            result.append(info)
        if details:
            _add_details(kind, [(port, info) for port, info in pairs if not info.hidden], user)
    return result


def _device_bays(device, user, details):
    """Top-level module bays: 'connected' when a module is installed."""
    result = []
    bays = ModuleBay.objects.filter(device=device, parent__isnull=True)
    is_hidden = _hidden_test(bays, user)
    is_hidden_module = _hidden_test(Module.objects.filter(device=device), user)
    for bay in bays.select_related('installed_module__module_type'):
        module = getattr(bay, 'installed_module', None)
        # An installed module the user may not view is shown, but not named.
        shown = module if module and not is_hidden_module(module) else None
        info = PortInfo(
            kind=PortKindChoices.MODULEBAY, name=bay.name,
            type_label=str(shown.module_type) if shown else _('Restricted') if module else _('Empty'),
            status=CONNECTED if module else FREE,
            disabled=not bay.enabled,
            hidden=is_hidden(bay),
        )
        if details:
            info.url = bay.get_absolute_url()
            if shown:
                info.rows = [{'label': _('Module'), 'text': str(shown.module_type),
                              'url': shown.get_absolute_url()}]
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


def type_ports(device_type, kinds, user):
    """PortInfo for each port template of the device type, all free."""
    result = []
    for kind in kinds:
        if kind == PortKindChoices.MODULEBAY:
            bays = ModuleBayTemplate.objects.filter(device_type=device_type)
            is_hidden = _hidden_test(bays, user)
            for bay in bays:
                result.append(PortInfo(kind=kind, name=bay.name, type_label=_('Empty'), hidden=is_hidden(bay)))
            continue
        model = PORT_MODELS[kind][1]
        queryset = model.objects.filter(device_type=device_type)
        is_hidden = _hidden_test(queryset, user)
        if kind == PortKindChoices.INTERFACE:
            queryset = queryset.exclude(type__in=NONCONNECTABLE_IFACE_TYPES)
        for template in queryset:
            result.append(PortInfo(
                kind=kind, name=_template_name(template), type=template.type or '',
                type_label=template.get_type_display() if template.type else '',
                disabled=kind == PortKindChoices.INTERFACE and not getattr(template, 'enabled', True),
                hidden=is_hidden(template),
            ))
    return result
