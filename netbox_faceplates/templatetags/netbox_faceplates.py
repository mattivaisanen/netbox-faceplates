import os

from django import template
from django.urls import reverse

from .. import NetBoxFaceplatesConfig
from ..asset_view import FOLDER

register = template.Library()


@register.simple_tag
def faceplate_asset(name):
    """
    Address of one of the plugin's assets, with the plugin version and the
    file's modification time added so browsers pick up a changed file.
    """
    changed = int(os.path.getmtime(os.path.join(FOLDER, name)))
    return f"{reverse('plugins:netbox_faceplates:asset', args=[name])}?v={NetBoxFaceplatesConfig.version}.{changed}"


@register.simple_tag
def faceplate_strings():
    """The scripts' text in the active language (see strings.py)."""
    from ..strings import strings

    return strings()
