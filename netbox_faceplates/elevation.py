"""
Shows faceplates in rack elevations, in place of device pictures.

NetBox draws an elevation with dcim.svg.racks.RackElevationSVG. Its
draw_device_front() and draw_device_rear() look up the device type's
picture and hand it to _draw_device(), which puts it inside the device's
link as an <image>. This module wraps those two methods: when a device has
a faceplate for that face, the "picture" handed on is the faceplate's own
SVG address (/plugins/faceplates/devices/<pk>/<face>.svg), so it lands
exactly where the picture would, link and label included.

_draw_device itself is not replaced and is still called through self, so
other plugins that wrap it (netbox-change-approval draws its pending
outline there) keep working, in either PLUGINS order. Whatever method is
on the class when this runs is called for devices without a faceplate.
"""
from django.db.models import Q
from django.urls import reverse

_patched = False


class _FaceplateImage:
    """Stands in for an ImageFieldFile: _draw_device only reads .url."""

    def __init__(self, url):
        self.url = url


def _faceplate_devices(svg):
    """
    {(device pk, face)} that get a faceplate in this elevation. Worked out
    once per elevation (a few queries for the whole rack), not per device.
    """
    cached = getattr(svg, '_nbf_devices', None)
    if cached is not None:
        return cached

    from dcim.constants import NONCONNECTABLE_IFACE_TYPES
    from dcim.models import Device, ModuleBay

    from . import NetBoxFaceplatesConfig
    from .layouts import default_kinds
    from .models import FaceplateLayout
    from .ports import PORT_MODELS

    devices = {
        d.pk: d for d in Device.objects.filter(rack=svg.rack, position__isnull=False).select_related('device_type')
    }
    type_ids = {d.device_type_id for d in devices.values()}
    result = set()

    # Devices (or their types) with a saved layout for a face.
    type_faces = set()
    for device_id, type_id, face in FaceplateLayout.objects.filter(
        Q(device__in=list(devices)) | Q(device_type__in=type_ids)
    ).values_list('device_id', 'device_type_id', 'face'):
        if device_id:
            result.add((device_id, face))
        else:
            type_faces.add((type_id, face))
    for device in devices.values():
        for face in ('front', 'rear'):
            if (device.device_type_id, face) in type_faces:
                result.add((device.pk, face))

    # Devices with ports on a face but no picture for it get an auto faceplate.
    if NetBoxFaceplatesConfig.settings('elevation_auto_without_image'):
        for face in ('front', 'rear'):
            with_ports = set()
            for kind in default_kinds(face):
                model = ModuleBay if kind == 'modulebay' else PORT_MODELS[kind][0]
                queryset = model.objects.filter(device__in=list(devices))
                if kind == 'interface':
                    queryset = queryset.exclude(type__in=NONCONNECTABLE_IFACE_TYPES)
                with_ports.update(queryset.values_list('device_id', flat=True).distinct())
            for pk in with_ports:
                device_type = devices[pk].device_type
                if not (device_type.front_image if face == 'front' else device_type.rear_image):
                    result.add((pk, face))

    svg._nbf_devices = result
    return result


def _faceplate_image(svg, device, face):
    """The stand-in picture for a device's faceplate, or None to draw the device as NetBox would."""
    if not svg.include_images or device.pk is None:
        return None
    if (device.pk, face) not in _faceplate_devices(svg):
        return None
    return _FaceplateImage(reverse('plugins:netbox_faceplates:device_faceplate_svg', args=[device.pk, face]))


def patch_rack_elevation_svg():
    """Idempotent: wraps draw_device_front/draw_device_rear once."""
    global _patched
    if _patched:
        return

    from dcim.svg.racks import RackElevationSVG

    original_front = RackElevationSVG.draw_device_front
    original_rear = RackElevationSVG.draw_device_rear

    def draw_device_front(self, device, coords, size):
        image = _faceplate_image(self, device, 'front')
        if image is None:
            return original_front(self, device, coords, size)
        # The same call NetBox makes, with the faceplate as the picture.
        return self._draw_device(device, coords, size, color=device.role.color, image=image)

    def draw_device_rear(self, device, coords, size):
        image = _faceplate_image(self, device, 'rear')
        if image is None:
            return original_rear(self, device, coords, size)
        return self._draw_device(device, coords, size, image=image)

    RackElevationSVG.draw_device_front = draw_device_front
    RackElevationSVG.draw_device_rear = draw_device_rear
    _patched = True
