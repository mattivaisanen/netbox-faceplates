import django_tables2 as tables
from django.utils.translation import gettext_lazy as _

from netbox.tables import NetBoxTable, columns

from .models import FaceplateLayout


class FaceplateLayoutTable(NetBoxTable):
    id = tables.Column(linkify=True, verbose_name=_('ID'))
    device_type = tables.Column(linkify=True, verbose_name=_('Device type'))
    device = tables.Column(linkify=True, verbose_name=_('Device'))
    name = tables.Column(linkify=True, verbose_name=_('Template'))
    reference_type = tables.Column(linkify=True, verbose_name=_('Reference device type'))
    face = columns.ChoiceFieldColumn(verbose_name=_('Face'), linkify=True)
    mode = columns.ChoiceFieldColumn(verbose_name=_('Mode'))
    placements = tables.Column(accessor='placements__count', orderable=False, verbose_name=_('Placed ports'),
                               empty_values=())
    tags = columns.TagColumn(url_name='plugins:netbox_faceplates:faceplatelayout_list')

    class Meta(NetBoxTable.Meta):
        model = FaceplateLayout
        fields = (
            'pk', 'id', 'name', 'device_type', 'device', 'reference_type', 'face', 'mode', 'rows', 'flow', 'group_size',
            'adapter_ports', 'expected_ports', 'numbering_start', 'placements', 'description', 'tags', 'created',
            'last_updated',
        )
        default_columns = ('pk', 'name', 'device_type', 'device', 'face', 'mode', 'placements', 'description')

    def render_placements(self, record):
        return record.placements.count() if record.mode == 'manual' else '—'
