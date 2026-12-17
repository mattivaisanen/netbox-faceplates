# Using faceplates

## The Faceplate tab

Every device has a **Faceplate** tab. **Front** and **Rear** switch sides.

| On the faceplate | Means |
|---|---|
| Green plug in the port | Cable connected, or the port is marked connected |
| Amber plug | Cable planned or being decommissioned |
| Empty opening | No cable |
| Red diagonal strike | Interface disabled |
| Green / blue / grey adapter body | APC / UPC / other fibre polish |

Rest the mouse on a port, or click it or press Enter on it, for its card:
type, far end, cable, speed, LAG, module and description. **Trace** opens
NetBox's trace view for the port; **Open** opens the port itself.

The header says where the layout comes from: the device's own layout, its
device type's, or the default auto layout.

Device types have a Faceplate tab too. It previews the layout from the
type's port templates, with every port free.

## Device page preview

The device's own page shows a small picture of its front faceplate under
**Management**, when it has one. Clicking it opens the Faceplate tab.

## Which layout is used

1. The device's own layout for that side, if it has one.
2. Otherwise its device type's layout for that side.
3. Otherwise an auto layout with default settings.

**Add layout** on either tab creates one. On a device whose type has a
layout, **Own layout for this device** copies the type's layout to the
device, so it can be changed for that device alone.

## Auto layouts

Ports are split into blocks by kind and connector type and kept in name
order (`Port 2` before `Port 10`). Spare width is shared out between columns,
so the ports use the whole panel. Settings:

- **Rows**: rows of ports per block. Empty: as few as fit across the faceplate.
- **Flow**: *vertical* puts port 2 under port 1; *horizontal* fills a row first.
- **Group size**: a gap after every N ports, like the blocks of 12 on many
  switches.
- **Ports per adapter**: stacks this many consecutive ports as one adapter,
  top to bottom. With 2 on a duplex fibre panel, ports 1 and 2 form the first
  adapter, ports 3 and 4 the one below it, and the next column starts to the
  right. Empty: every port is drawn on its own.
- **Expected ports**: how many ports the hardware has room for. Positions
  NetBox has no port for are drawn as blank covers after the last port, so a
  half-fitted panel still shows its full size.
- **Numbering starts**: *bottom* puts port 1 at the bottom of each column.
- **Port kinds**: what this side shows. Empty: the plugin's defaults
  (interfaces, front ports, console ports and module bays on the front;
  rear ports and power on the rear).

## Manual layouts

Set **Mode** to *Manual*. The picture is the device type's front or rear
image unless you upload another one (PNG, JPEG, GIF or WebP).

In the editor:

- Pick a port in the list, then click on the picture to drop it there, or
  drag to draw its area. The next unplaced port is picked for you.
- Drag an area to move it, drag its corner to resize. Arrow keys nudge
  (with Shift, further). Delete removes it.
- **Fill run**: place the first and last port of a row, click the first in
  the list, shift-click the last, choose rows and order, then **Fill run**.
- **Start from auto layout** fills every port from the auto layout, as a
  starting point.
- **Save layout** saves all areas at once.

Positions are stored as fractions of the picture, so a different picture
size keeps them in place.

Ports are matched by name, so one layout fits every device of the type. A
port renamed on one device shows under the faceplate as *not placed*.

## Modules

A module bay is drawn as a plate; with a module installed, the module's
ports are laid out inside it. In a manual layout, place the bay itself and
its module's ports fill it, or place module ports one by one.

## Rack elevations

Devices show their live faceplate instead of the device type picture when
they have a layout, or when their type has no picture for that side.
Elevations show port state but no hover cards; clicking still opens the
device. NetBox's **Images and Labels** menu works as before.
