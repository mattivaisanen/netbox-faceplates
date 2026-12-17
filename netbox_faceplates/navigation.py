from django.urls import reverse_lazy
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

from netbox.plugins import PluginMenuButton, PluginMenuItem

# Entries under the Plugins menu. Layouts are mostly opened from a device or
# device type's Faceplate tab; these list them all, and the templates alone.
layouts = PluginMenuItem(
    link='plugins:netbox_faceplates:faceplatelayout_list',
    link_text=_('Faceplate layouts'),
    permissions=['netbox_faceplates.view_faceplatelayout'],
    buttons=(
        PluginMenuButton(
            link='plugins:netbox_faceplates:faceplatelayout_add',
            title=_('Add'),
            icon_class='mdi mdi-plus-thick',
            permissions=['netbox_faceplates.add_faceplatelayout'],
        ),
    ),
)

# The same list, filtered to templates (layouts that belong to no device type).
templates = PluginMenuItem(
    link='plugins:netbox_faceplates:faceplatelayout_list',
    link_text=_('Faceplate templates'),
    permissions=['netbox_faceplates.view_faceplatelayout'],
)
templates.url = format_lazy('{}?is_template=true', reverse_lazy('plugins:netbox_faceplates:faceplatelayout_list'))

menu_items = (layouts, templates)
