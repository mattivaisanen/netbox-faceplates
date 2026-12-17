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
        "Draw each device's front and rear faceplate with live port status, a trace button per port, "
        'and the faceplate shown in rack elevations.'
    )
    version = '0.1.0'
    author = 'Matti'
    base_url = 'faceplates'
    # Only NetBox 4.7 is tested.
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
        # In elevations, a device with no layout of its own (or of its type)
        # gets an auto faceplate only when its type has no picture for that
        # face. False: only devices with a saved layout get a faceplate.
        'elevation_auto_without_image': True,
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
        from . import signals  # noqa: F401  (connects the receivers)
        from .elevation import patch_rack_elevation_svg

        if self.settings('elevation_faceplates'):
            patch_rack_elevation_svg()
        if self.settings('device_page_preview'):
            from .panels import add_to_device_page

            add_to_device_page()

    @classmethod
    def settings(cls, key):
        """One plugin setting, from PLUGINS_CONFIG or the default above."""
        from django.conf import settings

        return settings.PLUGINS_CONFIG.get(cls.name, {}).get(key, cls.default_settings[key])


config = NetBoxFaceplatesConfig
