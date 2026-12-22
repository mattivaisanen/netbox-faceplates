"""
Reads the plugin's settings from PLUGINS_CONFIG and warns about wrong values.

A wrong value never stops NetBox: `manage.py` commands such as migrate show a
warning, and the plugin uses the setting's default instead.
"""
from django.core.checks import Warning, register

from netbox.plugins.utils import get_plugin_config

from .choices import PortKindChoices

PLUGIN = 'netbox_faceplates'


def _is_bool(value):
    return isinstance(value, bool)


def _is_port_kinds(value):
    return isinstance(value, (list, tuple)) and all(kind in PortKindChoices.values() for kind in value)


def _is_slugs(value):
    return isinstance(value, (list, tuple, set)) and all(isinstance(slug, str) for slug in value)


def _is_size(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


_PORT_KINDS = (_is_port_kinds, 'must be a list of port types: ' + ', '.join(PortKindChoices.values()))
_BOOL = (_is_bool, 'must be True or False')

# setting -> (test, what a right value looks like)
RULES = {
    'front_port_kinds': _PORT_KINDS,
    'rear_port_kinds': _PORT_KINDS,
    'elevation_faceplates': _BOOL,
    'auto_device_roles': (_is_slugs, 'must be a list of device role slugs'),
    'device_page_preview': _BOOL,
    'component_tab_faceplates': _BOOL,
    'max_image_size_mb': (_is_size, 'must be a number above 0'),
}


def get_setting(name):
    """One plugin setting. A wrong value gives the default."""
    from . import NetBoxFaceplatesConfig

    value = get_plugin_config(PLUGIN, name)
    is_valid, _expected = RULES[name]
    return value if is_valid(value) else NetBoxFaceplatesConfig.default_settings[name]


@register()
def check_settings(app_configs, **kwargs):
    """Runs with manage.py commands such as migrate. No database queries."""
    return [
        Warning(f'{PLUGIN}: {name} {expected}. The default value is used.', id=f'{PLUGIN}.W{number:03}')
        for number, (name, (is_valid, expected)) in enumerate(RULES.items(), start=1)
        if not is_valid(get_plugin_config(PLUGIN, name))
    ]
