"""
Names and addresses of the objects hover cards mention (far ends, cables,
LAGs, modules), limited to what the user may view.

A faceplate can mention hundreds of objects, so they are collected first
and then loaded with one query per model:

    links = Links(user)
    links.want(refs)       # as often as needed
    links.load()
    links.get(ref)         # {'text', 'url'}

An object is referred to as (model, pk), so cable paths don't have to load
the objects along them.
"""
from django.contrib.contenttypes.models import ContentType
from django.utils.translation import gettext as _

from dcim.utils import decompile_path_node

# Related objects used in an object's own text, loaded with it where the model has them.
RELATED = ('device', 'circuit', 'power_panel', 'module_bay', 'module_type')


def ref_of(obj):
    """(model, pk) of an object."""
    return type(obj), obj.pk


def ref_of_node(node):
    """(model, pk) of a node in CablePath.path."""
    type_id, pk = decompile_path_node(node)
    return ContentType.objects.get_for_id(type_id).model_class(), pk


class Links:
    def __init__(self, user):
        self.user = user
        self._wanted = {}  # model -> pks
        self._links = {}  # (model, pk) -> link

    def want(self, refs):
        for model, pk in refs:
            self._wanted.setdefault(model, set()).add(pk)

    def load(self):
        for model, pks in self._wanted.items():
            fields = {field.name for field in model._meta.get_fields()}
            queryset = model.objects.restrict(self.user, 'view').filter(pk__in=pks)
            if related := [name for name in RELATED if name in fields]:
                queryset = queryset.select_related(*related)
            for obj in queryset:
                self._links[model, obj.pk] = self._link(obj)

    def get(self, ref):
        """The object's text and address, or "Restricted" when the user may not view it."""
        return self._links.get(ref) or {'text': _('Restricted'), 'url': ''}

    @staticmethod
    def _link(obj):
        parent = getattr(obj, 'device', None) or getattr(obj, 'circuit', None) or getattr(obj, 'power_panel', None)
        return {'text': f'{parent} › {obj}' if parent else str(obj), 'url': obj.get_absolute_url()}
