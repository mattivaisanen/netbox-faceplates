# netbox-faceplates

A NetBox plugin that draws the front and rear of each device as a picture
of its ports, and shows on that picture which ports are in use.

Open a device in NetBox and its new **Faceplate** tab shows the device as
it looks in the rack: every jack, fibre adapter, SFP cage and power inlet in
its place. A port with a cable shows a plug in it, a free port shows an
empty opening. Rest the mouse on a port to see what it is connected to,
and press **Trace** to follow the cable through NetBox's own trace view.

The same live picture replaces the device image in rack elevations, so a
look at the rack shows which ports are taken.

## How faceplates are made

- **Automatically**: the plugin lays out the device's
  ports by itself, one block per connector shape, in port-name order. A
  fibre panel with SC/APC and SC/UPC ports gets one continuous grid of
  green and blue adapters. A few settings per device type tune it: number of rows, port 1
  above or beside port 2, gaps after every N ports, ports stacked into
  duplex or larger adapters, and whether numbering
  starts at the top or bottom.
- **By hand**, for devices where the real layout matters: an editor shows
  the device type's front or rear picture (or one you upload) and you draw
  each port's area over it. A tool fills a whole row of ports from its
  first and last port.

A layout belongs to a device type and is used by every device of that
type. A single device can have its own layout instead.

Faceplates are opt-in. A device gets one when it or its device type has a
layout (an Auto layout with no settings is enough), or when its role is
listed in the `auto_device_roles` setting. Other devices look exactly as
NetBox draws them.

## What it shows

- Interfaces, front and rear ports, console and console server ports,
  power ports and power outlets, each as its own connector shape.
- Module bays as plates, with the installed module's ports inside; an
  empty bay is drawn empty.
- Port state: connected (green plug), planned or decommissioning cable
  (amber plug), free (empty opening), disabled interface (red strike).
- Fibre adapter colour by polish: APC green, UPC blue, others grey.

## What it doesn't do

- It never changes NetBox's own data. Layouts live in the plugin's own
  tables; cables are still made in NetBox as usual.
- Virtual interfaces (LAGs, VLAN interfaces, ...) are not drawn; a port's
  LAG is named in its hover card.
- It has no trace view of its own: **Trace** opens NetBox's.

## Requirements

- NetBox 4.7. Tested on 4.7.0 and 4.7.5; NetBox refuses to load the plugin
  on older versions.
- No other plugins, and no Python packages beyond what NetBox installs.

## Installation

Install into NetBox's Python environment:

```bash
pip install git+https://github.com/mattivaisanen/netbox-faceplates.git
```

Enable it in `configuration.py`:

```python
PLUGINS = ['netbox_faceplates']
```

Create the plugin's tables and restart NetBox:

```bash
cd /opt/netbox/netbox && python manage.py migrate netbox_faceplates
sudo systemctl restart netbox
```

Anyone who can view a device sees its Faceplate tab. To create and edit
layouts, give users the `netbox_faceplates` permissions under
**Admin → Permissions**. See [docs/installation.md](docs/installation.md).

## Upgrading

```bash
pip install --upgrade --force-reinstall --no-deps git+https://github.com/mattivaisanen/netbox-faceplates.git
cd /opt/netbox/netbox && python manage.py migrate
```

Then restart NetBox. The [changelog](CHANGELOG.md) lists what each version
needs.

## With netbox-change-approval

Both plugins draw into rack elevations and work together in either
`PLUGINS` order; pending changes still get their outline over the
faceplate. Layouts are documentation, so leave them out of approval:

```python
PLUGINS_CONFIG = {
    'netbox_change_approval': {
        'exempt_models': ['netbox_faceplates.faceplatelayout'],
    },
}
```

## Uninstalling

```bash
cd /opt/netbox/netbox
python manage.py prepare_faceplates_uninstall
python manage.py migrate netbox_faceplates zero
```

Then take `netbox_faceplates` out of `PLUGINS`, restart NetBox and
`pip uninstall netbox-faceplates`. See
[docs/installation.md](docs/installation.md#uninstalling).

## Documentation

- [Installation, upgrading and uninstalling](docs/installation.md)
- [Using faceplates](docs/usage.md)
- [Configuration](docs/configuration.md)
- [REST API](docs/api.md)
- [Developer notes](DEVELOPER.md)
- [Changelog](CHANGELOG.md)

## License

Apache License 2.0, see [LICENSE](LICENSE).
