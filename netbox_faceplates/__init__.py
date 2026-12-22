"""
NetBox plugin that draws each device's front and rear faceplate with live
port status: which ports are cabled, what they connect to, and a Trace
button per port. The same faceplate replaces the device picture in rack
elevations. See README.md and docs/.
"""
from netbox.plugins import PluginConfig


class NetBoxFaceplatesConfig(PluginConfig):
    name = 'netbox_faceplates'
    verbose_name = 'Faceplates'
    description = (
        'Show the front and rear faceplates of each device, with live port status and a trace button for '
        'each port. Faceplates are also shown in rack elevations.'
    )
    version = '0.2.0'
    author = 'Matti'
    base_url = 'faceplates'
    min_version = '4.7.0'

    default_settings = {
        # Which port kinds an auto layout draws on each face, unless the
        # layout itself picks others. Kinds: interface, frontport, rearport,
        # consoleport, consoleserverport, powerport, poweroutlet, modulebay.
        'front_port_kinds': ['interface', 'frontport', 'consoleport', 'consoleserverport', 'modulebay'],
        'rear_port_kinds': ['rearport', 'powerport', 'poweroutlet'],
        # Draw faceplates in rack elevations instead of device pictures.
        # False leaves rack elevations exactly as NetBox draws them.
        'elevation_faceplates': True,
        # Device roles (slugs) whose devices get an auto faceplate without a
        # saved layout. Faceplates are opt-in: other devices only get one when
        # they or their device type have a layout.
        'auto_device_roles': [],
        # A small front faceplate preview on the device page, under Management,
        # for devices that have a faceplate (same rule as in elevations).
        'device_page_preview': True,
        # The faceplate above the list on the device's Interfaces, Front ports,
        # Rear ports, Console and Power tabs (the side those ports are on).
        'component_tab_faceplates': True,
        # Largest picture accepted for a manual layout, in megabytes.
        'max_image_size_mb': 5,
    }

    menu_items = 'navigation.menu_items'
    template_extensions = 'template_content.template_extensions'

    def ready(self):
        super().ready()
        # Importing connects the signal receivers and registers the settings check.
        from . import signals  # noqa: F401
        from .elevation import patch_rack_elevation_svg
        from .settings import get_setting

        if get_setting('elevation_faceplates'):
            patch_rack_elevation_svg()
        if get_setting('device_page_preview'):
            from .panels import add_to_device_page

            add_to_device_page()


config = NetBoxFaceplatesConfig
