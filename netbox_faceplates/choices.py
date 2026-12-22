from django.utils.translation import gettext_lazy as _

from utilities.choices import ChoiceSet


class FaceChoices(ChoiceSet):
    FRONT = 'front'
    REAR = 'rear'

    CHOICES = (
        (FRONT, _('Front')),
        (REAR, _('Rear')),
    )


class ModeChoices(ChoiceSet):
    AUTO = 'auto'
    MANUAL = 'manual'

    CHOICES = (
        (AUTO, _('Automatic')),
        (MANUAL, _('Single')),
    )


class FlowChoices(ChoiceSet):
    # Vertical: port 1 above port 2 (how most switches and patch panels number).
    VERTICAL = 'vertical'
    HORIZONTAL = 'horizontal'

    CHOICES = (
        (VERTICAL, _('Vertical (port 1 above port 2)')),
        (HORIZONTAL, _('Horizontal (along the row)')),
    )


class NumberingChoices(ChoiceSet):
    TOP = 'top'
    BOTTOM = 'bottom'

    CHOICES = (
        (TOP, _('Top')),
        (BOTTOM, _('Bottom')),
    )


class LabelSideChoices(ChoiceSet):
    """Where a port's number is written, next to the port."""
    LEFT = 'left'
    TOP = 'top'
    RIGHT = 'right'
    BOTTOM = 'bottom'
    OUTSIDE = 'outside'

    CHOICES = (
        (LEFT, _('Left')),
        (TOP, _('Above')),
        (RIGHT, _('Right')),
        (BOTTOM, _('Below')),
        (OUTSIDE, _('Top row above, bottom row below')),
    )


class LabelPerChoices(ChoiceSet):
    """With ports per adapter set: number each adapter once, or every port in it."""
    ADAPTER = 'adapter'
    PORT = 'port'

    CHOICES = (
        (ADAPTER, _('Each adapter')),
        (PORT, _('Each port')),
    )


class PortKindChoices(ChoiceSet):
    """The physical things a faceplate can show, named like NetBox's models."""
    INTERFACE = 'interface'
    FRONTPORT = 'frontport'
    REARPORT = 'rearport'
    CONSOLEPORT = 'consoleport'
    CONSOLESERVERPORT = 'consoleserverport'
    POWERPORT = 'powerport'
    POWEROUTLET = 'poweroutlet'
    MODULEBAY = 'modulebay'

    CHOICES = (
        (INTERFACE, _('Interface')),
        (FRONTPORT, _('Front port')),
        (REARPORT, _('Rear port')),
        (CONSOLEPORT, _('Console port')),
        (CONSOLESERVERPORT, _('Console server port')),
        (POWERPORT, _('Power port')),
        (POWEROUTLET, _('Power outlet')),
        (MODULEBAY, _('Module bay')),
    )
