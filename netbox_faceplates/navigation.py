from django.utils.translation import gettext_lazy as _

from netbox.plugins import PluginMenuButton, PluginMenuItem

# One entry under the Plugins menu. Layouts are mostly opened from a device
# or device type's Faceplate tab; this lists them all.
menu_items = (
    PluginMenuItem(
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
    ),
)
