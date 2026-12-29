"""One pass through the pages: device tab, standalone SVG, rack elevation."""
from django.test import override_settings
from django.urls import reverse

from dcim.models import (
    Device,
    DeviceRole,
    DeviceType,
    FrontPortTemplate,
    Interface,
    Manufacturer,
    Rack,
    Site,
    VirtualChassis,
)
from utilities.testing import TestCase

from netbox_faceplates import layouts, theme_colors
from netbox_faceplates.layout_templates import apply_template, copy_layout
from netbox_faceplates.models import FaceplateLayout, PortPlacement


class FaceplatePagesTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        site = Site.objects.create(name='Site 1', slug='site-1')
        cls.rack = Rack.objects.create(name='Rack 1', site=site)
        manufacturer = Manufacturer.objects.create(name='Maker', slug='maker')
        device_type = DeviceType.objects.create(manufacturer=manufacturer, model='Panel', slug='panel')
        for i in range(1, 5):
            FrontPortTemplate.objects.create(device_type=device_type, name=f'P{i}', type='lc-apc')
        role = DeviceRole.objects.create(name='Role', slug='role')
        cls.device = Device.objects.create(
            name='panel-1', device_type=device_type, role=role, site=site, rack=cls.rack, position=1, face='front',
        )
        # Faceplates are opt-in: an auto layout with no settings turns the type on.
        FaceplateLayout.objects.create(device_type=device_type, face='front', mode='auto')

    @override_settings(EXEMPT_VIEW_PERMISSIONS=['*'])
    def test_tab_svg_and_elevation(self):
        response = self.client.get(reverse('dcim:device_faceplate', args=[self.device.pk]))
        self.assertHttpStatus(response, 200)
        self.assertContains(response, 'class="nbf-port"', count=4)

        svg_url = reverse('plugins:netbox_faceplates:device_faceplate_svg', args=[self.device.pk, 'front'])
        response = self.client.get(svg_url)
        self.assertHttpStatus(response, 200)
        self.assertEqual(response['Content-Type'], 'image/svg+xml')

        # An SVG shown as an image can't use the page's colours, so it carries NetBox's own.
        svg = response.content.decode()
        used = set(theme_colors.VARIABLE.findall(svg))
        self.assertIn('gray-800', used)
        for name in used:
            self.assertRegex(svg, rf'--tblr-{name}: #[0-9a-f]+;')

        # Unchanged: the browser's copy is still good.
        again = self.client.get(svg_url, headers={'If-None-Match': response['ETag']})
        self.assertHttpStatus(again, 304)

        # The panel's type has a layout, so the elevation shows its faceplate.
        response = self.client.get(reverse('dcim-api:rack-elevation', args=[self.rack.pk]) + '?render=svg')
        self.assertHttpStatus(response, 200)
        self.assertIn(svg_url, response.content.decode())

    def test_layout_list_has_only_buttons_that_lead_somewhere(self):
        self.user.is_superuser = True
        self.user.save()
        response = self.client.get(reverse('plugins:netbox_faceplates:faceplatelayout_list'))
        self.assertContains(response, reverse('plugins:netbox_faceplates:faceplatelayout_add'))
        self.assertContains(response, reverse('plugins:netbox_faceplates:faceplatelayout_bulk_delete'))
        self.assertNotContains(response, '="None"')

    def test_template_copied_into_device_type(self):
        self.add_permissions('netbox_faceplates.add_faceplatelayout')
        source = FaceplateLayout.objects.get(device_type=self.device.device_type, face='front')
        PortPlacement.objects.create(layout=source, kind='frontport', name='P1', x=0.1, y=0.1, width=0.05, height=0.2)
        template = copy_layout(source, self.user, name='4 LC', reference_type=self.device.device_type)
        maker = self.device.device_type.manufacturer
        other = DeviceType.objects.create(manufacturer=maker, model='Other', slug='other')
        layout = apply_template(template, other, self.user)
        self.assertEqual(layout.device_type, other)
        self.assertEqual(list(layout.placements.values_list('name', flat=True)), ['P1'])

    def test_stack_member_uses_the_layout_of_member_1(self):
        maker = self.device.device_type.manufacturer
        switch = DeviceType.objects.create(manufacturer=maker, model='Switch', slug='switch')
        layout = FaceplateLayout.objects.create(device_type=switch, face='front', mode='manual')
        for i in (1, 2):
            PortPlacement.objects.create(
                layout=layout, kind='interface', name=f'Eth1/0/{i}', x=i / 10, y=0.1, width=0.05, height=0.2,
            )
        stack = VirtualChassis.objects.create(name='Stack 1')

        def placed(name, **stacking):
            device = Device.objects.create(
                name=name, device_type=switch, role=self.device.role, site=self.device.site, **stacking,
            )
            for i in (1, 2):
                Interface.objects.create(device=device, name=f'Eth2/0/{i}', type='1000base-t')
            face = layouts.build_face('front', device=device, user=self.user)
            self.assertEqual(len(face.placed) + len(face.unplaced) + len(face.hidden), 2)
            return {item.name: round(rect.x / layouts.FACE_WIDTH, 3) for item, rect in face.placed}

        self.user.is_superuser = True
        self.assertEqual(placed('member-2', virtual_chassis=stack, vc_position=2), {'Eth2/0/1': 0.1, 'Eth2/0/2': 0.2})
        # Exact names only: outside a stack, and when the number is not the member's position.
        self.assertEqual(placed('alone'), {})
        self.assertEqual(placed('member-3', virtual_chassis=stack, vc_position=3), {})
