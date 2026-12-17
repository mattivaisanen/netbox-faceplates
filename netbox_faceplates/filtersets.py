import django_filters
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from dcim.models import Device, DeviceType
from netbox.filtersets import NetBoxModelFilterSet

from .choices import FaceChoices, ModeChoices
from .models import FaceplateLayout


class FaceplateLayoutFilterSet(NetBoxModelFilterSet):
    device_type_id = django_filters.ModelMultipleChoiceFilter(
        queryset=DeviceType.objects.all(), label=_('Device type (ID)'),
    )
    device_id = django_filters.ModelMultipleChoiceFilter(queryset=Device.objects.all(), label=_('Device (ID)'))
    face = django_filters.MultipleChoiceFilter(choices=FaceChoices)
    mode = django_filters.MultipleChoiceFilter(choices=ModeChoices)
    is_template = django_filters.BooleanFilter(method='filter_is_template', label=_('Template'))

    class Meta:
        model = FaceplateLayout
        fields = ('id', 'face', 'mode', 'description')

    def filter_is_template(self, queryset, name, value):
        templates = Q(device_type__isnull=True, device__isnull=True)
        return queryset.filter(templates) if value else queryset.exclude(templates)

    def search(self, queryset, name, value):
        if not value.strip():
            return queryset
        return queryset.filter(
            Q(device_type__model__icontains=value) | Q(device__name__icontains=value) | Q(name__icontains=value)
            | Q(description__icontains=value)
        )
