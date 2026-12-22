# Developer guide

How the plugin is put together, and why.

## Ground rules

- **NetBox 4.7+ only**, through documented extension points (generic views,
  `register_model_view`, `ViewTab`, NetBox's form, table, filter set and
  REST base classes), with two exceptions: see *Patched NetBox internals*.
- **No dependencies** beyond what NetBox installs (svgwrite, Pillow). No CDN,
  no JavaScript framework; the scripts in `assets/` are plain JavaScript.
- **NetBox's own tables are never changed.** Ports are matched by kind and
  name, never by foreign key.
- **No database queries at startup.**

## Module map

| Module | Responsibility |
|---|---|
| `models.py` | `FaceplateLayout` (per device type or device, per face) and `PortPlacement` (a port's area, as fractions of the face). |
| `ports.py` | A device's ports with live cable status, or a device type's templates, as `PortInfo`; hover card rows. |
| `links.py` | Names and addresses of the objects hover cards mention, limited to what the user may view, one query per model. |
| `connectors.py` | Connector shape, size and colour from NetBox port and interface types; faceplate units. |
| `autolayout.py` | Pure auto layout: blocks per connector shape, rows, flow, groups, adapters, module bays, scaling. No database access. |
| `layouts.py` | Which layout applies to a face, and where each port goes (`Face`). |
| `render.py` | Draws a `Face` as SVG with svgwrite: connector shapes, plugs, strikes, bays, picture or plain plate. |
| `pictures.py` | Upload size limit, and scaled-down copies of pictures for rack elevations. |
| `layout_templates.py` | Copies a layout: save as template, apply a template, own layout for a device. |
| `theme_colors.py` | Writes NetBox's colours into faceplates shown in rack elevations. |
| `elevation.py` | Rack elevation patch (see below). |
| `panels.py` | Front preview on the device page (see below). |
| `template_content.py` | The faceplate above a device's component lists. |
| `settings.py` | Reads the plugin settings and warns about wrong values. |
| `views.py` | Device and device type tabs, standalone SVG, device override, layout views and editor page. |
| `assets/` | `faceplate.js` (side switch, hover cards), `editor.js` (manual editor), `faceplate.css`; served by `asset_view.py`. |
| `strings.py` | Text the scripts show, translated by Django. |
| `api/` | Layout CRUD and the `placements` action the editor saves through. |
| `signals.py` | Deletes picture files with their layout or when replaced, once the transaction commits. |
| `management/commands/prepare_faceplates_uninstall.py` | Cleans NetBox rows that point at layouts before uninstalling. |

## Data model

- A layout belongs to a device type or to a device, or it is a template with a
  name and no owner (check constraint). An owner has at most one layout per face.
- Auto layouts store only their settings; positions are computed when drawn.
- Placements are fractions of a face that is 1000 units wide and 92 units
  per rack unit tall (the 19-inch by 1U aspect ratio).
- Placements have no change log entries of their own. The layout's
  `serialize_object()` adds them as `port_placements`. The key differs from the
  `placements` relation on purpose, so NetBox's `deserialize_object()` still
  reads the data.

## Colours

Pages and drawings use NetBox's `--tblr-*` variables, so they follow the theme;
no colour is written in the plugin. Shades are made with `color-mix()`. A page's
variables don't reach an SVG shown as an image, so `theme_colors.py` reads their
values from NetBox's `netbox.css` and writes them into the file.

## Permissions

`ports.py` returns ports the user may not view marked `hidden`, because the
layout needs them to put the other ports in place. `layouts.build_face()` turns
them into blank covers once the places are known. Without a user every port is
hidden, so a forgotten `user` argument shows too little, never too much. The
editor leaves hidden ports out and saves with `keep_hidden`, so they keep their
places.

## Patched NetBox internals

Both patches run at startup. If NetBox has changed the code, they log a warning
and do nothing, and NetBox works as without them.

### Rack elevations

`RackElevationSVG.draw_device_front` and `draw_device_rear` are wrapped.
When a device has a faceplate for that face, the wrapper calls
`self._draw_device()` the way NetBox does, but with a stand-in image whose
`url` is the device's faceplate SVG. `_draw_device` is not replaced, so
plugins that wrap it (netbox-change-approval) keep working in either
`PLUGINS` order. Which devices get a faceplate is worked out once per
elevation, a few queries per rack. The SVG endpoint embeds small copies of
manual layout pictures as data URLs, since an SVG shown as an image cannot load
other files. Its `ETag` is a hash of the drawing, so an unchanged faceplate is
not sent again.

### Device page

`add_to_device_page()` inserts the preview panel into `DeviceView.layout`, right
after `DeviceManagementPanel`.

## Tests

`manage.py test netbox_faceplates` from a NetBox checkout: auto layout cases, one
pass through the pages, limited users, the placements API and picture files.
Kept few on purpose. Pull requests test the newest supported NetBox; run the
workflow by hand before a release to test 4.7.0 too. Lint with `ruff check .`.
