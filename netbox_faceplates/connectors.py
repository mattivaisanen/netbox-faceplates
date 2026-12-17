"""
Connector shapes and colours, picked from NetBox's port and interface types.

Each port is drawn as a small flat picture of its connector (RJ45 jack, LC
adapter, SFP cage, ...). This module decides which picture and its size;
render.py draws it. Sizes are in faceplate units: a faceplate is 1000 units
wide (19 inches) and 92 units tall per rack unit.
"""
from dataclasses import dataclass

# Faceplate size. 1000 x 92 is the 19-inch by 1U aspect ratio (482.6 mm by 44.45 mm).
FACE_WIDTH = 1000
UNIT_HEIGHT = 92
# The rack ears on both sides; ports are never placed over them.
EAR_WIDTH = 44

# Size of one LC port in an adapter lying down (render.py picks this look for
# LC areas taller than wide).
SIDE_LC = (17, 19)

# Status colours, shared by every shape (see render.py).
PLUG_CONNECTED = '#5ee07a'
PLUG_CONNECTED_EDGE = '#1d6b35'
PLUG_PLANNED = '#f59f00'
PLUG_PLANNED_EDGE = '#8a5a00'
OPENING = '#08090b'
DISABLED_STRIKE = '#ff4d4d'

# Fibre adapter body colours by polish: APC green, UPC blue, anything else grey.
APC = '#1f9d55'
UPC = '#2557b8'
OTHER = '#7d8590'


@dataclass(frozen=True)
class Shape:
    key: str
    # Size of one port, and the space to its neighbours in an auto layout.
    width: float
    height: float
    gap_x: float = 4
    gap_y: float = 8


SHAPES = {
    'rj45': Shape('rj45', 22, 18),
    'sfp': Shape('sfp', 30, 18),
    'qsfp': Shape('qsfp', 40, 22),
    # One half of a duplex LC adapter: two stacked ports read as one adapter.
    'lc': Shape('lc', 22, 19, gap_x=14, gap_y=0),
    # The same port in an adapter lying down, its pair beside it (dense panels).
    'lc-side': Shape('lc-side', 17, 19, gap_x=0, gap_y=8),
    'sc': Shape('sc', 24, 26, 6, 6),
    'mpo': Shape('mpo', 60, 24, 12, 10),
    'inlet': Shape('inlet', 56, 44, 16, 8),
    'outlet': Shape('outlet', 56, 44, 16, 8),
    'generic': Shape('generic', 22, 18),
}


def shape_for(kind, port_type):
    """The Shape key for a port of this kind and NetBox type."""
    port_type = (port_type or '').lower()
    if kind == 'interface':
        if 'qsfp' in port_type or 'osfp' in port_type or 'cfp' in port_type:
            return 'qsfp'
        if 'sfp' in port_type or 'xfp' in port_type or 'gbic' in port_type or '-x-' in port_type:
            return 'sfp'
        if 'base-t' in port_type or port_type.endswith('-t'):
            return 'rj45'
        return 'generic'
    if kind in ('frontport', 'rearport'):
        if port_type.startswith('lc') or port_type.startswith('lsh') or port_type == 'mtrj':
            return 'lc'
        if port_type.startswith('sc') or port_type in ('st', 'fc'):
            return 'sc'
        if port_type.startswith('mpo') or port_type.startswith('mtp'):
            return 'mpo'
        if port_type[:2] in ('8p', '6p', '4p') or port_type in ('110-punch', 'gg45', 'tera-4p'):
            return 'rj45'
        return 'generic'
    if kind in ('consoleport', 'consoleserverport'):
        return 'rj45' if port_type == 'rj-45' else 'generic'
    if kind == 'powerport':
        return 'inlet'
    if kind == 'poweroutlet':
        return 'outlet'
    return 'generic'


def body_colour(port_type):
    """Adapter body colour: green for APC polish, blue for UPC, grey otherwise."""
    port_type = (port_type or '').lower()
    if 'apc' in port_type:
        return APC
    if 'upc' in port_type:
        return UPC
    return OTHER
