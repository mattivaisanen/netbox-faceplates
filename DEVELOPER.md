# Developer guide

How the plugin is put together, and why.

## Ground rules

- **NetBox 4.7+ only**, through documented extension points (generic views,
  `register_model_view`, `ViewTab`, NetBox's form, table, filter set and
  REST base classes), with one exception: the rack elevation patch below.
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
| `connectors.py` | Connector shape, size and colour from NetBox port and interface types; faceplate units. |
| `autolayout.py` | Pure auto layout: blocks per connector shape, rows, flow, groups, adapters, module bays, scaling. No database access. |
| `layouts.py` | Which layout applies to a face, and where each port goes (`Face`). |
| `render.py` | Draws a `Face` as SVG with svgwrite: connector shapes, plugs, strikes, bays, picture or plain plate. |
| `elevation.py` | Rack elevation patch (see below). |
| `views.py` | Device and device type tabs, standalone SVG, device override, layout views and editor page. |
| `assets/` | `faceplate.js` (side switch, hover cards), `editor.js` (manual editor), `faceplate.css`; served by `assets.py`. |
| `strings.py` | Text the scripts show, translated by Django. |
| `api/` | Layout CRUD and the `placements` action the editor saves through. |
| `signals.py` | Deletes picture files with their layout or when replaced, once the transaction commits. |
| `management/commands/prepare_faceplates_uninstall.py` | Cleans NetBox rows that point at layouts before uninstalling. |

## Data model

- A layout has exactly one owner, a device type or a device (check
  constraint), and at most one layout per owner and face.
- Auto layouts store only their settings; positions are computed when drawn.
- Placements are fractions of a face that is 1000 units wide and 92 units
  per rack unit tall (the 19-inch by 1U aspect ratio).

## Rack elevations

`RackElevationSVG.draw_device_front` and `draw_device_rear` are wrapped.
When a device has a faceplate for that face, the wrapper calls
`self._draw_device()` the way NetBox does, but with a stand-in image whose
`url` is the device's faceplate SVG. `_draw_device` is not replaced, so
plugins that wrap it (netbox-change-approval) keep working in either
`PLUGINS` order. Which devices get a faceplate is worked out once per
elevation, a few queries per rack. The SVG endpoint embeds manual layout
pictures as data URLs, since an SVG shown as an image cannot load other files.

## Tests

`manage.py test netbox_faceplates`: auto layout cases and one pass through
the tab, SVG and elevation. Kept few on purpose.
