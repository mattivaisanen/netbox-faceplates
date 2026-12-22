from django import forms
from django.utils.translation import gettext_lazy as _

from dcim.models import Device, DeviceType
from netbox.forms import NetBoxModelFilterSetForm, NetBoxModelForm
from utilities.forms import add_blank_choice
from utilities.forms.fields import DynamicModelChoiceField, DynamicModelMultipleChoiceField, TagFilterField
from utilities.forms.rendering import FieldSet

from .choices import FaceChoices, ModeChoices, PortKindChoices
from .form_sections import FoldedFieldSet, FoldedFormMixin
from .models import FaceplateLayout
from .pictures import check_picture_size


class FaceplateLayoutForm(FoldedFormMixin, NetBoxModelForm):
    device_type = DynamicModelChoiceField(
        queryset=DeviceType.objects.all(), required=False, label=_('Device type'),
        help_text=_('This layout is used for all devices of this type'),
    )
    device = DynamicModelChoiceField(
        queryset=Device.objects.all(), required=False, label=_('Device'),
        help_text=_('This layout is used only for this device, instead of the layout of its device type'),
    )
    port_kinds = forms.MultipleChoiceField(
        choices=PortKindChoices, required=False, label=_('Port types'),
        help_text=_('The types of ports on this face. Leave blank to use the default setting of the plugin.'),
    )
    reference_type = DynamicModelChoiceField(
        queryset=DeviceType.objects.all(), required=False, label=_('Reference device type'),
        help_text=_('For templates only. The editor shows the ports and the picture of this device type'),
    )

    # Essentials first, then the settings of the chosen mode, then what is
    # rarely changed. layout_form.js hides what does not apply: the other
    # mode's section, and template fields once a device type or device is set.
    fieldsets = (
        FieldSet('device_type', 'device', 'face', 'mode', name=_('Layout')),
        FieldSet('name', 'reference_type', name=_('Template')),
        FieldSet('image', name=_('Manual layout')),
        FieldSet(
            'adapter_ports', 'expected_ports', 'rows', 'flow', 'group_size', 'numbering_start',
            name=_('Automatic layout'),
        ),
        FoldedFieldSet(
            'label_side', 'label_per', 'label_size', 'port_kinds', 'mirror_rows', name=_('Port Numbers and Options'),
        ),
        FoldedFieldSet('description', 'tags', name=_('Additional Information')),
    )

    class Meta:
        model = FaceplateLayout
        fields = (
            'device_type', 'device', 'name', 'reference_type', 'face', 'mode', 'image', 'rows', 'flow', 'group_size',
            'adapter_ports', 'expected_ports', 'numbering_start', 'port_kinds', 'label_side', 'label_per', 'label_size',
            'mirror_rows', 'description', 'tags',
        )

    def clean_image(self):
        """Django's ImageField already refuses anything Pillow can't read (SVG too)."""
        image = self.cleaned_data.get('image')
        check_picture_size(image)
        return image


class ApplyTemplateForm(forms.Form):
    """Checks the template picked on the "Apply template" page."""
    template = forms.ModelChoiceField(queryset=FaceplateLayout.objects.none())

    def __init__(self, *args, templates, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['template'].queryset = templates


class FaceplateLayoutFilterForm(NetBoxModelFilterSetForm):
    model = FaceplateLayout
    fieldsets = (
        FieldSet('q', 'filter_id', 'tag'),
        FieldSet('device_type_id', 'device_id', 'face', 'mode', 'is_template', name=_('Layout')),
    )
    is_template = forms.NullBooleanField(
        required=False, label=_('Template'), widget=forms.Select(choices=[('', '---------'), ('true', _('Yes')),
                                                                         ('false', _('No'))]),
    )
    device_type_id = DynamicModelMultipleChoiceField(
        queryset=DeviceType.objects.all(), required=False, label=_('Device type'),
    )
    device_id = DynamicModelMultipleChoiceField(queryset=Device.objects.all(), required=False, label=_('Device'))
    face = forms.ChoiceField(choices=add_blank_choice(FaceChoices), required=False, label=_('Face'))
    mode = forms.ChoiceField(choices=add_blank_choice(ModeChoices), required=False, label=_('Mode'))
    tag = TagFilterField(model)


