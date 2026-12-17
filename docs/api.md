# REST API

Under `/api/plugins/faceplates/`, with NetBox's usual tokens and
permissions.

| Endpoint | Methods | Purpose |
|---|---|---|
| `layouts/` | GET, POST, PUT, PATCH, DELETE | Layouts. Filters: `device_type_id`, `device_id`, `face`, `mode`, `q`. |
| `layouts/<id>/placements/` | GET, PUT | Port areas of a manual layout. PUT replaces them all in one transaction. |

A placement is `{"kind": "interface", "name": "eth0", "x": 0.1, "y": 0.2,
"width": 0.03, "height": 0.25}`: position and size as fractions (0 to 1) of
the face. `kind` is one of the port kinds in
[configuration](configuration.md).

A device's faceplate as an SVG image: `/plugins/faceplates/devices/<id>/front.svg`
(or `rear.svg`).
