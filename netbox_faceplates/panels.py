"""
A small preview of the front faceplate on the device's own page, right under its
Management panel, for devices that have a faceplate.

NetBox 4.7 builds the device page from a layout of panels (DeviceView.layout).
Plugin content normally lands at the bottom of a column, below the tall rack
elevation; to sit next to Management the panel is inserted into the layout
once, at startup. If NetBox changes that layout, nothing is inserted and the
page stays as NetBox draws it.
"""
import logging

from django.urls import reverse
from django.utils.safestring import mark_safe
from django.utils.translation import gettext_lazy as _

from netbox.ui.panels import Panel

logger = logging.getLogger(__name__)


class FaceplatePreviewPanel(Panel):
    template_name = 'netbox_faceplates/inc/preview_panel.html'
    title = _('Faceplate')

    def get_context(self, context):
        from . import layouts, render

        ctx = super().get_context(context)
        device = ctx['object']
        request = context.get('request')
        user = getattr(request, 'user', None)
        faces, cards = [], []
        try:
            # The front only: the preview is a quick look, the tab has both sides.
            # With hover cards (and Connect cable), like the tab.
            if 'front' in layouts.faces_with_faceplate(device):
                drawing = layouts.build_face('front', device=device, user=user, details=True)
                faces.append(mark_safe(render.render(drawing, interactive=True)))
                cards.append([item.card() for item, _rect in drawing.placed])
        except Exception:  # a preview must never break the device page
            logger.exception('Faceplate preview failed for device %s', device.pk)
        ctx['faces'] = faces
        ctx['cards'] = cards
        ctx['tab_url'] = reverse('dcim:device_faceplate', args=[device.pk])
        ctx['cable'] = {'add_url': reverse('dcim:cable_add'), 'return_url': request.path} \
            if user is not None and user.has_perm('dcim.add_cable') else None
        return ctx

    def should_render(self, context):
        return bool(context['faces'])


def add_to_device_page():
    """Insert the preview under the Management panel of the device page. Idempotent."""
    from dcim.ui.panels import DeviceManagementPanel
    from dcim.views import DeviceView

    try:
        column = DeviceView.layout.rows[0].columns[1]
        panels = list(column.panels)
        if any(isinstance(p, FaceplatePreviewPanel) for p in panels):
            return
        index = next(i for i, p in enumerate(panels) if isinstance(p, DeviceManagementPanel))
    except (AttributeError, IndexError, StopIteration):
        logger.warning('Device page layout not as expected; faceplate preview not added.')
        return
    panels.insert(index + 1, FaceplatePreviewPanel())
    column.panels = tuple(panels)
