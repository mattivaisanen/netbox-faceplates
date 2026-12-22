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

If NetBox changes these methods, nothing is wrapped and a warning is logged:
elevations then look as NetBox draws them.
"""
import logging

from django.urls import reverse

logger = logging.getLogger(__name__)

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

    from dcim.models import Device

    from .layouts import faceplate_faces

    devices = Device.objects.filter(rack=svg.rack, position__isnull=False).select_related('device_type', 'role')
    result = faceplate_faces(devices)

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

    try:
        from dcim.svg.racks import RackElevationSVG

        original_front = RackElevationSVG.draw_device_front
        original_rear = RackElevationSVG.draw_device_rear
        RackElevationSVG._draw_device  # called below
    except (ImportError, AttributeError):
        logger.warning('This version of NetBox draws rack elevations differently, so faceplates are not '
                       'shown in them.')
        return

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
