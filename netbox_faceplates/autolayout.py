"""
Auto layout: where each port goes on a faceplate, worked out from the ports
alone. A pure function with no database access, so it is cheap to test and
the layout editor can reuse it ("Start from Auto Layout").

How it places ports:

1. Ports are split into blocks by kind and connector shape. Types that fit
   the same opening share a block: 8 SC/APC and 16 SC/UPC front ports are
   one grid of 24, only the adapter colour differs.
2. Inside a block ports keep their natural name order. They fill columns
   ("vertical": 1 above 2) or rows ("horizontal"); "bottom" numbering puts
   port 1 at the bottom of each column. A group size adds a gap after every
   N ports, like the blocks of 8 or 12 on many switches.
3. "Ports per adapter" stacks every N consecutive ports one above the other
   as one adapter (2 for duplex LC: 1 above 2, 3 above 4). Adapters then
   fill columns the same way: adapter 2 under adapter 1, then the next column.
   Nothing is paired unless this is set.
4. With no row count set, each block takes as few rows as let everything
   fit across the faceplate, shrinking a little rather than using one long row.
5. "Expected ports" adds blank positions, so a panel with only some
   adapters fitted still shows its full size. Ports numbered 1..N go to
   their own position (a gap in the numbers is a blank in place); otherwise
   the blanks follow the last port.
6. Spare width is shared out between the columns, so ports use the whole
   panel like real hardware (up to a limit, so a few ports don't drift apart).
7. Module bays become plates; an installed module's ports are laid out the
   same way inside their bay.
8. Blocks are packed left to right, centred, and scaled down if they would
   still not fit between the rack ears.
"""
import math
import re
from dataclasses import dataclass, replace

from .connectors import EAR_WIDTH, FACE_WIDTH, SHAPES, UNIT_HEIGHT

GROUP_GAP = 14  # extra space between groups inside a block
BLOCK_GAP = 30  # space between blocks
EDGE = 16  # space between the ears and the first or last port
MARGIN_Y = 10  # space above and below the ports
# Port number spacing. Everything is a share of the number's font size, so the
# spacing grows and shrinks with the numbers (and the numbers with the ports).
LABEL_DIGIT = 0.62  # width of one digit
LABEL_CAP = 0.73  # height of a digit
LABEL_GAP = 0.5  # gap between a port and its number kept free in auto layouts
LABEL_GAP_MIN = 0.3  # the gap never gets smaller than this...
LABEL_GAP_MAX = 0.8  # ...or bigger, so a number with lots of space around it stays by its own port
LABEL_SHRINK = 0.65  # a number with too little space shrinks down to this share of its size, not further
MAX_SPREAD = 2  # when spreading, a column gap grows by at most this many port widths
EMPTY_BAY = (120, 60)  # size of an empty module bay plate
BAY_PADDING = 8


@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float

    def moved(self, dx, dy, scale=1.0):
        return Rect(dx + self.x * scale, dy + self.y * scale, self.w * scale, self.h * scale)


@dataclass
class Settings:
    rows: int = None
    flow: str = 'vertical'
    group_size: int = None
    numbering_start: str = 'top'
    adapter_ports: int = 1
    expected_ports: int = None
    spread: bool = True
    label_side: str = ''  # port numbers beside ports: room is kept for them on that side
    label_size: float = 9  # font size of the numbers
    label_per_port: bool = False  # with adapters: number every port instead of each adapter once
    label_room: float = 1.0  # share of the room for numbers kept (less when the panel is full, see _auto_layout)


def number_sides(side, ports, per_port=False):
    """
    Where the ports of one unit (top to bottom) get their numbers: a side
    each, or None for none. Adapters are numbered once, so only their first
    port carries the number, written beside the whole adapter. Numbered per
    port, a side's numbers go beside each port; above or below (and the
    "outside" option) go above the top port and below the bottom one, with
    any ports between numbered on the left.
    """
    if not side:
        return [None] * ports
    if ports == 1 or not per_port:
        return [side] + [None] * (ports - 1)
    if side in ('left', 'right'):
        return [side] * ports
    return ['top'] + ['left'] * (ports - 2) + ['bottom']


@dataclass
class Blank:
    """A position for a port the device could have but NetBox doesn't list (a blanking cover)."""
    kind: str
    type: str
    shape: str
    name: str = ''
    bay: str = ''


def face_height(u_height):
    """Faceplate height in units for a device of this many rack units (0U counts as 1U)."""
    return UNIT_HEIGHT * max(float(u_height or 0), 1)


@dataclass(frozen=True)
class Unit:
    """What a block is made of: one port, or an adapter of `ports` ports stacked top to bottom."""
    width: float
    height: float
    gap_x: float
    gap_y: float
    ports: int = 1
    room: tuple = (0, 0, 0, 0)  # room kept for port numbers: left, top, right, bottom


ADAPTER_GAP_Y = 8  # space between adapters stacked in one column


def _unit(shape, settings, count=1, rows=1):
    """
    The unit for a shape: a single port, or an adapter when "ports per adapter"
    is set, with room around it for port numbers (count = ports in the block,
    for how many digits they have; rows = unit rows in the block).
    """
    ports = max(1, settings.adapter_ports or 1)
    gap_x, gap_y = shape.gap_x, shape.gap_y if ports == 1 else max(shape.gap_y, ADAPTER_GAP_Y)
    per_port = settings.label_per_port and ports > 1
    # Ports numbered inside adapters always have their numbers above and below each adapter.
    outside = settings.label_side == 'outside' and not per_port
    sides = {'top', 'bottom'} if outside else set(number_sides(settings.label_side, ports, per_port)) - {None}
    highest = max(count, settings.expected_ports or 0)
    if not per_port:
        highest = math.ceil(highest / ports)  # adapters are numbered, not their ports
    size = settings.label_size or 9
    # Room for the number and a gap on both sides of it (the gap to the next
    # port is also covered by the ports' own spacing).
    across = size * (LABEL_DIGIT * len(str(highest)) + 2 * LABEL_GAP) * settings.label_room
    down = size * (LABEL_CAP + 2 * LABEL_GAP) * settings.label_room
    room = tuple(across if s in sides and s in ('left', 'right') else down if s in sides else 0
                 for s in ('left', 'top', 'right', 'bottom'))
    # Numbers sit in the gaps between ports, so they never run into the next one.
    # "Outside" numbers sit above the top row and below the bottom row: the
    # room is at the block's edges. Rows between (3 or more rows) have theirs
    # above them, so each gap between rows keeps room for one row of numbers.
    gap_x += room[0] + room[2]
    if not outside:
        gap_y += room[1] + room[3]
    elif rows > 2:
        gap_y += down
    return Unit(shape.width, shape.height * ports, gap_x, gap_y, ports=ports, room=room)


def _per_group(unit, count, rows, settings):
    """Unit columns between group gaps, or None for no gaps."""
    group = settings.group_size
    if group and group < count * unit.ports:
        if settings.flow == 'vertical':
            return max(1, round(group / (rows * unit.ports)))
        return max(1, group // unit.ports)
    return None


def _block_size(unit, n, rows, settings):
    """(width, height) of a block of n ports in this many unit rows."""
    count = math.ceil(n / unit.ports)
    cols = math.ceil(count / rows)
    per_group = _per_group(unit, count, rows, settings)
    gaps = (cols - 1) // per_group if per_group else 0
    left, top, right, bottom = unit.room
    # The outer edges keep room for numbers too; inside, the gaps already include it.
    width = cols * (unit.width + unit.gap_x) - unit.gap_x + gaps * GROUP_GAP + left + right
    height = rows * (unit.height + unit.gap_y) - unit.gap_y + top + bottom
    return width, height


def _place_block(unit, n, rows, settings):
    """Rects (relative to the block's top left) for n ports, and the block size."""
    width, height = _block_size(unit, n, rows, settings)
    count = math.ceil(n / unit.ports)
    cols = math.ceil(count / rows)
    per_group = _per_group(unit, count, rows, settings)
    bottom = settings.numbering_start == 'bottom'
    rects = []
    for i in range(n):
        u, k = divmod(i, unit.ports)  # unit number, port within the unit
        if settings.flow == 'vertical':
            col, row = divmod(u, rows)
        else:
            row, col = divmod(u, cols)
        if bottom:
            row = rows - 1 - row
        x = unit.room[0] + col * (unit.width + unit.gap_x) + (col // per_group if per_group else 0) * GROUP_GAP
        y = unit.room[1] + row * (unit.height + unit.gap_y)
        # Ports inside an adapter run top to bottom (bottom to top with "bottom" numbering).
        part = unit.height / unit.ports
        k = unit.ports - 1 - k if bottom else k
        rects.append(Rect(x, y + k * part, unit.width, part))
    return rects, width, height


def _options(shape, n, settings, max_height):
    """(unit, rows) arrangements for a block, in the order they are tried."""
    unit = _unit(shape, settings, n)
    count = math.ceil(n / unit.ports)
    if settings.rows:
        # A row count set by hand always wins, even if the block then has to
        # shrink to fit the panel height. The setting counts rows of ports:
        # an adapter of two ports is two of them.
        rows = min(max(1, math.ceil(settings.rows / unit.ports)), count)
        return [(_unit(shape, settings, n, rows), rows)]
    max_rows = max(1, int((max_height + unit.gap_y) // (unit.height + unit.gap_y)))
    if unit.ports > 1:
        max_rows += 1  # one more row of adapters is often better than one very long row, even shrunk
    return [(_unit(shape, settings, n, rows), rows) for rows in range(1, min(max_rows, count) + 1)]


def _blocks(items):
    """Split items into blocks of the same kind and connector shape (any polish), first-seen order."""
    blocks = {}
    for index, item in enumerate(items):
        blocks.setdefault((item.kind, item.shape), []).append(index)
    return list(blocks.items())


def _layout_blocks(items, settings, max_width, max_height, spread=False):
    """
    Lay out items as side-by-side blocks inside max_width x max_height.
    Returns {item index: Rect} relative to the top left, and the overall size.
    """
    blocks = _blocks(items)
    if not blocks:
        return {}, 0, 0

    options = [_options(SHAPES[shape_key], len(indexes), settings, max_height) for (_, shape_key), indexes in blocks]

    def sizes_at(step):
        chosen = []
        for (_key, indexes), opts in zip(blocks, options):
            unit, rows = opts[min(step, len(opts) - 1)]
            chosen.append((unit, rows) + _block_size(unit, len(indexes), rows, settings))
        return chosen

    def scale_of(chosen):
        total = sum(c[2] for c in chosen) + BLOCK_GAP * (len(chosen) - 1)
        return min(1.0, max_width / total, max_height / max(c[3] for c in chosen))

    # Try each block's arrangements in order until everything fits across;
    # if nothing fits, take the one that needs the least shrinking.
    steps = max(len(o) for o in options)
    tried = [sizes_at(step) for step in range(steps)]
    sizes = next((c for c in tried if scale_of(c) >= 1.0), None) or max(tried, key=scale_of)

    # Share spare width out between all column and block gaps (spread). A layout
    # shrunk to fit the height (a 1U panel) is spread over the width it has at that
    # size, so it still fills the panel once shrunk.
    extra = 0
    if spread:
        total = sum(c[2] for c in sizes) + BLOCK_GAP * (len(sizes) - 1)
        room = max_width / scale_of(sizes)
        gaps = sum(math.ceil(math.ceil(len(ix) / c[0].ports) / c[1]) - 1 for (_k, ix), c in zip(blocks, sizes))
        gaps += len(sizes) - 1
        if gaps and room > total:
            limit = MAX_SPREAD * min(c[0].width for c in sizes)
            extra = min((room - total) / gaps, limit)

    rects, x, tallest = {}, 0, max(c[3] for c in sizes)
    for (_key, indexes), (unit, rows, _w, _h) in zip(blocks, sizes):
        unit = replace(unit, gap_x=unit.gap_x + extra)
        placed, width, height = _place_block(unit, len(indexes), rows, settings)
        top = (tallest - height) / 2  # centre each block vertically
        for index, rect in zip(indexes, placed):
            rects[index] = rect.moved(x, top)
        x += width + BLOCK_GAP + extra
    return rects, x - BLOCK_GAP - extra, tallest


def place_label(rect, side, size, digits, obstacles, bounds, shrink=True, facing=()):
    """
    (font size, gap) for a number written on one side of rect.

    The gap is worked out from the free space on that side: the distance to
    the nearest port (or the plate's edge) in front of the number. A third of
    the space left over after the number goes between the number and its own
    port and two thirds beyond it, so it is always clear which port a number
    belongs to. The gap stays within LABEL_GAP_MIN..LABEL_GAP_MAX of the font
    size; when even the smallest gap doesn't fit, the number shrinks (down to
    LABEL_SHRINK) rather than touch a port, unless shrink is False.

    obstacles: Rects of everything drawn (ports, blanks, bays); ones that
    overlap rect itself (the ports of the number's own adapter, its bay) are
    ignored. bounds: (left, top, right, bottom) of the usable face. facing:
    Rects whose own number is written towards this one (below the port above
    a number written on top, and so on); the space between them is shared.
    """
    left, top, right, bottom = bounds
    width, height = size * LABEL_DIGIT * digits, size * LABEL_CAP
    cx, cy = rect.x + rect.w / 2, rect.y + rect.h / 2
    eps = 0.01

    def overlaps(r):
        return r.x < rect.x + rect.w - eps and r.x + r.w > rect.x + eps and \
            r.y < rect.y + rect.h - eps and r.y + r.h > rect.y + eps

    others = [r for r in obstacles if not overlaps(r)]
    # (distance, Rect) to each port in front of the number; the plate's edge counts too (Rect None).
    if side in ('left', 'right'):
        # Ports level with the number (it is centred on its port's height).
        level = [r for r in others if r.y < cy + height / 2 and r.y + r.h > cy - height / 2]
        if side == 'left':
            ahead = [(rect.x - r.x - r.w, r) for r in level if r.x + r.w <= rect.x + eps] + [(rect.x - left, None)]
        else:
            ahead = [(r.x - rect.x - rect.w, r) for r in level if r.x >= rect.x + rect.w - eps]
            ahead.append((right - rect.x - rect.w, None))
        need = width
    else:
        # Ports in line with the number (it is centred on its port's width).
        level = [r for r in others if r.x < cx + width / 2 and r.x + r.w > cx - width / 2]
        if side == 'bottom':
            ahead = [(r.y - rect.y - rect.h, r) for r in level if r.y >= rect.y + rect.h - eps]
            ahead.append((bottom - rect.y - rect.h, None))
        else:
            ahead = [(rect.y - r.y - r.h, r) for r in level if r.y + r.h <= rect.y + eps] + [(rect.y - top, None)]
        need = height
    free, nearest = min(ahead, key=lambda pair: pair[0])
    if nearest is not None and nearest in facing:
        free /= 2  # that port's number faces this one: each gets half the space between them

    gap = (free - need) / 3
    if gap >= LABEL_GAP_MIN * size or not shrink:
        return size, max(LABEL_GAP_MIN * size, min(gap, LABEL_GAP_MAX * size))
    # Too tight: shrink the number until the smallest gap fits (need and gap both scale with size).
    scale = max(LABEL_SHRINK, free / (size * (need / size + 3 * LABEL_GAP_MIN)))
    size *= min(1.0, scale)
    return size, LABEL_GAP_MIN * size


def _slots(names, expected, adapter_ports):
    """
    Panel positions (1..expected) read from port names, or None when the
    names don't give a clear answer. Numbers that are the same on every port
    ("1/0" in GigabitEthernet1/0/3) are ignored:

    - one number varies: it is the position ("LC 37", "Gi1/0/3", "1/12");
    - two vary: adapter and fibre within it ("1-2", "Port 3 Fiber 2"), so
      position = (adapter - 1) * ports per adapter + fibre. With ports per
      adapter set, a fixed number after the adapter number is the fibre too,
      so a panel listing only fibre 1 of each adapter still lands right;
    - anything else, or two ports on one position: None.

    Numbering may start at 0 or 1.
    """
    numbers = [[int(n) for n in re.findall(r'\d+', name or '')] for name in names]
    if not numbers or len({len(n) for n in numbers}) != 1:
        return None
    varying = [i for i in range(len(numbers[0])) if len({n[i] for n in numbers}) > 1]

    def from_one(column):
        values = [n[column] for n in numbers]
        if len(set(values)) == 1:
            return [values[0] if values[0] else 1] * len(values)  # a fixed fibre number (0 or 1 based)
        return [v + 1 for v in values] if min(values) == 0 else values

    if len(varying) == 1 and adapter_ports and adapter_ports > 1:
        # Only one fibre of each adapter listed ("Port 3 Fiber 1" for every adapter):
        # a fixed number after the adapter number is still the fibre.
        after = [i for i in range(varying[0] + 1, len(numbers[0])) if numbers[0][i] <= adapter_ports]
        if after:
            varying.append(after[-1])

    if len(varying) == 1:
        slots = from_one(varying[0])
    elif len(varying) == 2:
        adapters, fibres = from_one(varying[0]), from_one(varying[1])
        per_adapter = adapter_ports if adapter_ports and adapter_ports > 1 else max(fibres)
        if max(fibres) > per_adapter:
            return None
        slots = [(a - 1) * per_adapter + f for a, f in zip(adapters, fibres)]
    else:
        return None
    if len(set(slots)) != len(slots) or min(slots) < 1 or max(slots) > expected:
        return None
    return slots


def _with_blanks(items, settings):
    """
    Items in layout order with blank positions added up to "Expected ports".
    Returns (items, origin) where origin[i] is the index in the input, or
    None for a blank.

    When the port names give each port outside a module bay its own position
    (see _slots), port N goes to position N and missing positions become
    blanks in place (adapters taken out of the middle of a panel). Otherwise
    ports keep their order and the blanks go after the last one.
    """
    bay_names = {item.name for item in items if item.kind == 'modulebay'}
    plain = [i for i, item in enumerate(items) if item.kind != 'modulebay' and item.bay not in bay_names]
    rest = [i for i in range(len(items)) if i not in set(plain)]
    expected = settings.expected_ports or 0
    if expected <= len(plain):
        return list(items), list(range(len(items)))

    numbers = _slots([items[i].name for i in plain], expected, settings.adapter_ports)
    if numbers:
        slots = [None] * expected
        for i, n in zip(plain, numbers):
            slots[n - 1] = i
    else:
        slots = plain + [None] * (expected - len(plain))

    def blank_near(position):
        # Shaped like the nearest port before it (else after it), so it joins that port's block.
        for j in list(range(position - 1, -1, -1)) + list(range(position + 1, len(slots))):
            if slots[j] is not None:
                port = items[slots[j]]
                return Blank(port.kind, port.type, port.shape)
        return Blank('frontport', '', 'generic')

    ordered = [items[i] if i is not None else blank_near(pos) for pos, i in enumerate(slots)]
    return ordered + [items[i] for i in rest], slots + rest


def auto_layout(items, settings=None, u_height=1, blanks=None, positions=None, blank_positions=None):
    """
    Positions for a faceplate. `items` are objects with kind, name, type,
    shape and bay (ports.PortInfo); module bays have kind 'modulebay'.
    Returns a list with a Rect (faceplate units) or None for each item.
    Pass a list as `blanks` to get the Rects of blank positions
    ("Expected ports") appended to it, and a dict as `positions` to get
    {item index: panel position} for the ports placed by "Expected ports",
    and a list as `blank_positions` for the panel position of each blank.
    """
    settings = settings or Settings()
    ordered, origin = _with_blanks(items, settings)
    if positions is not None and len(ordered) > len(items):
        positions.update({index: pos + 1 for pos, index in enumerate(origin[:settings.expected_ports])
                          if index is not None})
    rects = _numbered_layout(ordered, settings, u_height)
    result = [None] * len(items)
    for position, (rect, index) in enumerate(zip(rects, origin), start=1):
        if index is not None:
            result[index] = rect
        elif blanks is not None and rect is not None:
            blanks.append(rect)
            if blank_positions is not None:
                blank_positions.append(position)
    return result


def _port_width(items, rects):
    """How wide the widest port is drawn, for comparing layouts."""
    return max((r.w for item, r in zip(items, rects) if r is not None and item.kind != 'modulebay'), default=0)


def _numbered_layout(items, settings, u_height):
    """
    _auto_layout with room for port numbers, but never at the cost of port
    size: when the room would make the layout shrink to fit, less room is
    kept (the numbers then use the gaps that are there anyway).
    """
    if not settings.label_side:
        return _auto_layout(items, settings, u_height)
    plain = _auto_layout(items, replace(settings, label_side=''), u_height)
    target = _port_width(items, plain) * 0.999
    for room in (1.0, 0.75, 0.5, 0.25):
        rects = _auto_layout(items, replace(settings, label_room=room), u_height)
        if _port_width(items, rects) >= target:
            return rects
    if settings.label_per_port and (settings.adapter_ports or 1) > 1 and settings.label_side not in ('left', 'right'):
        # Every port of stacked adapters numbered above and below: two rows of numbers
        # share each gap between adapter rows, so they always keep half their room
        # (the ports shrink a little instead of the numbers running into each other).
        return _auto_layout(items, replace(settings, label_room=0.5), u_height)
    return _auto_layout(items, replace(settings, label_room=0), u_height)


def _auto_layout(items, settings, u_height):
    """auto_layout without blanks: a Rect or None for each item, in order."""
    height = face_height(u_height)
    max_width = FACE_WIDTH - 2 * (EAR_WIDTH + EDGE)
    max_height = height - 2 * MARGIN_Y

    bay_names = {item.name for item in items if item.kind == 'modulebay'}
    plain = [i for i, item in enumerate(items) if item.kind != 'modulebay' and item.bay not in bay_names]
    bays = [i for i, item in enumerate(items) if item.kind == 'modulebay']

    # Ports outside module bays, as blocks.
    spread = settings.spread and not bays  # module bays need the room themselves
    rects, width, tallest = _layout_blocks([items[i] for i in plain], settings, max_width, max_height, spread)
    parts = [(rects, plain, width, tallest)] if plain else []

    # Each module bay is a plate, with its module's ports inside.
    for bay_index in bays:
        bay = items[bay_index]
        inside = [i for i, item in enumerate(items) if item.kind != 'modulebay' and item.bay == bay.name]
        inner, w, h = _layout_blocks(
            [items[i] for i in inside], Settings(), max_width / 2, max_height - 2 * BAY_PADDING,
        )
        if inside:
            w, h = w + 2 * BAY_PADDING, h + 2 * BAY_PADDING
            inner = {k: r.moved(BAY_PADDING, BAY_PADDING) for k, r in inner.items()}
        else:
            w, h = EMPTY_BAY[0], min(EMPTY_BAY[1], max_height)
        inner[len(inside)] = Rect(0, 0, w, h)  # the plate itself, after its ports
        parts.append((inner, inside + [bay_index], w, h))

    result = [None] * len(items)
    if not parts:
        return result
    total = sum(p[2] for p in parts) + BLOCK_GAP * (len(parts) - 1)
    tallest = max(p[3] for p in parts)
    scale = min(1.0, max_width / total if total else 1, max_height / tallest if tallest else 1)
    x = (FACE_WIDTH - total * scale) / 2
    for rects, indexes, width, part_height in parts:
        top = (height - part_height * scale) / 2
        for local, index in enumerate(indexes):
            if local in rects:
                result[index] = rects[local].moved(x, top, scale)
        x += (width + BLOCK_GAP) * scale
    return result


def fit_inside(items, rect):
    """Rects for items laid out (auto, default settings) inside a rect, e.g. a module bay placed by hand."""
    inner_w, inner_h = rect.w - 2 * BAY_PADDING, rect.h - 2 * BAY_PADDING
    rects, width, height = _layout_blocks(items, Settings(), inner_w, inner_h)
    if not rects:
        return [None] * len(items)
    scale = min(1.0, inner_w / width if width else 1, inner_h / height if height else 1)
    x = rect.x + (rect.w - width * scale) / 2
    y = rect.y + (rect.h - height * scale) / 2
    return [rects[i].moved(x, y, scale) if i in rects else None for i in range(len(items))]
