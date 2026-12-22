"""REST API: /api/plugins/faceplates/."""
import math

from django.db import transaction
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from netbox.api.viewsets import NetBoxModelViewSet

from .. import filtersets, layouts
from ..models import PLACEMENT_FIELDS, FaceplateLayout, PortPlacement
from . import serializers


class FaceplateLayoutViewSet(NetBoxModelViewSet):
    queryset = FaceplateLayout.objects.select_related('device_type', 'device').prefetch_related('tags')
    serializer_class = serializers.FaceplateLayoutSerializer
    filterset_class = filtersets.FaceplateLayoutFilterSet

    @action(detail=True, methods=['get', 'put'])
    def placements(self, request, pk):
        """
        GET: every port placement of a manual layout. PUT: replace them all
        with the list sent, in one transaction (the layout editor's Save).
        The editor sends {"placements": [...], "blocks": [...]} to keep its
        block settings too; a plain list replaces the placements only.
        With "keep_hidden": true, ports the user may not view keep their places.
        """
        layout = self.get_object()
        if request.method == 'PUT':
            if not request.user.has_perm('netbox_faceplates.change_faceplatelayout', layout):
                raise PermissionDenied()
            options = request.data if isinstance(request.data, dict) else {}
            placements, blocks = request.data, None
            if isinstance(request.data, dict):
                if 'placements' not in options:
                    raise ValidationError({'placements': 'This field is required.'})
                placements, blocks = options['placements'], _valid_blocks(options.get('blocks', []))
            serializer = serializers.PortPlacementSerializer(data=placements, many=True)
            serializer.is_valid(raise_exception=True)
            new = [PortPlacement(layout=layout, **p) for p in serializer.validated_data]
            keys = [(p.kind, p.name) for p in new]
            if len(keys) != len(set(keys)):
                raise ValidationError('The same port is placed more than once.')
            if options.get('keep_hidden'):
                hidden = _hidden_ports(layout, request.user)
                new += [
                    PortPlacement(layout=layout, **{name: getattr(p, name) for name in PLACEMENT_FIELDS})
                    for p in layout.placements.all()
                    if (p.kind, p.name) in hidden and (p.kind, p.name) not in keys
                ]
                blocks += [b for b in layout.editor_blocks or [] if layouts.has_hidden_port(b, hidden)]
            with transaction.atomic():
                layout.snapshot()
                layout.placements.all().delete()
                PortPlacement.objects.bulk_create(new)
                if blocks is not None:
                    layout.editor_blocks = blocks
                if 'mirror_rows' in options:
                    layout.mirror_rows = bool(options['mirror_rows'])
                layout.save()  # change-logs the layout and updates last_updated
                self._validate_objects(layout)  # the saved layout must still be one the user may change
        data = serializers.PortPlacementSerializer(layout.placements.all(), many=True).data
        return Response(data)


BLOCK_NUMBERS = ('x', 'y', 'w', 'h', 'pitchX', 'pitchY', 'groupGap', 'rows', 'group')


def _hidden_ports(layout, user):
    """(kind, name) of the layout's ports the user may not view."""
    device_type = layout.device_type_for_images
    if device_type is None:
        return set()
    return layouts.build_face(
        layout.face, device=layout.device, device_type=device_type, layout=layout, user=user, details=False,
    ).hidden


def _valid_blocks(blocks):
    """The editor's block settings, checked: a list of {keys, order, numbers...}."""
    if not isinstance(blocks, list) or len(blocks) > 200:
        raise ValidationError('blocks must be a list.')
    clean = []
    for block in blocks:
        try:
            keys = [str(k) for k in block['keys']]
            entry = {'keys': keys, 'order': str(block.get('order', 'vertical'))[:12]}
            numbers = {name: float(block.get(name) or 0) for name in BLOCK_NUMBERS}
            if not all(math.isfinite(number) for number in numbers.values()):
                raise ValueError('must be a finite number')
            entry.update(numbers)
        except (AttributeError, KeyError, OverflowError, TypeError, ValueError):
            raise ValidationError('The format of a block is not valid.')
        clean.append(entry)
    return clean
