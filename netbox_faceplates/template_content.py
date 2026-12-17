"""
The faceplate at the top of a device's component tabs (Interfaces, Front
ports, Rear ports, Console and Power), above the filters, so ports can be
seen and cabled where they are listed.

NetBox has no hook inside those tabs, but every device page renders plugin
"alerts" right above its content, the component tabs included. The card is
added there, only on those tabs, through NetBox's normal
PluginTemplateExtension: nothing in NetBox is patched.
"""
import logging

from netbox.plugins import PluginTemplateExtension

logger = logging.getLogger(__name__)

# Component tab (URL name) -> the port kind it lists.
TAB_KINDS = {
    'device_interfaces': 'interface',
    'device_frontports': 'frontport',
    'device_rearports': 'rearport',
    'device_consoleports': 'consoleport',
    'device_consoleserverports': 'consoleserverport',
    'device_powerports': 'powerport',
    'device_poweroutlets': 'poweroutlet',
}


class ComponentTabFaceplate(PluginTemplateExtension):
    models = ['dcim.device']

    def alerts(self):
        from . import NetBoxFaceplatesConfig, layouts
        from .views import device_card_context

        request = self.context.get('request')
        match = getattr(request, 'resolver_match', None)
        kind = TAB_KINDS.get(match.url_name if match else None)
        if not kind or not NetBoxFaceplatesConfig.settings('component_tab_faceplates'):
            return ''
        device = self.context['object']
        try:
            # The side these ports are usually on (plugin defaults), when that side has a faceplate.
            face = 'front' if kind in NetBoxFaceplatesConfig.settings('front_port_kinds') else 'rear'
            if face not in layouts.faces_with_faceplate(device):
                return ''
            return self.render('netbox_faceplates/inc/component_faceplate.html',
                               device_card_context(request, device, [face]))
        except Exception:  # a faceplate must never break NetBox's own tab
            logger.exception('Faceplate on component tab failed for device %s', device.pk)
            return ''


template_extensions = [ComponentTabFaceplate]
