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
        from . import layouts
        from .settings import get_setting
        from .views import device_card_context

        request = self.context.get('request')
        match = getattr(request, 'resolver_match', None)
        kind = TAB_KINDS.get(match.url_name if match else None)
        if not kind or not get_setting('component_tab_faceplates'):
            return ''
        device = self.context['object']
        try:
            # The side these ports are usually on (plugin defaults), when that side has a faceplate.
            face = 'front' if kind in get_setting('front_port_kinds') else 'rear'
            # A virtual chassis lists every member's interfaces here, so show every member's faceplate.
            members = None
            if kind == 'interface' and device.virtual_chassis_id:
                members = device.virtual_chassis.members.restrict(request.user, 'view')
                members = list(members.order_by('vc_position', 'name'))
                if not any(face in layouts.faces_with_faceplate(m) for m in members):
                    return ''
            elif face not in layouts.faces_with_faceplate(device):
                return ''
            context = device_card_context(request, device, [face], members=members)
            context['compact'] = True  # just the faceplate: no layout menu, no "not placed" list
            return self.render('netbox_faceplates/inc/component_faceplate.html', context)
        except Exception:  # a faceplate must never break NetBox's own tab
            logger.exception('Could not show the faceplate on a component tab of device %s', device.pk)
            return ''


template_extensions = [ComponentTabFaceplate]
