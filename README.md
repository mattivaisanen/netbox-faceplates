# netbox-faceplates

This NetBox plugin draws the front and rear of a device as a picture of its
ports, and shows which ports are in use. It is for anyone who patches cables or
plans connections and wants to see a switch or patch panel as it looks in the
rack, instead of reading a list of ports.

![Faceplate tab of a 48-port switch with the hover card of one port](docs/images/faceplate-tab.png)

## What it does

- Adds a **Faceplate** tab to devices, with every jack, fibre adapter, SFP cage
  and power inlet in its place.
- Shows port state by colour: connected, planned cable, free or disabled.
- Shows what a port is connected to when you rest the mouse on it, with
  NetBox's own **Trace** and **Connect cable** one click away.
- Draws the same live picture in rack elevations, on the device page and above
  the device's port lists.
- Lays ports out automatically, with settings for rows, groups, fibre adapters
  and numbering.
- Has an editor for placing ports by hand over a photo of the device.
- Shares one layout between all devices of a type, and copies layouts to other
  types as templates.
- Shows module bays with the installed module's ports inside.

Faceplates are opt-in. A device gets one when it or its device type has a
layout, or when its role is listed in the `auto_device_roles` setting. Other
devices look exactly as NetBox draws them.

The plugin never changes NetBox's own data, and virtual interfaces are not
drawn.

## Requirements

- NetBox 4.7 or later (tested on 4.7.0 and 4.7.7). On an older NetBox the plugin
  is skipped with a warning and NetBox starts without it.
- No other plugins or Python packages.

## Installation

Install into NetBox's Python environment:

```bash
pip install git+https://github.com/mattivaisanen/netbox-faceplates.git@v0.2.0
```

Enable it in `configuration.py`:

```python
PLUGINS = ['netbox_faceplates']
```

Create the plugin's tables and restart NetBox:

```bash
cd /opt/netbox/netbox && python manage.py migrate netbox_faceplates
sudo systemctl restart netbox netbox-rq
```

Then open a device type, go to its **Faceplate** tab and add a layout. Users see
the ports they have view permission on; see
[permissions](docs/installation.md#permissions).

## Upgrading

Read the [changelog](CHANGELOG.md), then install the new version:

```bash
pip install --upgrade git+https://github.com/mattivaisanen/netbox-faceplates.git@v0.2.0
cd /opt/netbox/netbox && python manage.py migrate netbox_faceplates
sudo systemctl restart netbox netbox-rq
```

## Uninstalling

```bash
cd /opt/netbox/netbox
python manage.py prepare_faceplates_uninstall
python manage.py migrate netbox_faceplates zero
```

Then take `netbox_faceplates` out of `PLUGINS`, restart NetBox and run
`pip uninstall netbox-faceplates`. Details are in
[docs/installation.md](docs/installation.md#uninstalling).

## Documentation

- [Installation, permissions and uninstalling](docs/installation.md)
- [Using faceplates](docs/usage.md)
- [Configuration](docs/configuration.md)
- [REST API](docs/api.md)
- [Developer notes](DEVELOPER.md)
- [Changelog](CHANGELOG.md)

## License

Apache License 2.0, see [LICENSE](LICENSE).
