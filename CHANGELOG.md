# Changelog

## Unreleased

Changed:
- The hover card opens right above or below its faceplate instead of over it, so the other ports of that device stay visible and selectable. On a faceplate too tall for the window, it covers as few ports as possible.
- Moving the pointer to the hover card's buttons no longer switches to the ports on the way.

Fixed:
- Virtual chassis members show their ports on a layout made with another member's port names: `2/0/1` on the member at position 2 uses the place of `1/0/1`. Exact names still come first, and devices outside a virtual chassis are not affected.

## 0.2.0 (2026-12-22)

New:
- The change log of a layout shows its port positions.
- Port numbers per port inside adapters: with ports per adapter set, the new **Number** setting picks one number per adapter (1-48) or one per port (1-96).
- Layout templates: save any layout as a named template ("Save as Template"), then apply it to a device type from its Faceplate tab ("Apply template"). Applying copies the template into the type's own layout; ports it doesn't place are listed. Templates have their own menu entry.
- Port numbers "Top row above, bottom row below", for crowded two-row panels where numbers beside ports have no room.
- Faceplate above the list on a device's Interfaces, Front ports, Rear ports, Console and Power tabs (setting `component_tab_faceplates`).
- Front faceplate preview on the device page, under Management, for devices that have a faceplate.
- Hover card of patch panel, console and power ports shows both ends of the cable path.
- Faceplate tab: Connect cable on free ports, and Ctrl-click / Select Multiple to connect several ports as one cable end. No Trace on uncabled interfaces.
- Optional port numbers beside ports (per auto layout, or per port in the editor): one number per port, or per adapter when ports per adapter is set; aligned, with room kept between rows where the panel has space (ports never shrink for it); adjustable size, in NetBox's font.
- Stacked RJ45 jacks alternate latch up / latch down ("Turn lower ports upside down", on by default), on the tab and in the editor.
- Faceplate tab and editor: scroll-wheel zoom with panning; the view grows taller while zoomed.
- Editor: block settings (rows, groups, gaps) are saved with the layout and come back when re-editing.
- Editor: place ports as a block (select by type, rows, groups), stretch its spacing from the frame edges, adjustable group gap; box select, undo, zoom; ports of one type share one size in Bulk mode (Manual resizes only the selection).
- "Expected ports" auto layout setting: positions without a port in NetBox are drawn as blank covers, in place when port names carry the position.
- "Ports per adapter" auto layout setting: stacks consecutive ports as one adapter (e.g. 2 for duplex fibre), adapters filling columns top to bottom.

Changed:
- Faceplates, badges and the editor use NetBox's own theme colours.
- "Use Automatic Layout" asks in a NetBox dialog before it replaces placements. Buttons and menu items are written in NetBox's style.
- Faceplates check view permission on every port, module and virtual chassis member. Ports a user may not view are drawn as blank covers. Give users view permission on the port types (interfaces, front ports, ...) as well as on devices.
- "This device has its own layout", "Save as Template" and "Apply template" follow the object limits of the add permission.
- REST API: saving placements as an object requires the `placements` key. `max_image_size_mb` applies to uploads through the API too.
- A wrong plugin setting gives a warning when `manage.py` commands run, and its default is used.
- Needs Python 3.12 or later, as NetBox 4.7 does.
- LC ports look like LC: a small square opening with the latch on the left and a two-ring ferrule, in the proportions of a duplex LC (6.25 mm pitch). Ports stacked in one adapter share one body with a wall between them; when both are cabled, the duplex clip joins their latches. SC pairs share one body too.
- SC ports drawn in SC proportions (12.7 mm pitch): the plug housing centred in the adapter with the key cutout on the left, two-ring ferrule, and the duplex clip when both ports of a pair are cabled.
- Hover card: the cable is on the type line ("via cable #9") instead of its own rows.
- Ports picked for a cable are filled orange instead of glowing; with ports picked, a free port's card offers "Connect N ports".
- Component tabs show only the faceplate (no layout menu or list of unplaced ports). On the Interfaces tab of a virtual chassis member, every member's faceplate is shown, each with its name.
- Device page preview: the link to the Faceplate tab is in the panel header.
- Auto layouts shrunk to fit a 1U panel still spread across its full width.
- Faceplates are opt-in: a device gets one when it or its device type has a layout, or its role is in the new `auto_device_roles` setting. Devices without one show no tab, preview or faceplate anywhere. Replaces `elevation_auto_without_image`.
- Port numbers default to size 9 (layouts on the old default 11 move to 9), with a little more space beside the port.
- Port number spacing is worked out from the room around each port instead of a fixed distance: it grows and shrinks with the font size and port spacing, keeps a number nearer its own port than the next one, and shrinks all numbers on a face alike when they don't fit. Middle rows of "Top row above, bottom row below" get room for their numbers above them.
- Faceplate tab takes less room: one slim row with the side switch, a legend of only what this side shows (with counts), and layout actions in a small menu.
- Editor port list: long names end in an ellipsis (full name on hover), type on its own line.
- Device page preview is a plain picture linking to the Faceplate tab.
- Layout form: essentials first, only the settings of the chosen mode shown.
- Manual layouts draw ports as connector outlines over the picture (filled with the plug colour when cabled); the editor shows the same outlines.
- Editor: full width with the port list below; Bulk and Manual modes; port gap fields; placed ports re-form a block; clearer selection.
- Auto layouts keep connectors of one shape on one grid (e.g. LC/APC and LC/UPC), with no gap between types.
- Auto layouts spread ports across the full panel width.
- Layout form: port numbers and rarely used options are behind headings that open on click, and template fields are hidden once a device type or device is chosen.
- All texts are reviewed and use clear, standard English. *Port kinds* is now
  *Port types*, *Flow* is *Port order*, and the layouts *Auto* and *Manual*
  are *Automatic* and *Single*. Stored values, settings and API fields keep
  their names; column headings in exports and label texts in the API follow
  the new texts.

Fixed:
- The list of layouts no longer shows Import and Edit Selected buttons that led nowhere.
- A layout keeps its picture when saving or deleting it fails and NetBox undoes the change. The picture file was deleted too early.
- The Faceplate tab and component tabs are much faster on devices with many cabled ports: the number of database queries no longer grows with the ports.
- Rack elevations load less: unchanged faceplates are not sent again, and uploaded pictures are scaled down.
- A wrong template on "Apply template", or a value that is not a number in the placements API, gives a message instead of a server error.
- Auto layout: a row count set by hand is always used, even when the ports then have to shrink to fit the panel height (96 single LC ports with Rows = 4 stayed on two rows).
- Hover card opens under the mouse pointer.
- Port names from templates with `{vc_position}` are shown filled in, and virtual chassis members match their type's manual layout.
- Faster hover on the Faceplate tab.

## 0.1.0

New:
- Faceplate tab on devices: front and rear with live port status, hover card per port and a Trace button.
- Faceplate tab on device types: preview from the port templates.
- Auto layout from the ports alone, with rows, flow, group size and numbering settings per layout.
- Manual layout editor: place port areas over the device type picture or an uploaded one.
- Per-device layouts that override the device type's.
- Module bays drawn as plates with the installed module's ports inside.
- Faceplates in rack elevations instead of device pictures (works alongside netbox-change-approval).
- REST API for layouts and their port placements.
