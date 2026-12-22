"""What a user with limited permissions sees and may do, and how the queries grow."""
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from core.models import ObjectChange
from dcim.models import (
    Cable,
    Device,
    DeviceRole,
    DeviceType,
    FrontPort,
    Interface,
    Manufacturer,
    PortMapping,
    RearPort,
    Site,
)
from users.models import ObjectPermission
from utilities.permissions import resolve_permission_type
from utilities.testing import APITestCase, TestCase

from netbox_faceplates import layouts
from netbox_faceplates.models import FaceplateLayout, PortPlacement


def grant(user, constraints, *names):
    """Permissions such as 'dcim.view_device', limited to the objects matching the constraints."""
    for name in names:
        object_type, action = resolve_permission_type(name)
        permission = ObjectPermission.objects.create(name=name, actions=[action], constraints=constraints)
        permission.users.add(user)
        permission.object_types.add(object_type)


def make_device(name, layout_mode='auto'):
    """A device of its own type, with a front layout."""
    maker, _ = Manufacturer.objects.get_or_create(name='Maker', slug='maker')
    role, _ = DeviceRole.objects.get_or_create(name='Role', slug='role')
    site, _ = Site.objects.get_or_create(name='Site', slug='site')
    device_type = DeviceType.objects.create(manufacturer=maker, model=name, slug=name)
    FaceplateLayout.objects.create(device_type=device_type, face='front', mode=layout_mode)
    return Device.objects.create(name=name, device_type=device_type, role=role, site=site)


class LimitedUserTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.device = make_device('switch-1')
        for name in ('visible', 'secret'):
            Interface.objects.create(device=cls.device, name=name, type='1000base-t')
        cls.tab = reverse('dcim:device_faceplate', args=[cls.device.pk])

    def test_ports_the_user_may_not_view_are_drawn_but_not_named(self):
        self.add_permissions('dcim.view_device')
        grant(self.user, {'name': 'visible'}, 'dcim.view_interface')
        response = self.client.get(self.tab)
        self.assertContains(response, 'visible')
        self.assertNotContains(response, 'secret')
        # The hidden port keeps its place, so the visible one stays where it is for everyone.
        face = layouts.build_face('front', device=self.device, user=self.user)
        self.assertEqual((len(face.placed), len(face.blanks)), (1, 1))

    def test_own_layout_needs_an_add_permission_that_covers_it(self):
        self.add_permissions('dcim.view_device')
        grant(self.user, {'face': 'rear'}, 'netbox_faceplates.add_faceplatelayout')
        for face, created in (('front', False), ('rear', True)):
            self.client.post(reverse('plugins:netbox_faceplates:device_override', args=[self.device.pk, face]))
            self.assertEqual(FaceplateLayout.objects.filter(device=self.device, face=face).exists(), created)

    def test_malformed_template_id_gives_a_message(self):
        self.add_permissions('dcim.view_devicetype', 'netbox_faceplates.add_faceplatelayout')
        url = reverse('plugins:netbox_faceplates:apply_template', args=[self.device.device_type_id, 'front'])
        self.assertRedirects(self.client.post(url, {'template': 'x'}), url)


class FaceplateQueriesTest(TestCase):
    def test_queries_do_not_grow_with_the_ports(self):
        # A user with limits on what they see, the slowest case.
        self.add_permissions('dcim.view_device', 'dcim.view_cable')
        grant(self.user, {'device__site__slug': 'site'}, 'dcim.view_frontport', 'dcim.view_interface')
        counts = []
        for ports in (2, 8):
            panel, switch = make_device(f'panel-{ports}'), make_device(f'far-{ports}')
            for i in range(ports):
                rear = RearPort.objects.create(device=panel, name=f'R{i}', type='lc-upc')
                front = FrontPort.objects.create(device=panel, name=f'F{i}', type='lc-upc')
                PortMapping.objects.create(front_port=front, rear_port=rear)
                interface = Interface.objects.create(device=switch, name=f'eth{i}', type='1000base-x-sfp')
                Cable(a_terminations=[interface], b_terminations=[front]).save()
            with CaptureQueriesContext(connection) as queries:
                face = layouts.build_face('front', device=panel, user=self.user)
            counts.append(len(queries))
            rows = {row['text'] for item, _rect in face.placed for row in item.rows}
            self.assertIn(f'far-{ports} › eth0', rows)
        # The first count may include lookups NetBox caches afterwards.
        self.assertLessEqual(counts[1], counts[0])


class PlacementsAPITest(APITestCase):
    def setUp(self):
        super().setUp()
        self.device = make_device('switch-1', layout_mode='manual')
        self.layout = FaceplateLayout.objects.create(device=self.device, face='front', mode='manual')
        for name in ('visible', 'secret'):
            Interface.objects.create(device=self.device, name=name, type='1000base-t')
            PortPlacement.objects.create(layout=self.layout, x=0, **self.area(name))
        self.url = reverse('plugins-api:netbox_faceplates-api:faceplatelayout-placements', args=[self.layout.pk])
        self.add_permissions('netbox_faceplates.view_faceplatelayout', 'netbox_faceplates.change_faceplatelayout')
        grant(self.user, {'name': 'visible'}, 'dcim.view_interface')

    @staticmethod
    def area(name):
        return {'kind': 'interface', 'name': name, 'y': 0, 'width': 0.1, 'height': 0.1}

    def put(self, data):
        return self.client.put(self.url, data, format='json', **self.header)

    def test_save_keeps_hidden_ports_and_logs_positions(self):
        response = self.put({'placements': [{**self.area('visible'), 'x': 0.5}], 'blocks': [], 'keep_hidden': True})
        self.assertHttpStatus(response, 200)
        self.assertEqual(dict(self.layout.placements.values_list('name', 'x')), {'visible': 0.5, 'secret': 0})
        change = ObjectChange.objects.get(changed_object_id=self.layout.pk, action='update')
        for data, x in ((change.prechange_data, 0), (change.postchange_data, 0.5)):
            self.assertEqual({p['name']: p['x'] for p in data['port_placements']}, {'visible': x, 'secret': 0})

    def test_malformed_requests_change_nothing(self):
        area = {**self.area('visible'), 'x': 0.5}
        for data in (
            {'blocks': []},
            {'placements': [{**area, 'x': 'nan'}]},
            {'placements': [area], 'blocks': [{'keys': ['interface:visible'], 'x': 'nan'}]},
        ):
            with self.subTest(data):
                self.assertHttpStatus(self.put(data), 400)
        self.assertEqual(set(self.layout.placements.values_list('x', flat=True)), {0})
