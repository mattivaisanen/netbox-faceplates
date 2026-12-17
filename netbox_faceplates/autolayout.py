"""
Auto layout: where each port goes on a faceplate, worked out from the ports
alone. A pure function with no database access, so it is cheap to test and
the layout editor can reuse it ("Start from auto layout").

How it places ports:

1. Ports are split into blocks by kind and connector type, so a panel with
   8 SC/APC and 16 SC/UPC front ports gets two blocks.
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
5. Module bays become plates; an installed module's ports are laid out the
   same way inside their bay.
6. Blocks are packed left to right, centred, and scaled down if they would
   still not fit between the rack ears.
"""
import math
from dataclasses import dataclass

from .connectors import EAR_WIDTH, FACE_WIDTH, SHAPES, UNIT_HEIGHT

GROUP_GAP = 14  # extra space between groups inside a block
BLOCK_GAP = 30  # space between blocks
EDGE = 16  # space between the ears and the first or last port
MARGIN_Y = 10  # space above and below the ports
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


ADAPTER_GAP_Y = 8  # space between adapters stacked in one column


def _unit(shape, settings):
    """The unit for a shape: a single port, or an adapter when "ports per adapter" is set."""
    ports = max(1, settings.adapter_ports or 1)
    if ports == 1:
        return Unit(shape.width, shape.height, shape.gap_x, shape.gap_y)
    return Unit(shape.width, shape.height * ports, shape.gap_x, max(shape.gap_y, ADAPTER_GAP_Y), ports=ports)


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
    width = cols * (unit.width + unit.gap_x) - unit.gap_x + gaps * GROUP_GAP
    height = rows * (unit.height + unit.gap_y) - unit.gap_y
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
        x = col * (unit.width + unit.gap_x) + (col // per_group if per_group else 0) * GROUP_GAP
        y = row * (unit.height + unit.gap_y)
        # Ports inside an adapter run top to bottom (bottom to top with "bottom" numbering).
        part = unit.height / unit.ports
        k = unit.ports - 1 - k if bottom else k
        rects.append(Rect(x, y + k * part, unit.width, part))
    return rects, width, height


def _options(shape, n, settings, max_height):
    """(unit, rows) arrangements for a block, in the order they are tried."""
    unit = _unit(shape, settings)
    count = math.ceil(n / unit.ports)
    max_rows = max(1, int((max_height + unit.gap_y) // (unit.height + unit.gap_y)))
    if unit.ports > 1:
        max_rows += 1  # one more row of adapters is often better than one very long row, even shrunk
    options = [(unit, rows) for rows in range(1, min(max_rows, count) + 1)]
    if settings.rows:
        # The setting counts rows of ports: an adapter of two ports is two of them.
        options = [o for o in options if o[1] * unit.ports == settings.rows] or options
    return options


def _blocks(items):
    """Split items into blocks of the same kind and connector type, first-seen order."""
    blocks = {}
    for index, item in enumerate(items):
        blocks.setdefault((item.kind, item.type, item.shape), []).append(index)
    return list(blocks.items())


def _layout_blocks(items, settings, max_width, max_height):
    """
    Lay out items as side-by-side blocks inside max_width x max_height.
    Returns {item index: Rect} relative to the top left, and the overall size.
    """
    blocks = _blocks(items)
    if not blocks:
        return {}, 0, 0

    options = [_options(SHAPES[shape_key], len(indexes), settings, max_height) for (_, _, shape_key), indexes in blocks]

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

    rects, x, tallest = {}, 0, max(c[3] for c in sizes)
    for (_key, indexes), (unit, rows, _w, _h) in zip(blocks, sizes):
        placed, width, height = _place_block(unit, len(indexes), rows, settings)
        top = (tallest - height) / 2  # centre each block vertically
        for index, rect in zip(indexes, placed):
            rects[index] = rect.moved(x, top)
        x += width + BLOCK_GAP
    return rects, x - BLOCK_GAP, tallest


def auto_layout(items, settings=None, u_height=1):
    """
    Positions for a faceplate. `items` are objects with kind, name, type,
    shape and bay (ports.PortInfo); module bays have kind 'modulebay'.
    Returns a list with a Rect (faceplate units) or None for each item.
    """
    settings = settings or Settings()
    height = face_height(u_height)
    max_width = FACE_WIDTH - 2 * (EAR_WIDTH + EDGE)
    max_height = height - 2 * MARGIN_Y

    bay_names = {item.name for item in items if item.kind == 'modulebay'}
    plain = [i for i, item in enumerate(items) if item.kind != 'modulebay' and item.bay not in bay_names]
    bays = [i for i, item in enumerate(items) if item.kind == 'modulebay']

    # Ports outside module bays, as blocks.
    rects, width, tallest = _layout_blocks([items[i] for i in plain], settings, max_width, max_height)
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
