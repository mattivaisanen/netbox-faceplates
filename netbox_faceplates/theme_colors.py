"""
NetBox's own colours for faceplates that are separate files.

A page's colour variables don't reach an SVG shown as a picture (in a rack
elevation), so the ones it uses are read from NetBox's stylesheet and written
into it. The plugin keeps no colours of its own.
"""
import logging
import re
from functools import cache

from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import staticfiles_storage

logger = logging.getLogger(__name__)

VARIABLE = re.compile(r'var\(--tblr-([a-z0-9-]+)\)')


@cache
def _stylesheet():
    # Read once per process: the file only changes when NetBox is upgraded and restarted.
    path = finders.find('netbox.css') or staticfiles_storage.path('netbox.css')
    with open(path, encoding='utf-8') as file:
        return file.read()


@cache
def value(name):
    """
    The light theme's value of --tblr-<name> (its first definition), with
    variables inside it worked out. currentColor when NetBox has no such variable.
    """
    match = re.search(rf'--tblr-{re.escape(name)}: *([^;}}]+)', _stylesheet())
    if match is None:
        return 'currentColor'
    return VARIABLE.sub(lambda inner: value(inner[1]), match[1].strip())


def embed(svg):
    """The SVG text with the value of every --tblr-* variable it uses written into it."""
    try:
        rules = ' '.join(f'--tblr-{name}: {value(name)};' for name in sorted(set(VARIABLE.findall(svg))))
    except Exception as e:  # a missing stylesheet must not break the rack elevation
        logger.warning('The stylesheet of NetBox could not be read, so faceplates in rack elevations have no '
                       'colors: %s', e)
        return svg
    return svg.replace('<defs', f'<style>:root {{ {rules} }}</style><defs', 1)
