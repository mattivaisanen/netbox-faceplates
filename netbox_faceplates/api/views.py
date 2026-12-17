"""REST API: /api/plugins/faceplates/."""
from django.db import transaction
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from netbox.api.viewsets import NetBoxModelViewSet

from .. import filtersets
from ..models import FaceplateLayout, PortPlacement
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
        """
        layout = self.get_object()
        if request.method == 'PUT':
            if not request.user.has_perm('netbox_faceplates.change_faceplatelayout', layout):
                raise PermissionDenied()
            placements, blocks = request.data, None
            if isinstance(request.data, dict):
                placements, blocks = request.data.get('placements', []), _valid_blocks(request.data.get('blocks', []))
            serializer = serializers.PortPlacementSerializer(data=placements, many=True)
            serializer.is_valid(raise_exception=True)
            keys = [(p['kind'], p['name']) for p in serializer.validated_data]
            if len(keys) != len(set(keys)):
                raise ValidationError('A port is placed twice.')
            with transaction.atomic():
                layout.snapshot()
                layout.placements.all().delete()
                PortPlacement.objects.bulk_create(PortPlacement(layout=layout, **p) for p in serializer.validated_data)
                if blocks is not None:
                    layout.editor_blocks = blocks
                if isinstance(request.data, dict) and 'mirror_rows' in request.data:
                    layout.mirror_rows = bool(request.data['mirror_rows'])
                layout.save()  # change-logs the layout and updates last_updated
        data = serializers.PortPlacementSerializer(layout.placements.all(), many=True).data
        return Response(data)


BLOCK_NUMBERS = ('x', 'y', 'w', 'h', 'pitchX', 'pitchY', 'groupGap', 'rows', 'group')


def _valid_blocks(blocks):
    """The editor's block settings, checked: a list of {keys, order, numbers...}."""
    if not isinstance(blocks, list) or len(blocks) > 200:
        raise ValidationError('blocks must be a list.')
    clean = []
    for block in blocks:
        try:
            keys = [str(k) for k in block['keys']]
            entry = {'keys': keys, 'order': str(block.get('order', 'vertical'))[:12]}
            entry.update({name: float(block.get(name) or 0) for name in BLOCK_NUMBERS})
        except (KeyError, TypeError, ValueError):
            raise ValidationError('A block is malformed.')
        clean.append(entry)
    return clean
