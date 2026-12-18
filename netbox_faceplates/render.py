"""
Draws a faceplate (layouts.Face) as SVG.

The same drawing is used on the device's Faceplate tab (inline, with hover
cards) and in rack elevations (a standalone SVG file). Each port is a small
flat picture of its connector, scaled into its rectangle:

- the adapter or jack body keeps its connector colour (APC green, UPC blue);
- a cabled port gets a plug in its opening: green when the cable is
  connected, amber when it is planned or being decommissioned;
- a free port shows its empty opening;
- a disabled interface gets a red diagonal strike.

Over a picture (manual layouts) ports are drawn as outlines of their
connector instead, so the picture's own ports show through: an empty
outline when free, filled with the plug colour when cabled.

No text or group frames are drawn by default; the hover card carries the
names. Port numbers can be switched on per layout (auto) or per port
(manual), written on one side of each port.
"""
import base64
import mimetypes
import re

import svgwrite

from . import autolayout
from . import connectors as c
from .choices import PortKindChoices
from .connectors import EAR_WIDTH, FACE_WIDTH, SHAPES, UNIT_HEIGHT
from .ports import CONNECTED, PLANNED, PortInfo

METAL = '#24282e'
EAR = '#1d2024'
EAR_HOLE = '#e4e7eb'
JACK_BODY = '#5b616b'
CAGE_BODY = '#8a919b'
EMPTY_FERRULE = '#f1f2f4'
BAY_WITH_MODULE = '#3a3f47'
BAY_EMPTY = '#1f2227'
OUTLINE_FREE = '#f1f3f5'  # outline of a free port over a picture
OUTLINE_HALO = '#000'
LABEL_TEXT = '#e9ecef'  # port numbers (optional)
LABEL_SIZE = 9
LABEL_FONT = 'Inter, system-ui, sans-serif'  # NetBox's own UI font, when the page has it loaded
BLANK_COVER = '#353a42'  # blanking cover where the hardware has room for a port NetBox doesn't list


def _darker(colour, factor=0.65):
    """A darker shade of a #rrggbb colour (adapter side tabs)."""
    value = colour.lstrip('#')
    r, g, b = (int(value[i:i + 2], 16) for i in (0, 2, 4))
    return '#{:02x}{:02x}{:02x}'.format(*(int(v * factor) for v in (r, g, b)))


def _plug(status):
    """(fill, edge) of the plug drawn in a cabled port, or (None, None) for a free one."""
    if status == CONNECTED:
        return c.PLUG_CONNECTED, c.PLUG_CONNECTED_EDGE
    if status == PLANNED:
        return c.PLUG_PLANNED, c.PLUG_PLANNED_EDGE
    return None, None


# An LC port's opening in its 24 x 19 box (19 = the 6.25 mm pitch of a duplex
# adapter): a 14 x 14 square, so stacked ports keep a 5-unit wall between
# them, with the latch's slot (three quarters of the opening) to its left.
LC_OPENING = 'M6.5 2.5h14v14h-14v-1.75h-3v-10.5h3z'
LC_CENTRE_X = 13.5

# An SC port's opening in its 24 x 26 box (26 = the 12.7 mm pitch of a duplex
# adapter): the 7.4 x 9 mm plug housing (14 x 18.4), so stacked ports keep a
# wall of about 7.6, centred in the body, with the cutout for the plug's key
# on its left.
SC_OPENING = 'M5 3.8h14v18.4h-14v-5.7h-2v-7h2z'
SC_CENTRE_X = 12


# Outline shapes (manual layouts over a picture), in each shape's own units.
def _outline_path(key, w, h, notch_up=True):
    """SVG path of a connector's silhouette, filling its w x h box."""
    if key == 'rj45':
        # Jack opening with its latch notch (up for the top row, down for the bottom row).
        if notch_up:
            return f'M0.5 4.5h5v-4h{w - 11}v4h5v{h - 5}h-{w - 1}z'
        return f'M0.5 0.5h{w - 1}v{h - 5}h-5v4h-{w - 11}v-4h-5z'
    if key == 'mpo':
        return f'M0.5 0.5h{w / 2 - 5}v3h9v-3h{w / 2 - 5}v{h - 1}h-{w - 1}z'
    if key == 'lc':
        return LC_OPENING
    if key == 'sc':
        return SC_OPENING
    if key in ('inlet', 'outlet'):
        return f'M8 0.5h{w - 16}l7.5 8v{h - 9}h-{w - 1}v-{h - 9}z'
    return f'M0.5 0.5h{w - 1}v{h - 1}h-{w - 1}z'


def _outline(dwg, box, item, key, w, h, notch_up):
    """A port as an outline: a dark halo under a light line, so it reads on light and dark pictures."""
    plug, edge = _plug(item.status)
    d = _outline_path(key, w, h, notch_up)
    # Fibre adapters keep their polish colour in the line; other free ports are light.
    line = edge or (item.body if key in ('lc', 'sc', 'mpo') else OUTLINE_FREE)
    thin = {'vector-effect': 'non-scaling-stroke', 'stroke-linejoin': 'round'}
    box.add(dwg.path(d=d, fill='none', stroke=OUTLINE_HALO, stroke_width=3.5, stroke_opacity=0.6, **thin))
    shape = dwg.path(d=d, fill=plug or '#000', stroke=line, stroke_width=1.6, class_='nbf-fill', **thin)
    shape['fill-opacity'] = 0.85 if plug else 0  # transparent but still hoverable
    box.add(shape)


def mirrored_ports(placed):
    """
    Indexes of RJ45 ports drawn upside down (latch down). Jacks stacked in a
    column alternate, as on real hardware: the top one's latch points up, the
    one below it points down, and so on.
    """
    jacks = [(i, rect) for i, (item, rect) in enumerate(placed) if item.shape == 'rj45']
    columns = []
    for i, rect in sorted(jacks, key=lambda j: (j[1].x, j[1].y)):
        centre = rect.x + rect.w / 2
        for column in columns:
            if abs(column['centre'] - centre) < rect.w / 2:
                column['ports'].append((i, rect))
                break
        else:
            columns.append({'centre': centre, 'ports': [(i, rect)]})
    result = set()
    for column in columns:
        ordered = sorted(column['ports'], key=lambda j: j[1].y)
        result.update(i for n, (i, _rect) in enumerate(ordered) if n % 2)
    return result


def _stacked(upper, lower):
    """True when lower sits right under upper, touching: two ports of one adapter."""
    return abs(upper.y + upper.h - lower.y) < 0.5 and abs(upper.x - lower.x) < 0.5


def adapter_roles(placed):
    """
    LC and SC ports stacked in one adapter (touching, one above the other),
    as {index: (place, duplex)}: place is 'top', 'middle' or 'bottom' in the
    adapter, so the ports are drawn as one adapter body with a thin wall
    between them, like a real duplex adapter. duplex is True for both ports
    of a cabled pair (top and the one under it): their LC latches are joined
    by a duplex clip.
    """
    fibre = sorted((i for i, (item, _rect) in enumerate(placed) if item.shape in ('lc', 'sc')),
                   key=lambda i: (round(placed[i][1].x, 1), placed[i][1].y))
    below = {}  # index -> index of the port right under it in the same adapter
    for i, j in zip(fibre, fibre[1:]):
        (item, upper), (other, lower) = placed[i], placed[j]
        if other.shape == item.shape and _stacked(upper, lower):
            below[i] = j
    above = {j: i for i, j in below.items()}
    roles = {}
    for i in set(below) | set(above):
        place = 'middle' if i in below and i in above else 'top' if i in below else 'bottom'
        roles[i] = (place, False)
    # Duplex plugs: cabled pairs, taken top down so a port is in one pair only.
    for i in sorted(below, key=lambda i: fibre.index(i)):
        j = below[i]
        if roles[i][1] or not (_plug(placed[i][0].status)[0] and _plug(placed[j][0].status)[0]):
            continue
        roles[i], roles[j] = (roles[i][0], 'upper'), (roles[j][0], 'lower')
    return roles


def icon(shape_key, notch_up=True):
    """A free port's outline as a standalone SVG string (the layout editor draws areas with it)."""
    shape = SHAPES[shape_key]
    dwg = svgwrite.Drawing(size=('100%', '100%'), profile='full', debug=False)
    dwg.viewbox(0, 0, shape.width, shape.height)
    dwg.attribs['preserveAspectRatio'] = 'none'
    port = PortInfo(kind='frontport', name='', type='lc-apc' if shape_key in ('lc', 'sc', 'mpo') else '')
    _outline(dwg, dwg, port, shape.key, shape.width, shape.height, notch_up)
    return dwg.tostring()


def _connector(dwg, item, rect, outline=False, notch_up=True, role=None):
    """
    One port as a nested SVG in its rectangle, drawn at its shape's own size and
    stretched to fit. role (see adapter_roles) draws a port of a stacked
    adapter, or a plug as one half of a duplex plug.
    """
    shape = SHAPES[item.shape]
    w, h = shape.width, shape.height
    box = dwg.svg(insert=(round(rect.x, 2), round(rect.y, 2)), size=(round(rect.w, 2), round(rect.h, 2)),
                  viewBox=f'0 0 {w} {h}', preserveAspectRatio='none')
    plug, edge = _plug(item.status)
    # The opening, where a plug shows; class nbf-fill lets the tab colour it (ports picked for a cable).
    hole = {'fill': plug or c.OPENING, 'class_': 'nbf-fill'}
    if plug:
        hole.update(stroke=edge, stroke_width=1)
    body = item.body
    key = shape.key

    if outline:
        _outline(dwg, box, item, key, w, h, notch_up)
        if item.disabled:
            box.add(dwg.line((2, h - 2), (w - 2, 2), stroke=c.DISABLED_STRIKE, stroke_width=2.5))
        return box

    if key == 'rj45':
        box.add(dwg.rect((0, 0), (w, h), rx=1, fill=JACK_BODY))
        # Latch notch up, or down for the lower jack of a stacked pair (see mirrored_ports).
        box.add(dwg.path(d='M3 6h4v-3h8v3h4v10h-16z' if notch_up else 'M3 2h16v10h-4v3h-8v-3h-4z', **hole))
    elif key in ('sfp', 'qsfp'):
        box.add(dwg.rect((0, 0), (w, h), fill=CAGE_BODY))
        box.add(dwg.rect((3, 5), (w - 6, h - 10), **hole))
    elif key == 'lc':
        _lc(dwg, box, item, role)
    elif key == 'sc':
        _sc(dwg, box, item, role)
    elif key == 'mpo':
        box.add(dwg.rect((0, 0), (w, h), rx=2, fill=body))
        box.add(dwg.rect((26, 2), (8, 4), fill=_darker(body)))  # key
        box.add(dwg.rect((8, 7), (44, 10), fill=plug or EMPTY_FERRULE, class_='nbf-fill',
                         **({'stroke': edge} if plug else {})))
        if not plug:
            box.add(dwg.rect((14, 11), (32, 2), fill='#0b0c0e'))
    elif key in ('inlet', 'outlet'):
        box.add(dwg.rect((0, 0), (w, h), rx=3, fill='#1b1d21'))
        box.add(dwg.path(d='M12 8h32l6 7v21h-44v-21z', fill=plug or ('#3a3f47' if key == 'inlet' else '#0b0c0e'),
                         class_='nbf-fill',
                         **({'stroke': edge} if plug else {})))
        if not plug:
            # Pins on an inlet (C14), slots on an outlet (C13).
            colour = '#c9b27a' if key == 'inlet' else '#3a3f47'
            for x in (18, 26, 34):
                box.add(dwg.rect((x, 19), (4, 10), fill=colour))
    else:
        box.add(dwg.rect((0, 0), (w, h), rx=1, fill=JACK_BODY))
        box.add(dwg.rect((3, 3), (w - 6, h - 6), **hole))

    if item.disabled:
        box.add(dwg.line((2, h - 2), (w - 2, 2), stroke=c.DISABLED_STRIKE, stroke_width=2.5))
    return box


def _adapter_body(dwg, box, body, w, h, place, flange):
    """
    A fibre adapter's coloured body and its side flanges. A port inside a
    stacked adapter (place 'top', 'middle', 'bottom') has square corners
    where it meets the next port, and the flanges sit around that join, so
    the ports read as one adapter.
    """
    flange_y, flange_h = flange
    if place == 'top':
        flange_y, flange_h = h - flange_h / 2, flange_h / 2
    elif place == 'bottom':
        flange_y, flange_h = 0, flange_h / 2
    elif place == 'middle':
        flange_y, flange_h = 0, h
    box.add(dwg.rect((0, flange_y), (w, flange_h), fill=_darker(body)))
    box.add(dwg.rect((2, 0), (w - 4, h), rx=2, fill=body))
    if place in ('top', 'middle'):
        box.add(dwg.rect((2, h / 2), (w - 4, h / 2), fill=body))  # square bottom corners
    if place in ('bottom', 'middle'):
        box.add(dwg.rect((2, 0), (w - 4, h / 2), fill=body))  # square top corners


def _lc(dwg, box, item, role):
    """
    An LC adapter port, in proportion to a duplex LC drawing (6.25 mm pitch):
    a square opening about three quarters of the pitch, a wall a quarter of
    the pitch between stacked ports, the slot for the latch's fixed base
    (three quarters of the opening) on its left, as on nearly all LC panels,
    and the ferrule as two rings. The latch's spring arm is left out.

    Free: a dark opening with the ferrule. Cabled: the plug fills the opening
    and its latch the slot. Ports stacked in one adapter (role from
    adapter_roles) share one body, and a cabled pair's latch bases are joined
    by the fixed part of the duplex clip, one bar down the left over the wall.
    """
    plug, edge = _plug(item.status)
    w, h = SHAPES['lc'].width, SHAPES['lc'].height
    place, duplex = role or (None, False)
    _adapter_body(dwg, box, item.body, w, h, place, (5, 9))
    # Same geometry upright or stacked: the box's height is the pitch, so the
    # 2.5 margins top and bottom make the wall between stacked ports.
    opening = dwg.path(d=LC_OPENING, fill=plug or c.OPENING, class_='nbf-fill')
    if plug:
        opening.update({'stroke': edge, 'stroke-width': 1})
    box.add(opening)
    centre = (LC_CENTRE_X, h / 2)
    if plug:
        box.add(dwg.rect((3.5, h / 2 - 5.25), (3, 10.5), fill=edge))  # the latch's fixed base
        if duplex:
            # The duplex clip's fixed part: a bar joining this latch base to the other half's, over the wall.
            y, height = (h / 2, h / 2) if duplex == 'upper' else (0, h / 2)
            box.add(dwg.rect((3.5, y), (3, height), fill=edge))
        box.add(dwg.circle(centre, 2.6, fill='none', stroke=edge, stroke_width=0.9))
        box.add(dwg.circle(centre, 1.1, fill=edge))
    else:
        box.add(dwg.circle(centre, 2.6, fill=EMPTY_FERRULE))
        box.add(dwg.circle(centre, 1.1, fill='#9aa0a8'))


def _sc(dwg, box, item, role):
    """
    An SC adapter port, in proportion to a duplex SC adapter (12.7 mm pitch):
    the opening is the plug's 7.4 x 9 mm housing, with the cutout for the
    plug's key on its left, and the 2.5 mm ferrule as two rings.

    Free: a dark opening with the ferrule's sleeve. Cabled: the plug fills
    the opening and its key the cutout. Ports stacked in one adapter share one
    body, and a cabled pair's keys are joined by the duplex clip, one bar down
    the left over the wall.
    """
    plug, edge = _plug(item.status)
    w, h = SHAPES['sc'].width, SHAPES['sc'].height
    place, duplex = role or (None, False)
    _adapter_body(dwg, box, item.body, w, h, place, (6, 14))
    opening = dwg.path(d=SC_OPENING, fill=plug or c.OPENING, class_='nbf-fill')
    if plug:
        opening.update({'stroke': edge, 'stroke-width': 1})
    box.add(opening)
    centre = (SC_CENTRE_X, h / 2)
    if plug:
        box.add(dwg.rect((3, h / 2 - 3.5), (2, 7), fill=edge))  # the plug's key
        if duplex:
            # The duplex clip: a bar from this key on to the other half's, over the wall.
            y, height = (h / 2, h / 2) if duplex == 'upper' else (0, h / 2)
            box.add(dwg.rect((3, y), (2, height), fill=edge))
        box.add(dwg.circle(centre, 3.6, fill='none', stroke=edge, stroke_width=1))
        box.add(dwg.circle(centre, 1.5, fill=edge))
    else:
        box.add(dwg.circle(centre, 3.6, fill=EMPTY_FERRULE))
        box.add(dwg.circle(centre, 1.5, fill='#9aa0a8'))


def _bay(dwg, item, rect):
    """A module bay: a plate, lighter when a module is installed. Its ports are drawn on top."""
    group = dwg.g()
    group.add(dwg.rect((rect.x, rect.y), (rect.w, rect.h), rx=3,
                      fill=BAY_WITH_MODULE if item.status == CONNECTED else BAY_EMPTY, stroke='#000',
                      stroke_width=0.5))
    for x in (rect.x + 5, rect.x + rect.w - 5):
        group.add(dwg.circle((x, rect.y + rect.h / 2), min(2.5, rect.h / 8), fill='#8a919b'))
    return group


def _picture_href(picture, embed):
    """URL of a layout picture, or a data: URL when the SVG must stand alone."""
    if not embed:
        return picture.url
    try:
        picture.open('rb')
        data = picture.read()
    finally:
        picture.close()
    mime = mimetypes.guess_type(picture.name)[0] or 'image/png'
    return f'data:{mime};base64,{base64.b64encode(data).decode()}'


def render(face, interactive=False, embed_picture=False):
    """
    The faceplate as an SVG string. interactive=True adds what the tab's
    script needs (an index and focus per port); embed_picture=True puts a
    manual layout's picture inside the SVG, needed when the SVG is shown as
    an image (rack elevations), where it can't load other files.
    """
    height = round(face.height, 2)
    dwg = svgwrite.Drawing(size=(FACE_WIDTH, height), profile='full', debug=False)
    dwg.viewbox(0, 0, FACE_WIDTH, height)
    dwg.attribs['class'] = 'nbf-face'
    dwg.attribs['preserveAspectRatio'] = 'none'

    try:
        href = _picture_href(face.picture, embed_picture) if face.picture else None
    except (OSError, ValueError):
        href = None  # a missing picture file draws the plain plate instead
    if href:
        dwg.add(dwg.image(href, insert=(0, 0), size=(FACE_WIDTH, height), preserveAspectRatio='none'))
    else:
        _plate(dwg, height)

    for rect in face.blanks:
        dwg.add(_blank(dwg, rect))
    mirror = face.mirror_rows
    flipped = mirrored_ports(face.placed) if mirror else set()
    roles = adapter_roles(face.placed)
    # Everything a port number must keep clear of, and the face between the ears.
    obstacles = [rect for _item, rect in face.placed] + list(face.blanks)
    bounds = (EAR_WIDTH, 0, FACE_WIDTH - EAR_WIDTH, height)
    numbers = _numbers(face)
    scale, gap = _number_fit(numbers, obstacles, bounds)
    for index, (item, rect) in enumerate(face.placed):
        if item.kind == PortKindChoices.MODULEBAY:
            element = _bay(dwg, item, rect)
        else:
            element = _connector(dwg, item, rect, outline=bool(href), notch_up=index not in flipped,
                                 role=roles.get(index))
        if index in numbers:
            text, side, _rect, size = numbers[index]
            dwg.add(_label(dwg, text, side, rect, size * scale, gap, on_picture=bool(href)))
        if interactive:
            group = dwg.g(class_='nbf-port', tabindex='0', role='button', **{'data-port': index})
            group['aria-label'] = item.name
            group.add(element)
            element = group
        dwg.add(element)
    for key, (text, side, rect, size) in numbers.items():
        if isinstance(key, str):  # auto layout numbers, drawn over the ports
            dwg.add(_label(dwg, text, side, rect, size * scale, gap, on_picture=bool(href)))
    return dwg.tostring()


def _numbers(face):
    """
    Every number to write on the face as {key: (text, side, rect, size)}:
    keyed by port index for manual layouts (drawn with their port), by
    'auto-N' for an auto layout's numbers (drawn after all ports).
    """
    numbers = {}
    for index, (item, rect) in enumerate(face.placed):
        if item.label and item.kind != PortKindChoices.MODULEBAY:
            # Manual layouts: the number in the port's name, on the side set for it.
            digits = re.findall(r'\d+', item.name)
            text = digits[-1] if digits else item.name
            numbers[index] = (text, _side(item.label), rect, item.label_size or LABEL_SIZE)
    for n, label in enumerate(face.labels):
        numbers[f'auto-{n}'] = (label.text, _side(label.side), label.rect, label.size or LABEL_SIZE)
    return numbers


def _number_fit(numbers, obstacles, bounds):
    """
    (scale, gap) shared by all numbers on a face, so they stay one size and
    line up: scale shrinks every number alike when one has to shrink to keep
    clear of the ports; gap (a share of the font size) is the tightest gap any
    number needs. Every number is measured as wide as the widest one, so "9"
    and "10" end at the same distance from their ports.
    """
    if not numbers:
        return 1.0, 0
    digits = max(len(text) for text, _side, _rect, _size in numbers.values())
    opposite = {'top': 'bottom', 'bottom': 'top', 'left': 'right', 'right': 'left'}
    by_side = {}
    for _text, side, rect, _size in numbers.values():
        by_side.setdefault(side, []).append(rect)

    def fit(side, rect, size, shrink):
        return autolayout.place_label(rect, side, size, digits, obstacles, bounds, shrink=shrink,
                                      facing=by_side.get(opposite[side], ()))

    scale = min(fit(side, rect, size, True)[0] / size for _text, side, rect, size in numbers.values())
    gap = min(fit(side, rect, size * scale, False)[1] / (size * scale) for _text, side, rect, size in numbers.values())
    return scale, gap


def _side(side):
    return side if side in ('left', 'right', 'bottom') else 'top'


def _label(dwg, text, side, rect, size, gap, on_picture):
    """
    A port or adapter number, written on one side of its rect, gap * size
    away from it. The gap comes from the free space around the ports
    (_number_fit), so it scales with the port spacing instead of being fixed.
    """
    gap *= size
    cap = size * autolayout.LABEL_CAP
    cx, cy = rect.x + rect.w / 2, rect.y + rect.h / 2
    # y is the text baseline: digits sit on it and reach up one cap height.
    x, y, anchor = {
        'left': (rect.x - gap, cy + cap / 2, 'end'),
        'right': (rect.x + rect.w + gap, cy + cap / 2, 'start'),
        'top': (cx, rect.y - gap, 'middle'),
        'bottom': (cx, rect.y + rect.h + gap + cap, 'middle'),
    }[side]
    label = dwg.text(text, insert=(round(x, 2), round(y, 2)), text_anchor=anchor, font_size=round(size, 1),
                     font_family=LABEL_FONT, font_weight='600', fill=LABEL_TEXT)
    label['pointer-events'] = 'none'
    if on_picture:
        # A dark edge keeps the number readable on any picture.
        label.update({'stroke': OUTLINE_HALO, 'stroke-width': 1.2, 'paint-order': 'stroke', 'stroke-opacity': 0.8})
    return label


def _blank(dwg, rect):
    """A blanking cover over a position with no port in NetBox. Neighbours touch, so a blank adapter reads as one."""
    return dwg.rect((round(rect.x, 2), round(rect.y, 2)), (round(rect.w, 2), round(rect.h, 2)), fill=BLANK_COVER)


def _plate(dwg, height):
    """The plain metal front with its two rack ears, for faces without a picture."""
    dwg.add(dwg.rect((0, 0), (FACE_WIDTH, height), fill=METAL))
    units = max(1, round(height / UNIT_HEIGHT))
    for x in (0, FACE_WIDTH - EAR_WIDTH):
        dwg.add(dwg.rect((x, 0), (EAR_WIDTH, height), fill=EAR))
        for unit in range(units):
            top = unit * UNIT_HEIGHT
            for y in (top + 10, top + UNIT_HEIGHT - 19):
                dwg.add(dwg.rect((x + 11, y), (22, 9), rx=4.5, fill=EAR_HOLE))
