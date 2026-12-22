"""
Text that assets/faceplate.js and assets/editor.js show, translated by Django.

The scripts look each English text up with t() and fall back to the
English text for anything missing, so a text added to a script must also
be added here. {name} parts are filled in by the script. Pages pass the
translations in the "nbf-strings" element.
"""
from django.utils.translation import gettext, gettext_noop

TEXTS = (
    # Hover card
    gettext_noop('Connected'),
    gettext_noop('Planned cable'),
    gettext_noop('Not connected'),
    gettext_noop('Disabled'),
    gettext_noop('Module installed'),
    gettext_noop('Empty'),
    gettext_noop('Trace'),
    gettext_noop('Open'),
    gettext_noop('Close'),
    gettext_noop('Reset zoom'),
    gettext_noop('Connect cable'),
    gettext_noop('via cable'),
    gettext_noop('Connect {count} ports'),
    # Editor
    gettext_noop('{placed} of {total} placed'),
    gettext_noop('All ports are placed.'),
    gettext_noop('Placing {name}: click or drag on the picture.'),
    gettext_noop('The layout could not be saved: {error}'),
    gettext_noop('Select at least two ports first, for example with "Select all of type".'),
    gettext_noop('Drag to change the space between columns'),
    gettext_noop('Drag to change the space between rows'),
    gettext_noop('{count} ports'),
    gettext_noop('{count} × {type} selected'),
    gettext_noop('{count} ports selected'),
    gettext_noop('Drag the block to put port 1 in the correct position on the picture. Then drag the right '
                 'and bottom edges until the last port is in the correct position.'),
    gettext_noop('Click "Place as Block" to place the selected ports together.'),
    gettext_noop('To select all ports of one type, use "Select all of type". To place one port, click it in '
                 'the list and then click its position on the picture.'),
    gettext_noop('The automatic layout replaces all current port positions.'),
    gettext_noop('Replace Port Positions'),
    gettext_noop('Cancel'),
    gettext_noop('No ports selected'),
)


def strings():
    """{English: translation} for the active language."""
    return {text: gettext(text) for text in TEXTS}
