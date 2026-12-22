import hashlib

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, HttpResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.cache import get_conditional_response
from django.utils.http import quote_etag
from django.utils.safestring import mark_safe
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.generic import View

from dcim.models import Device, DeviceType
from netbox.object_actions import AddObject, BulkDelete, BulkExport
from netbox.views import generic
from utilities.exceptions import PermissionsViolation
from utilities.views import ConditionalLoginRequiredMixin, ViewTab, register_model_view

from . import autolayout, connectors, filtersets, forms, layout_templates, layouts, render, tables, theme_colors
from .choices import FaceChoices, ModeChoices, PortKindChoices
from .connectors import FACE_WIDTH
from .models import FaceplateLayout
from .ports import CONNECTED, FREE, PLANNED

# Shapes drawn as fibre adapters, whose body colour shows the polish.
FIBRE_SHAPES = ('lc', 'sc', 'mpo')

CHANGE_PERM = 'netbox_faceplates.change_faceplatelayout'
ADD_PERM = 'netbox_faceplates.add_faceplatelayout'
DELETE_PERM = 'netbox_faceplates.delete_faceplatelayout'


def _face_context(face, request, owner_field, owner):
    """What the tab template needs for one face: the SVG, hover cards and layout links."""
    layout = face.layout
    add_url = None
    # A layout that belongs to this page's object can be edited here; otherwise offer to add one.
    own = layout is not None and getattr(layout, f'{owner_field}_id') == owner.pk
    if not own and request.user.has_perm(ADD_PERM):
        add_url = reverse('plugins:netbox_faceplates:faceplatelayout_add') + (
            f'?{owner_field}={owner.pk}&face={face.face}&return_url={request.path}'
        )
    legend = _legend(face)
    return {
        'face': face,
        'name': dict(FaceChoices.CHOICES)[face.face],
        'svg': mark_safe(render.render(face, interactive=True)),  # built by svgwrite, which escapes all text
        'cards': [item.card() for item, _rect in face.placed],
        'unplaced': face.unplaced,
        'legend': legend,
        'layout': layout,
        'own_layout': own,
        'add_url': add_url,
        'can_change': layout is not None and request.user.has_perm(CHANGE_PERM, layout),
        'editor_url': reverse('plugins:netbox_faceplates:faceplatelayout_editor', args=[layout.pk])
        if layout is not None and layout.mode == ModeChoices.MANUAL else None,
        # Device types can start from a template (copied into the type's own layout).
        'apply_template_url': reverse('plugins:netbox_faceplates:apply_template', args=[owner.pk, face.face])
        if owner_field == 'device_type' and request.user.has_perm(ADD_PERM) else None,
    }


def _legend(face):
    """
    Legend entries for one face: only what is drawn on it, port states with
    their counts, then the adapter colours present.
    """
    counts = {CONNECTED: 0, PLANNED: 0, FREE: 0}
    disabled = 0
    colours = set()
    for item, _rect in face.placed:
        if item.kind == PortKindChoices.MODULEBAY:
            continue
        counts[item.status] += 1
        disabled += item.disabled
        if item.shape in FIBRE_SHAPES:
            colours.add(item.body)
    entries = [
        ('nbf-swatch-connected', _('Connected'), counts[CONNECTED]),
        ('nbf-swatch-planned', _('Planned cable'), counts[PLANNED]),
        ('nbf-swatch-free', _('Not connected'), counts[FREE]),
        ('nbf-swatch-disabled', _('Disabled'), disabled),
    ]
    legend = [{'css': css, 'label': label, 'count': count} for css, label, count in entries if count]
    for colour, label in ((connectors.APC, _('APC')), (connectors.UPC, _('UPC'))):
        if colour in colours:
            legend.append({'css': '', 'colour': colour, 'label': label, 'count': None})
    return legend


class DeviceFaceplateTab(ViewTab):
    """The device's Faceplate tab, shown only for devices that have a faceplate (layouts.faceplate_faces)."""

    def render(self, instance):
        if not layouts.faces_with_faceplate(instance):
            return None
        return super().render(instance)


def device_card_context(request, device, faces, members=None):
    """
    Context of the faceplate card (inc/faceplate_card.html) for these faces of
    a device. With `members` (virtual chassis members), the card shows that
    face of every member that has one, one under the other, each with its name.
    """
    if members:
        faces = [
            dict(_face_context(layouts.build_face(face, device=m, user=request.user), request, 'device', m),
                 title=m.name or str(m))
            for m in members for face in faces if face in layouts.faces_with_faceplate(m)
        ]
    else:
        faces = [
            _face_context(layouts.build_face(face, device=device, user=request.user), request, 'device', device)
            for face in faces
        ]
    return {
        'stacked': bool(members),
        'faces': faces,
        'cards': [f['cards'] for f in faces],
        # The type's layouts can be copied into a device override.
        'can_override': request.user.has_perm(ADD_PERM),
        # "Connect cable" opens NetBox's own cable form for free ports.
        'cable': {'add_url': reverse('dcim:cable_add'), 'return_url': request.path}
        if request.user.has_perm('dcim.add_cable') else None,
    }


@register_model_view(Device, 'faceplate', path='faceplate')
class DeviceFaceplateView(generic.ObjectView):
    """The device's Faceplate tab: front and rear with live port status and hover cards."""
    queryset = Device.objects.select_related('device_type')
    template_name = 'netbox_faceplates/device_faceplate.html'
    tab = DeviceFaceplateTab(label=gettext_lazy('Faceplate'), weight=2200)

    def get_extra_context(self, request, instance):
        return device_card_context(request, instance, layouts.faces_with_faceplate(instance))


@register_model_view(DeviceType, 'faceplate', path='faceplate')
class DeviceTypeFaceplateView(generic.ObjectView):
    """The device type's Faceplate tab: a preview from its port templates, and its layouts."""
    queryset = DeviceType.objects.all()
    template_name = 'netbox_faceplates/devicetype_faceplate.html'
    tab = ViewTab(label=gettext_lazy('Faceplate'), weight=2200)

    def get_extra_context(self, request, instance):
        faces = [
            _face_context(layouts.build_face(face, device_type=instance, user=request.user), request,
                          'device_type', instance)
            for face in FaceChoices.values()
        ]
        return {'faces': faces, 'cards': [f['cards'] for f in faces]}


class DeviceOverrideView(ConditionalLoginRequiredMixin, View):
    """Copies the device type's layout for one face into a layout for this device only."""

    def post(self, request, pk, face):
        if face not in FaceChoices.values():
            raise Http404()
        device = get_object_or_404(Device.objects.restrict(request.user, 'view'), pk=pk)
        if not request.user.has_perm(ADD_PERM):
            raise PermissionDenied()
        if FaceplateLayout.objects.filter(device=device, face=face).exists():
            messages.info(request, _('This device already has its own layout for this face.'))
            return redirect(reverse('dcim:device_faceplate', args=[pk]))
        source = FaceplateLayout.objects.filter(device_type=device.device_type, face=face).first()
        try:
            if source is not None:
                layout = layout_templates.copy_layout(source, request.user, device=device)
            else:
                with transaction.atomic():
                    layout = FaceplateLayout(device=device, face=face)
                    layout.full_clean()
                    layout.save()
                    layout_templates.check_may_add(layout, request.user)
        except PermissionsViolation as e:
            messages.error(request, e.message)
            return redirect(reverse('dcim:device_faceplate', args=[pk]))
        messages.success(request, _('This device now has its own {face} layout.').format(face=face))
        if layout.mode == ModeChoices.MANUAL:
            return redirect(reverse('plugins:netbox_faceplates:faceplatelayout_editor', args=[layout.pk]))
        return redirect(reverse('plugins:netbox_faceplates:faceplatelayout_edit', args=[layout.pk]))


class FaceplateSVGView(ConditionalLoginRequiredMixin, View):
    """A device's faceplate as a standalone SVG file, drawn in rack elevations."""

    def get(self, request, pk, face):
        if face not in FaceChoices.values():
            raise Http404()
        device = get_object_or_404(Device.objects.restrict(request.user, 'view').select_related('device_type'), pk=pk)
        drawing = layouts.build_face(face, device=device, user=request.user, details=False)
        svg = theme_colors.embed(render.render(drawing, embed_picture=True))
        response = HttpResponse(svg, content_type='image/svg+xml')
        # Port status changes with every cable, so browsers must ask again each
        # time. The tag is made from the drawing itself: an unchanged faceplate
        # is answered with an empty "not modified".
        response['Cache-Control'] = 'private, no-cache'
        response['ETag'] = quote_etag(hashlib.sha256(response.content).hexdigest())
        return get_conditional_response(request, etag=response['ETag'], response=response)


#
# Templates
#

class SaveAsTemplateView(ConditionalLoginRequiredMixin, View):
    """Copies a layout into a new template, named by the user."""

    def post(self, request, pk):
        source = get_object_or_404(FaceplateLayout.objects.restrict(request.user, 'view'), pk=pk)
        if not request.user.has_perm(ADD_PERM):
            raise PermissionDenied()
        name = request.POST.get('name', '').strip()[:100]
        if not name:
            messages.error(request, _('Enter a name for the template.'))
            return redirect(source.get_absolute_url())
        try:
            template = layout_templates.copy_layout(
                source, request.user, name=name, reference_type=source.device_type_for_images)
        except PermissionsViolation as e:
            messages.error(request, e.message)
            return redirect(source.get_absolute_url())
        messages.success(request, _('The layout was saved as the template "{name}".').format(name=name))
        return redirect(template.get_absolute_url())


class ApplyTemplateView(ConditionalLoginRequiredMixin, View):
    """Picks a template for one face of a device type and copies it into the type's layout."""
    template_name = 'netbox_faceplates/apply_template.html'

    def _context(self, request, device_type, face):
        return {
            'object': device_type,
            'face': face,
            'face_name': dict(FaceChoices.CHOICES)[face],
            'templates': FaceplateLayout.objects.restrict(request.user, 'view').filter(
                device_type__isnull=True, device__isnull=True, face=face,
            ).select_related('reference_type').order_by('name'),
            'existing': FaceplateLayout.objects.filter(device_type=device_type, face=face).first(),
            'return_url': reverse('dcim:devicetype_faceplate', args=[device_type.pk]),
        }

    def _get_type(self, request, pk, face):
        if face not in FaceChoices.values():
            raise Http404()
        if not request.user.has_perm(ADD_PERM):
            raise PermissionDenied()
        return get_object_or_404(DeviceType.objects.restrict(request.user, 'view'), pk=pk)

    def get(self, request, pk, face):
        from django.shortcuts import render as render_page

        device_type = self._get_type(request, pk, face)
        return render_page(request, self.template_name, self._context(request, device_type, face))

    def post(self, request, pk, face):
        device_type = self._get_type(request, pk, face)
        context = self._context(request, device_type, face)
        form = forms.ApplyTemplateForm(request.POST, templates=context['templates'])
        if not form.is_valid():
            messages.error(request, _('Select a template from the list.'))
            return redirect(request.path)
        template = form.cleaned_data['template']
        if context['existing'] is not None and not request.user.has_perm(DELETE_PERM, context['existing']):
            raise PermissionDenied()
        try:
            layout = layout_templates.apply_template(template, device_type, request.user)
        except PermissionsViolation as e:
            messages.error(request, e.message)
            return redirect(context['return_url'])
        # How well it fits: ports of the type the template doesn't place are listed under the faceplate.
        drawing = layouts.build_face(face, device_type=device_type, layout=layout, user=request.user, details=False)
        placed = len([item for item, _rect in drawing.placed if item.kind != PortKindChoices.MODULEBAY])
        missing = len(drawing.unplaced)
        message = _('The template "{name}" was applied. Ports placed: '
                    '{placed}.').format(name=template.name, placed=placed)
        if missing:
            message += ' ' + _('Ports without a position: {count}. They are listed under the '
                               'faceplate.').format(count=missing)
        messages.success(request, message)
        return redirect(context['return_url'])


#
# Layouts
#

def _may_view_owner(layout, user):
    """Whether the user may view the device or device type whose ports and picture this layout shows."""
    owner = layout.device or layout.device_type_for_images
    return owner is None or type(owner).objects.restrict(user, 'view').filter(pk=owner.pk).exists()


@register_model_view(FaceplateLayout, 'list', path='', detail=False)
class FaceplateLayoutListView(generic.ObjectListView):
    queryset = FaceplateLayout.objects.select_related('device_type__manufacturer', 'device')
    filterset = filtersets.FaceplateLayoutFilterSet
    filterset_form = forms.FaceplateLayoutFilterForm
    table = tables.FaceplateLayoutTable
    # Layouts have no bulk import or bulk edit page, so those buttons are left out.
    actions = (AddObject, BulkExport, BulkDelete)


@register_model_view(FaceplateLayout)
class FaceplateLayoutView(generic.ObjectView):
    queryset = FaceplateLayout.objects.select_related('device_type', 'device__device_type')

    def get_extra_context(self, request, instance):
        # Nothing to draw for a template without a reference type, or for a device or type the user may not view.
        may_view = _may_view_owner(instance, request.user)
        if instance.device_type_for_images is None or not may_view:
            return {'svg': '', 'placed_count': instance.placements.count(), 'unplaced': [], 'restricted': not may_view}
        face = layouts.build_face(
            instance.face, device=instance.device, device_type=instance.device_type_for_images, layout=instance,
            user=request.user,
        )
        return {
            'svg': mark_safe(render.render(face)),
            'placed_count': len(face.placed),
            'unplaced': face.unplaced,
        }


@register_model_view(FaceplateLayout, 'add', detail=False)
@register_model_view(FaceplateLayout, 'edit')
class FaceplateLayoutEditView(generic.ObjectEditView):
    queryset = FaceplateLayout.objects.all()
    form = forms.FaceplateLayoutForm
    template_name = 'netbox_faceplates/faceplatelayout_edit.html'  # adds layout_form.js

    def get_return_url(self, request, obj=None):
        # A new manual layout goes straight on to the editor.
        if obj is not None and obj.pk and obj.mode == ModeChoices.MANUAL and not obj.placements.exists():
            return reverse('plugins:netbox_faceplates:faceplatelayout_editor', args=[obj.pk])
        return super().get_return_url(request, obj)


@register_model_view(FaceplateLayout, 'delete')
class FaceplateLayoutDeleteView(generic.ObjectDeleteView):
    queryset = FaceplateLayout.objects.all()


@register_model_view(FaceplateLayout, 'bulk_delete', path='delete', detail=False)
class FaceplateLayoutBulkDeleteView(generic.BulkDeleteView):
    queryset = FaceplateLayout.objects.all()
    filterset = filtersets.FaceplateLayoutFilterSet
    table = tables.FaceplateLayoutTable


@register_model_view(FaceplateLayout, 'editor', path='editor')
class FaceplateLayoutEditorView(generic.ObjectView):
    """The manual layout editor: place each port over the picture."""
    queryset = FaceplateLayout.objects.select_related('device_type', 'device__device_type')
    template_name = 'netbox_faceplates/editor.html'

    def get_required_permission(self):
        return CHANGE_PERM

    def get_extra_context(self, request, instance):
        device_type = instance.device_type_for_images
        if device_type is None:
            raise Http404()  # a template needs a reference device type to be edited
        if not _may_view_owner(instance, request.user):
            raise PermissionDenied()
        face = layouts.build_face(instance.face, device=instance.device, device_type=device_type,
                                  layout=instance, user=request.user, details=False)
        items = [item for item, _rect in face.placed] + face.unplaced
        # An auto layout of the same ports, offered as a starting point.
        auto = autolayout.auto_layout(items, autolayout.Settings(), device_type.u_height)
        picture = layouts.picture_of(instance, device_type, instance.face)
        height = face.height

        def fraction(rect):
            return {'x': rect.x / FACE_WIDTH, 'y': rect.y / height, 'w': rect.w / FACE_WIDTH, 'h': rect.h / height}

        data = {
            'aspect': FACE_WIDTH / height,
            'picture': picture.url if picture else '',
            'ports': [
                {'kind': item.kind, 'name': item.layout_name, 'label': item.name, 'type': item.type_label,
                 'shape': item.shape,
                 'auto': fraction(rect) if rect else None}
                for item, rect in zip(items, auto)
            ],
            'placements': [
                {'kind': p.kind, 'name': p.name, 'x': p.x, 'y': p.y, 'w': p.width, 'h': p.height,
                 'label': p.label_side}
                for p in instance.placements.all() if (p.kind, p.name) not in face.hidden
            ],
            # Ports the user may not view are left out; the API keeps them when told so (keep_hidden).
            'blocks': [b for b in instance.editor_blocks or [] if not layouts.has_hidden_port(b, face.hidden)],
            # Each connector's outline, so placed ports look like they do on the Faceplate tab.
            'icons': {shape: render.icon(shape) for shape in {item.shape for item in items}},
            'icon_rj45_down': render.icon('rj45', notch_up=False),
            'mirror_rows': instance.mirror_rows,
            'save_url': reverse('plugins-api:netbox_faceplates-api:faceplatelayout-placements', args=[instance.pk]),
            'done_url': instance.get_absolute_url(),
            # NetBox's CSRF cookie is HttpOnly, so the script gets the token from the page.
            'csrf_token': get_token(request),
            'kinds': {key: str(label) for key, label in PortKindChoices.CHOICES},
        }
        return {'editor_data': data}
