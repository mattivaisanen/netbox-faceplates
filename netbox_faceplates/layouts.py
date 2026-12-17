"""
Works out what one face of a device (or device type) looks like: which
layout applies, which ports it shows and where each one goes.

Which layout applies, first match wins:
1. the device's own layout for that face (a per-device override);
2. its device type's layout for that face;
3. an auto layout with default settings.
"""
from dataclasses import dataclass, field

from django.utils.translation import gettext as _

from . import autolayout, ports
from .choices import FaceChoices, ModeChoices, PortKindChoices
from .connectors import FACE_WIDTH
from .models import FaceplateLayout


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
    # Rects of blank positions (auto layouts with "Expected ports").
    blanks: list = field(default_factory=list)
    # Draw the lower jack of stacked RJ45 pairs upside down (latch down).
    mirror_rows: bool = True


def default_kinds(face):
    from . import NetBoxFaceplatesConfig

    key = 'front_port_kinds' if face == FaceChoices.FRONT else 'rear_port_kinds'
    return list(NetBoxFaceplatesConfig.settings(key))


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
    )


def build_face(face, device=None, device_type=None, layout=None, user=None, details=True):
    """
    Everything needed to draw one face. Pass a device for live status, or
    only a device type for a preview from its templates (all ports free).
    `layout` skips the lookup (the layout editor previews a given layout).
    """
    if layout is None:
        layout = find_layout(face, device=device, device_type=device_type)
    device_type = device.device_type if device is not None else device_type
    height = autolayout.face_height(device_type.u_height)
    kinds = (layout.port_kinds if layout and layout.port_kinds else None) or default_kinds(face)
    if device is not None:
        items = ports.device_ports(device, kinds, user=user, details=details)
    else:
        items = ports.type_ports(device_type, kinds)

    result = Face(face=face, height=height, layout=layout, source=_describe(layout),
                  mirror_rows=layout.mirror_rows if layout is not None else True)
    if layout is not None and layout.mode == ModeChoices.MANUAL:
        result.picture = picture_of(layout, device_type, face)
        _place_manual(result, items, layout)
    else:
        positions = {}
        rects = autolayout.auto_layout(items, settings_of(layout), device_type.u_height, blanks=result.blanks,
                                       positions=positions)
        # Show the panel position each port was given, so a misread name is easy to spot.
        for index, position in positions.items():
            items[index].rows.insert(0, {'label': _('Position'), 'text': str(position), 'url': ''})
        result.placed = [(item, rect) for item, rect in zip(items, rects) if rect is not None]
        if layout is not None and layout.label_side:
            for item, _rect in result.placed:
                item.label = layout.label_side
    # Bays first, so the ports of their modules are drawn on top of them.
    result.placed.sort(key=lambda pair: pair[0].kind != PortKindChoices.MODULEBAY)
    return result


def picture_of(layout, device_type, face):
    """The layout's own picture, else the device type's picture for that face."""
    if layout.image:
        return layout.image
    image = device_type.front_image if face == FaceChoices.FRONT else device_type.rear_image
    return image or None


def _place_manual(result, items, layout):
    """Positions from the layout's placements. Ports of a module sit inside their placed bay."""
    spots = {(p.kind, p.name): p for p in layout.placements.all()}

    def rect_of(item):
        spot = spots.get((item.kind, item.layout_name))
        if spot is None:
            return None
        item.label = spot.label_side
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
        return _('Auto layout, default settings')
    owner = _('This device') if layout.device_id else _('Device type')
    mode = _('manual layout') if layout.mode == ModeChoices.MANUAL else _('auto layout')
    return f'{owner}, {mode}'


def faces_with_faceplate(device):
    """
    The faces ('front', 'rear') of a device that have a faceplate worth
    showing: a saved layout (the device's or its type's), or ports on that
    face while the device type has no picture for it. Rack elevations use
    the same rule (elevation.py, batched per rack).
    """
    from dcim.constants import NONCONNECTABLE_IFACE_TYPES
    from dcim.models import ModuleBay

    from . import NetBoxFaceplatesConfig

    faces = set(
        FaceplateLayout.objects.filter(device=device).values_list('face', flat=True)
    ) | set(
        FaceplateLayout.objects.filter(device_type=device.device_type_id).values_list('face', flat=True)
    )
    if NetBoxFaceplatesConfig.settings('elevation_auto_without_image'):
        device_type = device.device_type
        for face in FaceChoices.values():
            if face in faces or (device_type.front_image if face == FaceChoices.FRONT else device_type.rear_image):
                continue
            for kind in default_kinds(face):
                model = ModuleBay if kind == PortKindChoices.MODULEBAY else ports.PORT_MODELS[kind][0]
                queryset = model.objects.filter(device=device)
                if kind == PortKindChoices.INTERFACE:
                    queryset = queryset.exclude(type__in=NONCONNECTABLE_IFACE_TYPES)
                if queryset.exists():
                    faces.add(face)
                    break
    return [face for face in FaceChoices.values() if face in faces]
