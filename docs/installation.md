# Installation

## Install

1. Install the package into the Python environment NetBox runs in:

   ```bash
   source /opt/netbox/venv/bin/activate
   pip install git+https://github.com/mattivaisanen/netbox-faceplates.git@v0.2.0
   ```

   To keep it across NetBox upgrades, add the same line to
   `/opt/netbox/local_requirements.txt`.

2. Add the plugin to `configuration.py`:

   ```python
   PLUGINS = ['netbox_faceplates']
   ```

3. Create the plugin's tables and restart NetBox:

   ```bash
   cd /opt/netbox/netbox
   python manage.py migrate netbox_faceplates
   sudo systemctl restart netbox netbox-rq
   ```

No `collectstatic` is needed: the plugin serves its own script and style
files.

## Permissions

| To | Needs |
|---|---|
| See a device's Faceplate tab and its faceplate in elevations | View permission on that device |
| See its ports there | View permission on those ports: interfaces, front ports, rear ports, console and power ports, module bays |
| See a device type's Faceplate tab | View permission on that device type, and on its port templates |
| Create, change or delete layouts, use the editor | `netbox_faceplates` add, change, delete on *faceplate layout* |

A port the user may not view is drawn as a blank cover without a name, so the
other ports stay in their places. Far ends and modules the user may not view
show as *Restricted*.

## Upgrading

Use the version you want from the [changelog](../CHANGELOG.md):

```bash
pip install --upgrade git+https://github.com/mattivaisanen/netbox-faceplates.git@v0.2.0
cd /opt/netbox/netbox && python manage.py migrate
sudo systemctl restart netbox netbox-rq
```

## Uninstalling

1. `python manage.py prepare_faceplates_uninstall` removes NetBox rows that
   point at layouts (change log entries, bookmarks, tag assignments, ...),
   so no NetBox page breaks once the plugin is gone. `--dry-run` shows what
   it would remove.
2. `python manage.py migrate netbox_faceplates zero` drops the plugin's
   tables.
3. Take `netbox_faceplates` out of `PLUGINS`, restart NetBox and
   `pip uninstall netbox-faceplates`.

Uploaded layout pictures stay in `MEDIA_ROOT/faceplates/` until you delete
that folder.

## With netbox-change-approval

Both plugins draw into rack elevations and work together in either `PLUGINS`
order; pending changes still get their outline over the faceplate. Layouts are
documentation, so leave them out of approval:

```python
PLUGINS_CONFIG = {
    'netbox_change_approval': {
        'exempt_models': ['netbox_faceplates.faceplatelayout'],
    },
}
```
