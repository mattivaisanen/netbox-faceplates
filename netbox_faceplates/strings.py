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
    gettext_noop('Saving failed: {error}'),
    gettext_noop('Select two or more ports first, e.g. with Select type.'),
    gettext_noop('Drag to spread the columns'),
    gettext_noop('Drag to spread the rows'),
    gettext_noop('{count} ports'),
    gettext_noop('{count} × {type} selected'),
    gettext_noop('{count} ports selected'),
    gettext_noop('Drag the block so port 1 sits on the picture, then drag the right and bottom edges until the last port lines up.'),
    gettext_noop('Place as Block lays the selected ports out together.'),
    gettext_noop('Select type picks all ports of one kind; or click a port in the list, then click on the picture.'),
    gettext_noop('All placements are replaced with the auto layout.'),
    gettext_noop('Replace Placements'),
    gettext_noop('Cancel'),
    gettext_noop('Nothing selected'),
)


def strings():
    """{English: translation} for the active language."""
    return {text: gettext(text) for text in TEXTS}
