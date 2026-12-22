import math

from rest_framework import serializers

from dcim.api.serializers import DeviceSerializer, DeviceTypeSerializer
from netbox.api.fields import ChoiceField
from netbox.api.serializers import NetBoxModelSerializer

from ..choices import FaceChoices, FlowChoices, ModeChoices, NumberingChoices, PortKindChoices
from ..models import PLACEMENT_FIELDS, FaceplateLayout, PortPlacement
from ..pictures import check_picture_size


class FaceplateLayoutSerializer(NetBoxModelSerializer):
    device_type = DeviceTypeSerializer(nested=True, required=False, allow_null=True)
    device = DeviceSerializer(nested=True, required=False, allow_null=True)
    reference_type = DeviceTypeSerializer(nested=True, required=False, allow_null=True)
    face = ChoiceField(choices=FaceChoices)
    mode = ChoiceField(choices=ModeChoices, required=False)
    flow = ChoiceField(choices=FlowChoices, required=False)
    numbering_start = ChoiceField(choices=NumberingChoices, required=False)
    port_kinds = serializers.ListField(child=serializers.ChoiceField(choices=PortKindChoices), required=False)

    class Meta:
        model = FaceplateLayout
        fields = (
            'id', 'url', 'display_url', 'display', 'device_type', 'device', 'name', 'reference_type', 'face', 'mode',
            'image', 'rows', 'flow', 'group_size', 'adapter_ports', 'expected_ports', 'numbering_start', 'port_kinds',
            'label_side', 'label_per', 'label_size', 'mirror_rows', 'description', 'tags', 'custom_fields', 'created',
            'last_updated',
        )
        brief_fields = ('id', 'url', 'display', 'device_type', 'device', 'face', 'mode')

    def validate_image(self, image):
        check_picture_size(image)
        return image


class PortPlacementSerializer(serializers.ModelSerializer):
    """One port's area in a manual layout, as fractions (0-1) of the face."""
    kind = serializers.ChoiceField(choices=PortKindChoices)

    class Meta:
        model = PortPlacement
        fields = PLACEMENT_FIELDS

    def validate(self, data):
        if not all(math.isfinite(data[name]) for name in ('x', 'y', 'width', 'height')):
            raise serializers.ValidationError('Positions and sizes must be numbers.')
        if data['x'] + data['width'] > 1.0001 or data['y'] + data['height'] > 1.0001:
            raise serializers.ValidationError('The area must be inside the faceplate.')
        return data
