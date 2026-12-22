# REST API

Under `/api/plugins/faceplates/`, with NetBox's usual tokens and
permissions.

| Endpoint | Methods | Purpose |
|---|---|---|
| `layouts/` | GET, POST, PUT, PATCH, DELETE | Layouts. Filters: `device_type_id`, `device_id`, `face`, `mode`, `is_template`, `q`. |
| `layouts/<id>/placements/` | GET, PUT | Port areas of a manual layout. PUT replaces them all in one transaction. |

A placement is `{"kind": "interface", "name": "eth0", "x": 0.1, "y": 0.2,
"width": 0.03, "height": 0.25}`: position and size as fractions (0 to 1) of
the face. `kind` is one of the port kinds in
[configuration](configuration.md).

PUT takes a list of placements, or an object:

| Key | Meaning |
|---|---|
| `placements` | Required. The list of placements. |
| `blocks` | The editor's block settings. Left out: cleared. |
| `mirror_rows` | Draw the lower jack of stacked RJ45 pairs upside down. |
| `keep_hidden` | `true` keeps the places of ports you may not view, which the list then doesn't have to name. |

A device's faceplate as an SVG image: `/plugins/faceplates/devices/<id>/front.svg`
(or `rear.svg`). It answers "not modified" to a request with the `ETag` of an
unchanged faceplate.
