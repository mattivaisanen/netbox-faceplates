"""One pass through the pages: device tab, standalone SVG, rack elevation."""
from django.test import override_settings
from django.urls import reverse

from dcim.models import Device, DeviceRole, DeviceType, FrontPortTemplate, Manufacturer, Rack, Site
from utilities.testing import TestCase

from netbox_faceplates.models import FaceplateLayout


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

        # The panel's type has a layout, so the elevation shows its faceplate.
        response = self.client.get(reverse('dcim-api:rack-elevation', args=[self.rack.pk]) + '?render=svg')
        self.assertHttpStatus(response, 200)
        self.assertIn(svg_url, response.content.decode())
