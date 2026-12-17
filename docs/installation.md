# Installation

## Install

1. Install the package into the Python environment NetBox runs in:

   ```bash
   source /opt/netbox/venv/bin/activate
   pip install git+https://github.com/mattivaisanen/netbox-faceplates.git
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
| See a device type's Faceplate tab | View permission on that device type |
| Create, change or delete layouts, use the editor | `netbox_faceplates` add, change, delete on *faceplate layout* |

Far ends in the hover card that a user may not view show as *Restricted*.

## Upgrading

```bash
pip install --upgrade --force-reinstall --no-deps git+https://github.com/mattivaisanen/netbox-faceplates.git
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
