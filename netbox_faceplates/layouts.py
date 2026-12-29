"""
Works out what one face of a device (or device type) looks like: which
layout applies, which ports it shows and where each one goes.

Which layout applies, first match wins:
1. the device's own layout for that face (a per-device override);
2. its device type's layout for that face;
3. an auto layout with default settings.
"""
import re
from dataclasses import dataclass, field

from django.db.models import Q
from django.utils.translation import gettext as _

from . import autolayout, ports
from .choices import FaceChoices, LabelPerChoices, ModeChoices, PortKindChoices
from .connectors import EAR_WIDTH, FACE_WIDTH, SHAPES
from .models import FaceplateLayout
from .settings import get_setting

# A port name that starts with its stack member: "Gi2/0/1" is "Gi", 2, "/0/1".
MEMBER_NAME = re.compile(r'(?P<prefix>[^\d/]*)(?P<member>[0-9]+)(?P<rest>/.+)')


@dataclass
class Face:
    face: str
    height: float
    layout: FaceplateLayout = None
    # Where the layout comes from, for the page ("Device type, manual layout", ...).
    source: str = ''
    # The picture behind a manual layout (an ImageFieldFile), or None.
    picture: object = None
    # (PortInfo, Rect) for every port drawn.
    placed: list = field(default_factory=list)
    # Ports of a manual layout that have no position yet.
    unplaced: list = field(default_factory=list)
    # (kind, layout name) of ports the user may not view. Never shown; the editor
    # needs them so that saving keeps their places.
    hidden: set = field(default_factory=set)
    # Rects of blank positions (auto layouts with "Expected ports") and of hidden ports.
    blanks: list = field(default_factory=list)
    # Port numbers of an auto layout (manual layouts set them per port).
    labels: list = field(default_factory=list)
    # Draw the lower jack of stacked RJ45 pairs upside down (latch down).
    mirror_rows: bool = True


@dataclass
class Label:
    """A port or adapter number, written on one side of a rect."""
    text: str
    side: str
    rect: object
    size: float


def default_kinds(face):
    key = 'front_port_kinds' if face == FaceChoices.FRONT else 'rear_port_kinds'
    return list(get_setting(key))


def find_layout(face, device=None, device_type=None):
    """The layout that applies to this face, or None for default auto layout."""
    if device is not None:
        layout = FaceplateLayout.objects.filter(device=device, face=face).first()
        if layout:
            return layout
        device_type = device.device_type
    return FaceplateLayout.objects.filter(device_type=device_type, face=face).first()


def settings_of(layout):
    if layout is None or layout.mode != ModeChoices.AUTO:
        return autolayout.Settings()
    return autolayout.Settings(
        rows=layout.rows, flow=layout.flow, group_size=layout.group_size, numbering_start=layout.numbering_start,
        adapter_ports=layout.adapter_ports or 1, expected_ports=layout.expected_ports,
        label_side=layout.label_side, label_size=layout.label_size, label_per_port=layout.label_per == 'port',
    )


def build_face(face, device=None, device_type=None, layout=None, user=None, details=True):
    """
    Everything needed to draw one face. Pass a device for live status, or
    only a device type for a preview from its templates (all ports free).
    `layout` skips the lookup (the layout editor previews a given layout).
    Ports `user` may not view keep their place but are drawn as blank covers;
    without a user, that is every port.
    """
    if layout is None:
        layout = find_layout(face, device=device, device_type=device_type)
    device_type = device.device_type if device is not None else device_type
    height = autolayout.face_height(device_type.u_height)
    kinds = (layout.port_kinds if layout and layout.port_kinds else None) or default_kinds(face)
    if device is not None:
        items = ports.device_ports(device, kinds, user=user, details=details)
    else:
        items = ports.type_ports(device_type, kinds, user)

    result = Face(face=face, height=height, layout=layout, source=_describe(layout),
                  mirror_rows=layout.mirror_rows if layout is not None else True)
    if layout is not None and layout.mode == ModeChoices.MANUAL:
        result.picture = picture_of(layout, device_type, face)
        _place_manual(result, items, layout, device)
    else:
        positions, blank_positions = {}, []
        rects = autolayout.auto_layout(items, settings_of(layout), device_type.u_height, blanks=result.blanks,
                                       positions=positions, blank_positions=blank_positions)
        # Show the panel position each port was given, so a misread name is easy to spot.
        for index, position in positions.items():
            items[index].rows.insert(0, {'label': _('Position'), 'text': str(position), 'url': ''})
        if layout is not None and layout.label_side:
            _number_auto(result, items, rects, positions, blank_positions, layout)
        result.placed = [(item, rect) for item, rect in zip(items, rects) if rect is not None]
    _hide(result, items)
    # Bays first, so the ports of their modules are drawn on top of them.
    result.placed.sort(key=lambda pair: pair[0].kind != PortKindChoices.MODULEBAY)
    return result


def _hide(result, items):
    """Turn the ports the user may not view into blank covers, now that every port has its place."""
    result.hidden = {(item.kind, item.layout_name) for item in items if item.hidden}
    result.blanks += [rect for item, rect in result.placed if item.hidden]
    result.placed = [(item, rect) for item, rect in result.placed if not item.hidden]
    result.unplaced = [item for item in result.unplaced if not item.hidden]


def has_hidden_port(block, hidden):
    """Whether an editor block holds a hidden port (Face.hidden). The editor's keys are "kind:name"."""
    return any(tuple(key.split(':', 1)) in hidden for key in block.get('keys', ()))


def _number_auto(result, items, rects, positions, blank_positions, layout):
    """
    Port numbers for an auto layout, added to result.labels. A number is the
    panel position: from "Expected ports" when set (blanks are numbered too),
    else read from the names (see autolayout._slots), else the place in the
    list. With ports per adapter set, each adapter is numbered once instead
    (1-48 on a 96-fibre panel), beside the whole adapter, unless the layout
    numbers each port (autolayout.number_sides says where those go).
    """
    per = layout.adapter_ports or 1
    plain = [i for i, item in enumerate(items)
             if rects[i] is not None and item.kind != PortKindChoices.MODULEBAY and not item.bay]
    if not plain:
        return
    if positions:
        slots = [positions.get(i) for i in plain]
    else:
        slots = autolayout._slots([items[i].name for i in plain], 10 ** 6, per)
    if not slots or not all(slots):
        slots = list(range(1, len(plain) + 1))

    # Hidden ports get no number; an adapter does while one of its ports is shown.
    hidden = {id(rects[i]) for i in plain if items[i].hidden}

    # Everything at a panel position: ports and blanks, grouped by adapter.
    spots = [(slot, rects[i]) for i, slot in zip(plain, slots)] + list(zip(blank_positions, result.blanks))
    adapters = {}
    for slot, rect in spots:
        adapters.setdefault((slot - 1) // per, []).append((slot, rect))

    # Numbers shrink with the ports when a crowded layout is scaled down to fit.
    first = items[plain[0]]
    size = layout.label_size * min(1.0, rects[plain[0]].w / SHAPES[first.shape].width)
    if per > 1 and layout.label_per == LabelPerChoices.PORT:
        # Every port numbered: the side goes by where the port sits in its adapter,
        # top to bottom, so "Numbering starts: bottom" still gets its numbers outside.
        for members in adapters.values():
            members.sort(key=lambda pair: pair[1].y)
            sides = autolayout.number_sides(layout.label_side, len(members), per_port=True)
            for (slot, rect), side in zip(members, sides):
                if id(rect) in hidden:
                    continue
                result.labels.append(Label(str(slot), side if len(members) > 1 else 'top', rect, size))
        return
    adapters = {adapter: [rect for _slot, rect in members] for adapter, members in adapters.items()}
    boxes = []
    for adapter, box in sorted(adapters.items()):
        if all(id(rect) in hidden for rect in box):
            continue
        x1, y1 = min(r.x for r in box), min(r.y for r in box)
        x2, y2 = max(r.x + r.w for r in box), max(r.y + r.h for r in box)
        boxes.append((adapter, autolayout.Rect(x1, y1, x2 - x1, y2 - y1)))
    if not boxes:
        return
    # "Outside": the top row's numbers above it, the bottom row's below it. Rows
    # between get theirs above or on the left, whichever has more room.
    top = min(round(r.y, 1) for _a, r in boxes)
    bottom = max(round(r.y, 1) for _a, r in boxes)
    obstacles = [r for r in rects if r is not None] + list(result.blanks)
    bounds = (EAR_WIDTH, 0, FACE_WIDTH - EAR_WIDTH, result.height)
    for adapter, rect in boxes:
        side, text = layout.label_side, str(adapter + 1)
        if side == 'outside':
            side = 'top' if round(rect.y, 1) == top else 'bottom' if round(rect.y, 1) == bottom else max(
                ('top', 'left'), key=lambda s: autolayout.place_label(rect, s, size, len(text), obstacles, bounds))
        result.labels.append(Label(text, side, rect, size))


def picture_of(layout, device_type, face):
    """The layout's own picture, else the device type's picture for that face."""
    if layout.image:
        return layout.image
    image = device_type.front_image if face == FaceChoices.FRONT else device_type.rear_image
    return image or None


def _match_stack_member(items, spots, device):
    """
    Lets a virtual chassis member use a layout drawn with another member's port
    names: "Gi2/0/1" on the member at position 2 takes the place of "Gi1/0/1".

    Only for ports without a place of their own, and only when the first number
    of the name is the member's position. Devices outside a virtual chassis keep
    matching by exact name.
    """
    if device is None or device.virtual_chassis_id is None or device.vc_position is None:
        return
    taken = {(item.kind, item.layout_name) for item in items}
    # The free places by name without the member number: (kind, "Gi", "/0/1") -> their names.
    free = {}
    for kind, name in spots:
        match = MEMBER_NAME.match(name)
        if match and (kind, name) not in taken:
            free.setdefault((kind, match['prefix'], match['rest']), []).append(name)
    for item in items:
        match = MEMBER_NAME.match(item.name)
        if not match or (item.kind, item.layout_name) in spots or int(match['member']) != device.vc_position:
            continue
        names = free.get((item.kind, match['prefix'], match['rest']), ())
        if len(names) == 1:  # with several, it is unclear which one is meant
            item.key = names[0]


def _place_manual(result, items, layout, device=None):
    """Positions from the layout's placements. Ports of a module sit inside their placed bay."""
    spots = {(p.kind, p.name): p for p in layout.placements.all()}
    _match_stack_member(items, spots, device)

    def rect_of(item):
        spot = spots.get((item.kind, item.layout_name))
        if spot is None:
            return None
        item.label, item.label_size = spot.label_side, layout.label_size
        return autolayout.Rect(spot.x * FACE_WIDTH, spot.y * result.height,
                               spot.width * FACE_WIDTH, spot.height * result.height)

    bay_rects = {item.name: rect_of(item) for item in items if item.kind == PortKindChoices.MODULEBAY}
    by_bay = {}
    for item in items:
        rect = rect_of(item)
        if rect is not None:
            result.placed.append((item, rect))
        elif item.bay and bay_rects.get(item.bay):
            by_bay.setdefault(item.bay, []).append(item)
        else:
            result.unplaced.append(item)
    for bay, members in by_bay.items():
        for item, rect in zip(members, autolayout.fit_inside(members, bay_rects[bay])):
            if rect is not None:
                result.placed.append((item, rect))
            else:
                result.unplaced.append(item)


def _describe(layout):
    if layout is None:
        return _('Automatic layout, default settings')
    owner = _('This device') if layout.device_id else _('Device type')
    mode = _('manual layout') if layout.mode == ModeChoices.MANUAL else _('automatic layout')
    return f'{owner}, {mode}'


def faces_with_faceplate(device):
    """The faces ('front', 'rear') of one device that have a faceplate (see faceplate_faces)."""
    faces = {face for _pk, face in faceplate_faces([device])}
    return [face for face in FaceChoices.values() if face in faces]


def faceplate_faces(devices):
    """
    {(device pk, face)} for the devices that have a faceplate on that face.
    Faceplates are opt-in:

    - a saved layout for that face, the device's own or its device type's
      (an Auto layout with no settings is enough to turn a type on);
    - or the device's role is listed in the `auto_device_roles` setting and
      it has ports on that face (the plugin's default port kinds per face).

    Everything else shows no faceplate anywhere: no tab, no preview, nothing
    on the component tabs or in rack elevations. A few queries for any number
    of devices, so a rack elevation asks once for the whole rack.
    """
    from dcim.constants import NONCONNECTABLE_IFACE_TYPES
    from dcim.models import ModuleBay

    devices = {d.pk: d for d in devices if d.pk is not None}
    if not devices:
        return set()
    result = set()
    type_faces = set()
    for device_id, type_id, face in FaceplateLayout.objects.filter(
        Q(device__in=list(devices)) | Q(device_type__in={d.device_type_id for d in devices.values()})
    ).values_list('device_id', 'device_type_id', 'face'):
        if device_id:
            result.add((device_id, face))
        else:
            type_faces.add((type_id, face))
    for device in devices.values():
        result.update((device.pk, face) for face in FaceChoices.values() if (device.device_type_id, face) in type_faces)

    # Roles turned on for auto faceplates: every face with ports on it.
    roles = set(get_setting('auto_device_roles'))
    auto = [pk for pk, d in devices.items() if d.role_id and d.role.slug in roles]
    if auto:
        for face in FaceChoices.values():
            for kind in default_kinds(face):
                model = ModuleBay if kind == PortKindChoices.MODULEBAY else ports.PORT_MODELS[kind][0]
                queryset = model.objects.filter(device__in=auto)
                if kind == PortKindChoices.INTERFACE:
                    queryset = queryset.exclude(type__in=NONCONNECTABLE_IFACE_TYPES)
                result.update((pk, face) for pk in queryset.values_list('device_id', flat=True).distinct())
    return result
