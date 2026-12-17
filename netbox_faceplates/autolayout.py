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
3. With no row count set, each block takes as few rows as let everything
   fit across the faceplate. LC adapters always come in stacked pairs.
4. Module bays become plates; an installed module's ports are laid out the
   same way inside their bay.
5. Blocks are packed left to right, centred, and scaled down if they would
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


def face_height(u_height):
    """Faceplate height in units for a device of this many rack units (0U counts as 1U)."""
    return UNIT_HEIGHT * max(float(u_height or 0), 1)


def _block_size(shape, n, rows, settings):
    """(width, height, columns per group) of a block of n ports in this many rows."""
    cols = math.ceil(n / rows)
    pitch_x = shape.width + shape.gap_x
    group = settings.group_size
    if group and group < n:
        per_group = max(1, round(group / rows)) if settings.flow == 'vertical' else group
        gaps = (cols - 1) // per_group
    else:
        per_group, gaps = cols, 0
    width = cols * pitch_x - shape.gap_x + gaps * GROUP_GAP
    height = rows * (shape.height + shape.gap_y) - shape.gap_y
    return width, height, per_group


def _place_block(shape, n, rows, settings):
    """Rects (relative to the block's top left) for n ports, and the block size."""
    width, height, per_group = _block_size(shape, n, rows, settings)
    cols = math.ceil(n / rows)
    rects = []
    for i in range(n):
        if settings.flow == 'vertical':
            col, row = divmod(i, rows)
        else:
            row, col = divmod(i, cols)
        if settings.numbering_start == 'bottom':
            row = rows - 1 - row
        gaps = col // per_group if per_group else 0
        x = col * (shape.width + shape.gap_x) + gaps * GROUP_GAP
        y = row * (shape.height + shape.gap_y)
        rects.append(Rect(x, y, shape.width, shape.height))
    return rects, width, height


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

    def rows_for(shape, step):
        max_rows = max(1, int((max_height + shape.gap_y) // (shape.height + shape.gap_y)))
        if settings.rows:
            return min(settings.rows, max_rows)
        base = 2 if shape.key == 'lc' and max_rows >= 2 else 1  # LC adapters are duplex
        return min(max_rows, base * step)

    # Add rows to every block until they fit across, or no more rows fit.
    for step in range(1, 13):
        sizes = []
        for (kind, _type, shape_key), indexes in blocks:
            shape = SHAPES[shape_key]
            rows = rows_for(shape, step)
            width, height, _ = _block_size(shape, len(indexes), rows, settings)
            sizes.append((rows, width, height))
        total = sum(width for _, width, _ in sizes) + BLOCK_GAP * (len(blocks) - 1)
        if total <= max_width or settings.rows:
            break

    rects, x, tallest = {}, 0, max(height for _, _, height in sizes)
    for ((kind, _type, shape_key), indexes), (rows, width, height) in zip(blocks, sizes):
        placed, width, height = _place_block(SHAPES[shape_key], len(indexes), rows, settings)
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
