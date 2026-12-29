# Using faceplates

## The Faceplate tab

Devices that have a faceplate get a **Faceplate** tab. **Front** and
**Rear** switch sides (only the sides that have one are shown).

| On the faceplate | Means |
|---|---|
| Green plug in the port | Cable connected, or the port is marked connected |
| Amber plug | Cable planned or being decommissioned |
| Empty opening | No cable |
| Red diagonal strike | Interface disabled |
| Green / blue / grey adapter body | APC / UPC / other fibre polish |

Rest the mouse on a port, or click it or press Enter on it, for its card. The
card opens right above or below the faceplate, so its other ports stay in reach:
type, far end, cable, speed, LAG, module and description. **Trace** opens
NetBox's trace view for the port; **Open** opens the port itself.

The header says where the layout comes from: the device's own layout, its
device type's, or the default auto layout.

Device types have a Faceplate tab too. It previews the layout from the
type's port templates, with every port free.

## Device page preview

The device's own page shows a small picture of its front faceplate under
**Management**, when it has one. Clicking it opens the Faceplate tab.

## On the component tabs

The Interfaces, Front ports, Rear ports, Console and Power tabs of a device
show the side those ports are on above the list, with the same hover cards
and cable actions as the Faceplate tab. Turn it off with
`component_tab_faceplates`.

## Which layout is used

1. The device's own layout for that side, if it has one.
2. Otherwise its device type's layout for that side.
3. Otherwise, if the device's role is listed in `auto_device_roles`, an
   auto layout with default settings for each side that has ports.
4. Otherwise no faceplate: no tab, no preview, nothing on the component
   tabs or in rack elevations.

To turn a device type on, open its Faceplate tab and **Add layout** with
mode *Automatic*; the defaults are a good start.

**Add layout** on either tab creates one. On a device whose type has a
layout, **This device has its own layout** copies the type's layout to the
device, so it can be changed for that device alone.

## Auto layouts

Ports are split into blocks by kind and connector shape (SC/APC and SC/UPC
share one grid, only the colour differs) and kept in name
order (`Port 2` before `Port 10`). Spare width is shared out between columns,
so the ports use the whole panel. Settings:

- **Rows**: rows of ports per block. Empty: as few as fit across the faceplate.
- **Port order**: *vertical* puts port 2 under port 1; *horizontal* fills a row first.
- **Group size**: a gap after every N ports, like the blocks of 12 on many
  switches.
- **Ports per adapter**: stacks this many consecutive ports as one adapter,
  top to bottom. With 2 on a duplex fibre panel, ports 1 and 2 form the first
  adapter, ports 3 and 4 the one below it, and the next column starts to the
  right. Empty: every port is drawn on its own.
- **Expected ports**: how many ports the hardware has room for. Positions
  NetBox has no port for are drawn as blank covers, so a half-fitted panel
  still shows its full size. Each port's position is read from its name:
  numbers shared by every port are ignored (`1/0` in `GigabitEthernet1/0/3`),
  one changing number is the position (`3`), and two are adapter and fibre
  (`2-1`, `Port 2 Fiber 1`; with **Ports per adapter** set this works even
  when only fibre 1 of each adapter is listed). Missing positions become blanks in place. If the
  names don't give every port its own position, ports keep their order and
  the blanks follow the last one. The hover card shows each port's position.
- **Numbering starts**: *bottom* puts port 1 at the bottom of each column.
- **Port numbers**: **Side** writes a number beside every port (1-96 on a
  96-port panel), or beside every adapter when **Ports per adapter** is set
  (1-48 on a 96-fibre duplex panel). With **Ports per adapter** set,
  **Number** switches to *Each port*: every port gets its own number (1-96),
  above the top port and below the bottom port of each adapter (ports between
  them on the left), or beside each port with *Left* or *Right*. The number is the panel position, so
  blank positions are numbered too. Room for the numbers is kept between
  rows and columns when the panel has space; ports never shrink for it.
  On a full two-row panel, *Top row above, bottom row below* fits best. **Size** is the font size (default 9; a 1U face is 92
  high), and applies to manual layouts as well. Off by default. In the editor, **Numbers** sets it for the selected ports, and
  *Top row above, bottom row below* labels a two-row block in one go.
- **Turn lower ports upside down** (all layouts, on by default): RJ45 jacks stacked
  in a column alternate, latch up then latch down, as on most switches.
- **Port types**: what this side shows. Empty: the plugin's defaults
  (interfaces, front ports, console ports and module bays on the front;
  rear ports and power on the rear).

## Templates

Many device types share most of their front panel, e.g. a family of
switches with the same 48 copper ports and a few different uplinks. Make
the layout once and reuse it:

1. Open a finished layout and choose **Save as Template**, with a name
   such as *48 copper + 4 SFP*. Its device type becomes the template's
   reference type, whose ports and picture the editor shows when you edit
   the template.
2. On another device type's Faceplate tab, choose **Apply template** in
   the menu and pick the template. It is copied into that type's own
   layout (replacing one that is already there), so it can be changed for
   that type alone. Ports the template doesn't place, such as the other
   uplinks, are listed under the faceplate to place by hand.

A template is not linked to the types it was applied to: changing it later
only affects types it is applied to afterwards. **Faceplate Templates** in
the Plugins menu lists them all.

## Manual layouts

Set **Mode** to *Single*. The picture is the device type's front or rear
image unless you upload another one (PNG, JPEG, GIF or WebP).

The editor has two modes. In **By type** (the default) a click on a port, in
the list or on the picture, selects every port of its type, so moving,
stretching and gaps act on all of them. In **Single** a click selects one
port.

A row of identical ports is placed as one block:

1. Click one of the ports in Bulk mode, or pick its type under **Select**.
   Ctrl-click a port to leave it out, e.g. a management port.
2. Set **Rows**, **Order** and **Group size** (e.g. 12), then
   **Place as Block**.
3. Drag the block until port 1 sits on the picture's port 1.
4. Drag the frame's right edge until the last column lines up, and its
   bottom edge until the last row does. Only the spacing changes.
5. Adjust **Group gap** until the groups line up, and **Port gap** (↔ and ↕)
   for the space between neighbouring ports.

Then place the remaining ports one at a time: pick one in the list and
click or drag on the picture. Other tools:

- Resize with the corner handle on the first selected port, or Width and
  Height. In Bulk mode ports of one type share one size, so resizing one
  resizes all of them; in Manual mode only the selected ports change.
- Drag on empty picture to select areas with a box; Shift or Ctrl adds to
  the selection. Shift-click in the list selects a range.
- Drag a selection to move it; arrow keys nudge it (with Shift, further);
  Delete removes it; Ctrl+Z undoes; Esc clears the selection.
- The scroll wheel zooms around the pointer; drag with the middle button, or
  with Space held, to pan. **Fit to Window** shows the whole picture again.
- **Use Automatic Layout** fills every port from the auto layout, as a
  starting point.
- **Save Layout** saves all areas at once.

Blocks are saved with the layout: re-opening the editor and clicking a port
of a block brings back its rows, order, groups and gaps. Other placed
selections show what their spacing is read as, and become a block once a
field is changed.

On the Faceplate tab, as in the editor, the scroll wheel zooms around the
pointer and the faceplate grows taller (up to 60% of the window); dragging
pans, and a double click or the reset button shows all of it again.

Over a picture, ports are drawn as outlines of their connector so the
picture's own ports show through; a cabled port is filled with its plug
colour (green connected, amber planned).

Positions are stored as fractions of the picture, so a different picture
size keeps them in place.

Ports are matched by name, so one layout fits every device of the type. A
port renamed on one device shows under the faceplate as *not placed*.

In a virtual chassis, one layout also fits every member. When a port has no
place under its own name and the first number of the name is the member's
position, that number is ignored: `Ethernet2/0/1` on the member at position 2
uses the place of `Ethernet1/0/1`.

## Modules

A module bay is drawn as a plate; with a module installed, the module's
ports are laid out inside it. In a manual layout, place the bay itself and
its module's ports fill it, or place module ports one by one.

## Rack elevations

Devices that have a faceplate for that side show it instead of the device
type picture. Other devices look as NetBox draws them.
Elevations show port state but no hover cards; clicking still opens the
device. NetBox's **Images and Labels** menu works as before.

## Connecting cables from the faceplate

On a device's Faceplate tab, and above its component lists, the
hover card of a free port has **Connect cable**, which opens NetBox's cable form with that port filled in. To
connect several ports as one cable end (e.g. both fibres of a duplex pair),
Ctrl-click them or switch on **Select Multiple**, then **Connect N ports**.
Interfaces without a cable have no Trace button; front and rear ports keep
it, as their path continues through the panel.
