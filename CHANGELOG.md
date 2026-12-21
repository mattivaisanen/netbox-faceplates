# Changelog

## Unreleased

Changed:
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

New:
- Port numbers per port inside adapters: with ports per adapter set, the new **Number** setting picks one number per adapter (1-48) or one per port (1-96).
- Layout templates: save any layout as a named template ("Save as template"), then apply it to a device type from its Faceplate tab ("Apply template"). Applying copies the template into the type's own layout; ports it doesn't place are listed. Templates have their own menu entry.
- Port numbers "Top row above, bottom row below", for crowded two-row panels where numbers beside ports have no room.
- Faceplate above the list on a device's Interfaces, Front ports, Rear ports, Console and Power tabs (setting `component_tab_faceplates`).
- Front faceplate preview on the device page, under Management, for devices that have a faceplate.
- Hover card of patch panel, console and power ports shows both ends of the cable path.

Fixed:
- A layout keeps its picture when saving or deleting it fails and NetBox undoes the change. The picture file was deleted too early.
- Auto layout: a row count set by hand is always used, even when the ports then have to shrink to fit the panel height (96 single LC ports with Rows = 4 stayed on two rows).
- Faceplate tab takes less room: one slim row with the side switch, a legend of only what this side shows (with counts), and layout actions in a small menu.
- Hover card opens under the mouse pointer.
- Port names from templates with `{vc_position}` are shown filled in, and virtual chassis members match their type's manual layout.
- Editor port list: long names end in an ellipsis (full name on hover), type on its own line.
- Device page preview is a plain picture linking to the Faceplate tab.
- Faster hover on the Faceplate tab.
- Faceplate tab: Connect cable on free ports, and Ctrl-click / Select multiple to connect several ports as one cable end. No Trace on uncabled interfaces.
- Optional port numbers beside ports (per auto layout, or per port in the editor): one number per port, or per adapter when ports per adapter is set; aligned, with room kept between rows where the panel has space (ports never shrink for it); adjustable size, in NetBox's font.
- Layout form: essentials first, only the settings of the chosen mode shown, rarely used options under Advanced.
- Stacked RJ45 jacks alternate latch up / latch down ("Mirror lower jacks", on by default), on the tab and in the editor.
- Manual layouts draw ports as connector outlines over the picture (filled with the plug colour when cabled); the editor shows the same outlines.
- Faceplate tab and editor: scroll-wheel zoom with panning; the view grows taller while zoomed.
- Editor: block settings (rows, groups, gaps) are saved with the layout and come back when re-editing.
- Editor: full width with the port list below; Bulk and Manual modes; port gap fields; placed ports re-form a block; clearer selection.
- Editor: place ports as a block (select by type, rows, groups), stretch its spacing from the frame edges, adjustable group gap; box select, undo, zoom; ports of one type share one size in Bulk mode (Manual resizes only the selection).
- "Expected ports" auto layout setting: positions without a port in NetBox are drawn as blank covers, in place when port names carry the position.
- Auto layouts keep connectors of one shape on one grid (e.g. LC/APC and LC/UPC), with no gap between types.
- Auto layouts spread ports across the full panel width.
- "Ports per adapter" auto layout setting: stacks consecutive ports as one adapter (e.g. 2 for duplex fibre), adapters filling columns top to bottom.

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
