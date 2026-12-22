/*
 * Manual layout editor: place port areas over the faceplate picture.
 *
 * Areas are kept as fractions (0-1) of the face, so the picture's resolution and
 * the window size don't matter. Saving sends every placement in one PUT to the
 * layout's placements API, which replaces them all at once.
 *
 * The usual flow for a switch or panel:
 *   1. "Select type" picks every port of one type (e.g. all 48 RJ45 ports).
 *   2. Choose rows, order and group size, then "Place as Block": the ports are
 *      laid out as one grid, all selected, with a frame around them.
 *   3. Drag the block until port 1 sits on the picture's port 1.
 *   4. Drag the frame's right edge until the last column lines up, and its
 *      bottom edge until the last row does. Only the gaps change, not the ports.
 *   5. Fine-tune the group gap and port size in the fields, then place the
 *      odd ports (uplinks, console) one by one.
 *
 * In Bulk mode ports of the same type share one size: resizing one resizes
 * all of them, and a newly placed port takes the size its type already has.
 * In Manual mode a resize changes only the selected ports.
 *
 * Two modes: Bulk (default) selects every port of a type with one click, so
 * moves, stretching and gaps act on the whole set; Manual selects single
 * ports. "Select" picks every port of a type from a list.
 *
 * Other tools: click or drag on empty picture to place a single port; drag
 * on empty picture with nothing to place to select areas with a box;
 * Ctrl/Shift-click to add to the selection; arrow keys nudge (Shift: more);
 * Delete removes; Ctrl+Z undoes; Esc clears the selection. The scroll wheel
 * zooms; the middle button, or Space held, drags to pan.
 */
(function () {
  'use strict';

  var data = JSON.parse(document.getElementById('nbf-editor-data').textContent);
  var strings = JSON.parse(document.getElementById('nbf-strings').textContent);
  var canvas = document.getElementById('nbf-canvas');
  var list = document.getElementById('nbf-ports');
  var $ = function (id) { return document.getElementById(id); };

  function t(text, values) {
    var out = strings[text] || text;
    Object.keys(values || {}).forEach(function (k) { out = out.replace('{' + k + '}', values[k]); });
    return out;
  }
  function key(p) { return p.kind + ':' + p.name; }
  var labels = {};
  data.ports.forEach(function (p) { labels[p.kind + ':' + p.name] = p.label || p.name; });
  // The port's name as shown (the key holds the name the layout matches on).
  function nameOf(k) { return labels[k] || k.split(':').slice(1).join(':'); }
  function clamp(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }
  function typeOf(p) { return p.type || data.kinds[p.kind]; }

  // ----- state -----
  var ports = data.ports;                       // every port on this face, in list order
  var order = ports.map(key);                   // keys in list order
  var areas = {};                               // key -> {x, y, w, h}
  data.placements.forEach(function (p) { areas[key(p)] = { x: p.x, y: p.y, w: p.w, h: p.h, label: p.label || '' }; });
  var selection = [];                           // selected keys, in list order
  var anchor = null;                            // first port of a shift-click range
  var block = null;                             // the block being shaped (see placeBlock)
  var lastSize = { w: 0.024, h: 0.22 };         // size of a port placed by a click
  var history = [];                             // snapshots for undo
  var dirty = false;
  var mode = 'bulk';                            // 'bulk': a click selects the whole type; 'manual': one port

  canvas.style.aspectRatio = String(data.aspect);
  if (data.picture) canvas.style.backgroundImage = 'url("' + data.picture + '")';
  window.addEventListener('beforeunload', function (e) { if (dirty) { e.preventDefault(); e.returnValue = ''; } });

  function snapshot() {
    history.push(JSON.stringify({ areas: areas, block: block }));
    if (history.length > 100) history.shift();
  }
  function undo() {
    var last = history.pop();
    if (!last) return;
    var state = JSON.parse(last);
    areas = state.areas; block = state.block;
    changed();
  }
  function changed() {
    dirty = true;
    if (blockActive()) remember(block);
    draw();
  }

  // Blocks are saved with the layout, so re-editing shows the same rows,
  // groups and gaps. They are found again by their set of ports.
  var savedBlocks = (data.blocks || []).slice();
  function signature(keys) { return keys.slice().sort().join('|'); }
  function remember(b) {
    var sig = signature(b.keys);
    savedBlocks = savedBlocks.filter(function (s) { return signature(s.keys) !== sig; });
    savedBlocks.push(JSON.parse(JSON.stringify(b)));
  }

  function isSelected(k) { return selection.indexOf(k) >= 0; }
  function setSelection(keys) {
    selection = order.filter(function (k) { return keys.indexOf(k) >= 0; });
    // Selecting the ports of a saved block brings its settings back.
    if (!blockActive() && selection.length > 1) {
      var sig = signature(selection);
      var saved = savedBlocks.filter(function (s) { return signature(s.keys) === sig; })[0];
      if (saved && selection.every(function (k) { return areas[k]; })) {
        block = JSON.parse(JSON.stringify(saved));
        block.keys = selection.slice();
      }
    }
    draw();
  }
  function placedSelection() { return selection.filter(function (k) { return areas[k]; }); }

  // The block is "active" while exactly its ports are selected; edits then go
  // through its settings so gaps, rows and groups stay editable.
  function blockActive() {
    return block && block.keys.length === selection.length &&
      block.keys.every(function (k) { return isSelected(k) && areas[k]; });
  }
  // Editing a block's port on its own ends the block (the grid no longer holds).
  function breakBlock(keys) {
    if (block && keys.some(function (k) { return block.keys.indexOf(k) >= 0; }) && !blockActive()) {
      var sig = signature(block.keys);
      savedBlocks = savedBlocks.filter(function (s) { return signature(s.keys) !== sig; });
      block = null;
    }
  }

  // ----- sizes: one per port type -----
  var typeByKey = {};
  ports.forEach(function (p) { typeByKey[key(p)] = p.kind === 'modulebay' ? null : typeOf(p); });
  var shapeByKey = {};
  ports.forEach(function (p) { shapeByKey[key(p)] = p.shape; });

  // The size ports of this type already have, if any is placed.
  function sizeOfType(k) {
    var type = mode === 'bulk' && typeByKey[k];
    var same = type && order.filter(function (o) { return o !== k && areas[o] && typeByKey[o] === type; })[0];
    return same ? { w: areas[same].w, h: areas[same].h } : null;
  }
  // Give every placed port of the same type as `k` its size (blocks follow too).
  function shareSize(k) {
    var type = mode === 'bulk' && typeByKey[k], a = areas[k];
    if (!type || !a) return;
    order.forEach(function (o) {
      if (o !== k && areas[o] && typeByKey[o] === type) { areas[o].w = a.w; areas[o].h = a.h; keepInside(areas[o]); }
    });
    if (block && typeByKey[block.keys[0]] === type) { block.w = a.w; block.h = a.h; applyBlock(block); }
  }

  // ----- blocks -----
  // Grid position of the i-th port of a block.
  function cell(b, i) {
    var n = b.keys.length, rows = Math.min(b.rows, n), c;
    if (b.order === 'horizontal') {
      var cols = Math.ceil(n / rows);
      c = { col: i % cols, row: Math.floor(i / cols) };
    } else {
      c = { col: Math.floor(i / rows), row: i % rows };
      if (b.order === 'bottom') c.row = rows - 1 - c.row;
    }
    return c;
  }
  // Columns per group: the group size counts ports, a column holds `rows` of them.
  function groupColumns(b) {
    if (!b.group) return 0;
    return b.order === 'horizontal' ? b.group : Math.max(1, Math.round(b.group / Math.min(b.rows, b.keys.length)));
  }
  function lastCell(b) {
    var cols = 0, rows = 0;
    b.keys.forEach(function (_k, i) { var c = cell(b, i); cols = Math.max(cols, c.col); rows = Math.max(rows, c.row); });
    return { col: cols, row: rows };
  }
  function gapsBefore(b, col) { var g = groupColumns(b); return g ? Math.floor(col / g) : 0; }

  // Recompute every area of the block from its settings.
  function applyBlock(b) {
    b.keys.forEach(function (k, i) {
      var c = cell(b, i);
      areas[k] = {
        x: b.x + c.col * b.pitchX + gapsBefore(b, c.col) * b.groupGap,
        y: b.y + c.row * b.pitchY,
        w: b.w, h: b.h, label: areas[k] ? areas[k].label || '' : ''
      };
    });
  }

  function blockSettings() {
    return {
      rows: Number($('nbf-rows').value), order: $('nbf-order').value,
      group: Number($('nbf-group').value) || 0, groupGap: Number($('nbf-gap').value) / 100 || 0
    };
  }

  // Distinct values, sorted, ignoring rounding noise.
  function distinct(values) {
    var out = [];
    values.slice().sort(function (a, b) { return a - b; }).forEach(function (v) {
      if (!out.length || v - out[out.length - 1] > 0.0005) out.push(v);
    });
    return out;
  }
  function steps(values) { var d = []; for (var i = 1; i < values.length; i++) d.push(values[i] - values[i - 1]); return d; }

  // Turn already placed ports back into a block, reading rows, spacing and
  // groups from where they are (e.g. after reopening the editor).
  function blockFromAreas() {
    var placed = selection.map(function (k) { return areas[k]; });
    var xs = distinct(placed.map(function (a) { return a.x; })), ys = distinct(placed.map(function (a) { return a.y; }));
    var dx = steps(xs), dy = steps(ys), first = placed[0];
    var pitchX = dx.length ? Math.min.apply(null, dx) : first.w * 1.25;
    var widest = dx.length ? Math.max.apply(null, dx) : pitchX;
    var hasGroups = widest > pitchX * 1.3;
    var rows = Math.max(1, ys.length);
    // Columns before the first wide step make one group.
    var groupCols = hasGroups ? dx.findIndex(function (d) { return d > pitchX * 1.3; }) + 1 : 0;
    var s = blockSettings();
    return {
      keys: selection.slice(), x: xs[0], y: ys[0], w: first.w, h: first.h,
      pitchX: pitchX, pitchY: dy.length ? Math.min.apply(null, dy) : first.h * 1.15,
      rows: rows, order: s.order, group: hasGroups ? groupCols * rows : 0, groupGap: hasGroups ? widest - pitchX : 0
    };
  }

  // Lay the selected ports out as one grid, starting where port 1 already is
  // (or at the top left), with the size last used. If all of them are placed
  // already, the block keeps their current spacing.
  function placeBlock() {
    if (selection.length < 2) { window.alert(t('Select at least two ports first, for example with "Select all of type".')); return; }
    snapshot();
    if (selection.every(function (k) { return areas[k]; })) {
      block = blockFromAreas();
      // Show what was read, so the fields match the block.
      $('nbf-rows').value = String(Math.min(block.rows, 4));
      $('nbf-group').value = block.group ? String(block.group) : '';
      $('nbf-gap').value = block.group ? (block.groupGap * 100).toFixed(2) : '';
      applyBlock(block);
      changed();
      return;
    }
    var first = areas[selection[0]];
    var s = blockSettings();
    var size = first || sizeOfType(selection[0]) || lastSize, w = size.w, h = size.h;
    block = {
      keys: selection.slice(), x: first ? first.x : 0.06, y: first ? first.y : 0.1, w: w, h: h,
      pitchX: w * 1.25, pitchY: h * 1.15, rows: s.rows, order: s.order, group: s.group,
      groupGap: s.group ? (s.groupGap || w * 0.75) : 0
    };
    if (s.group) $('nbf-gap').value = (block.groupGap * 100).toFixed(2);
    applyBlock(block);
    changed();
  }

  // ----- drawing -----
  function bounds(keys) {
    var b = null;
    keys.forEach(function (k) {
      var a = areas[k];
      if (!a) return;
      if (!b) { b = { x1: a.x, y1: a.y, x2: a.x + a.w, y2: a.y + a.h }; return; }
      b.x1 = Math.min(b.x1, a.x); b.y1 = Math.min(b.y1, a.y);
      b.x2 = Math.max(b.x2, a.x + a.w); b.y2 = Math.max(b.y2, a.y + a.h);
    });
    return b;
  }

  function pct(node, x, y, w, h) {
    node.style.left = x * 100 + '%'; node.style.top = y * 100 + '%';
    node.style.width = w * 100 + '%'; node.style.height = h * 100 + '%';
  }

  // The list is built once and then only restyled, so a click on it is never
  // lost to a redraw (a field's change event redraws as the field loses focus).
  var listItems = {};
  ports.forEach(function (p) {
    var k = key(p);
    var item = document.createElement('button');
    item.type = 'button';
    item.className = 'list-group-item list-group-item-action';
    // Name on the first line, type below it; long text ends in "…" with the full text on hover.
    var name = document.createElement('span');
    name.className = 'nbf-port-name';
    var kind = document.createElement('span');
    kind.className = 'nbf-port-type small text-muted';
    kind.textContent = typeOf(p);
    item.append(name, kind);
    item.title = nameOf(k) + ' · ' + typeOf(p);
    item.addEventListener('click', function (e) { clickPort(k, e); });
    item.dataset.search = (nameOf(k) + ' ' + typeOf(p)).toLowerCase();
    listItems[k] = { item: item, name: name, label: nameOf(k) };
    list.appendChild(item);
  });

  function drawList() {
    var filter = $('nbf-filter').value.toLowerCase();
    order.forEach(function (k) {
      var entry = listItems[k];
      entry.item.hidden = !!filter && entry.item.dataset.search.indexOf(filter) < 0;
      entry.item.classList.toggle('nbf-placed', !!areas[k]);
      entry.item.classList.toggle('nbf-chosen', isSelected(k));
      entry.name.textContent = (areas[k] ? '✓ ' : '') + entry.label;
    });
  }

  // RJ45 jacks stacked in a column alternate latch up / latch down, like
  // render.mirrored_ports on the Faceplate tab.
  function mirroredKeys() {
    var result = {};
    if (!$('nbf-mirror').checked) return result;
    var columns = [];
    order.filter(function (k) { return areas[k] && shapeByKey[k] === 'rj45'; })
      .sort(function (a, b) { return areas[a].x - areas[b].x || areas[a].y - areas[b].y; })
      .forEach(function (k) {
        var a = areas[k], centre = a.x + a.w / 2;
        var column = columns.filter(function (c) { return Math.abs(c.centre - centre) < a.w / 2; })[0];
        if (column) column.keys.push(k); else columns.push({ centre: centre, keys: [k] });
      });
    columns.forEach(function (c) {
      c.keys.sort(function (a, b) { return areas[a].y - areas[b].y; })
        .forEach(function (k, n) { if (n % 2) result[k] = true; });
    });
    return result;
  }

  function drawCanvas() {
    canvas.replaceChildren();
    var flipped = mirroredKeys();
    ports.forEach(function (p) {
      var k = key(p), a = areas[k];
      if (!a) return;
      var node = document.createElement('div');
      node.className = 'nbf-area' + (p.kind === 'modulebay' ? ' nbf-bay' : '') + (isSelected(k) ? ' nbf-selected' : '');
      pct(node, a.x, a.y, a.w, a.h);
      node.title = nameOf(k);
      // The connector's outline, the same as on the Faceplate tab (markup from the server).
      if (p.kind !== 'modulebay' && data.icons && data.icons[p.shape]) {
        node.innerHTML = flipped[k] ? data.icon_rj45_down : data.icons[p.shape];
      }
      if (a.label) {
        // The port's number on its chosen side, as on the Faceplate tab.
        var numbers = nameOf(k).match(/\d+/g);
        var label = document.createElement('span');
        label.className = 'nbf-num nbf-num-' + a.label;
        label.textContent = numbers ? numbers[numbers.length - 1] : nameOf(k);
        node.appendChild(label);
      }
      node.dataset.key = k;
      // One resize handle, on the first selected port; it resizes every selected port.
      if (k === placedSelection()[0]) {
        var handle = document.createElement('span');
        handle.className = 'nbf-handle';
        handle.dataset.drag = 'size';
        node.appendChild(handle);
      }
      canvas.appendChild(node);
    });

    // A frame around a multi-port selection, with edges that stretch the gaps.
    var placed = placedSelection();
    if (placed.length > 1) {
      var b = bounds(placed);
      var frame = document.createElement('div');
      frame.className = 'nbf-frame' + (blockActive() ? ' nbf-frame-block' : '');
      pct(frame, b.x1, b.y1, b.x2 - b.x1, b.y2 - b.y1);
      // Only offer an edge when there is spacing to change on that axis.
      var columns = distinct(placed.map(function (k) { return areas[k].x; })).length;
      var rowCount = distinct(placed.map(function (k) { return areas[k].y; })).length;
      [['e', t('Drag to change the space between columns'), columns > 1], ['s', t('Drag to change the space between rows'), rowCount > 1]].forEach(function (edge) {
        if (!edge[2]) return;
        var h = document.createElement('span');
        h.className = 'nbf-edge nbf-edge-' + edge[0];
        h.dataset.drag = edge[0];
        h.title = edge[1];
        frame.appendChild(h);
      });
      canvas.appendChild(frame);
    }
    if (marquee) {
      var m = document.createElement('div');
      m.className = 'nbf-marquee';
      pct(m, Math.min(marquee.x1, marquee.x2), Math.min(marquee.y1, marquee.y2),
        Math.abs(marquee.x2 - marquee.x1), Math.abs(marquee.y2 - marquee.y1));
      canvas.appendChild(m);
    }
  }

  function drawFields() {
    var placed = placedSelection(), b = bounds(placed), active = blockActive();
    var sides = {};
    placed.forEach(function (k) { sides[areas[k].label || ''] = true; });
    if (document.activeElement !== $('nbf-label')) $('nbf-label').value = Object.keys(sides).length === 1 ? Object.keys(sides)[0] : '';
    $('nbf-label').disabled = !placed.length;
    var first = placed.length ? areas[placed[0]] : null;
    $('nbf-sel-name').textContent = !selection.length ? t('No ports selected') :
      (selection.length === 1 ? nameOf(selection[0]) : t('{count} ports', { count: selection.length }));
    var values = { x: b && b.x1, y: b && b.y1, w: first && first.w, h: first && first.h };
    ['x', 'y', 'w', 'h'].forEach(function (f) {
      var input = $('nbf-' + f);
      input.disabled = !placed.length;
      if (document.activeElement !== input) input.value = placed.length ? (values[f] * 100).toFixed(2) : '';
    });
    $('nbf-place').classList.toggle('btn-primary', selection.length > 1 && !active);
    // The fields show the active block's settings; for other placed selections,
    // what they would become (read from the positions) until something is changed.
    var shownBlock = active ? block :
      (selection.length > 1 && placed.length === selection.length ? blockFromAreas() : null);
    if (shownBlock) {
      var shown = { 'nbf-rows': String(Math.min(shownBlock.rows, 4)), 'nbf-order': shownBlock.order,
        'nbf-group': shownBlock.group ? String(shownBlock.group) : '',
        'nbf-gap': shownBlock.group ? (shownBlock.groupGap * 100).toFixed(2) : '',
        'nbf-gap-x': ((shownBlock.pitchX - shownBlock.w) * 100).toFixed(2),
        'nbf-gap-y': shownBlock.rows > 1 ? ((shownBlock.pitchY - shownBlock.h) * 100).toFixed(2) : '' };
      Object.keys(shown).forEach(function (id) { if (document.activeElement !== $(id)) $(id).value = shown[id]; });
    } else {
      ['nbf-gap-x', 'nbf-gap-y'].forEach(function (id) { if (document.activeElement !== $(id)) $(id).value = ''; });
    }

    // A clear label for what is selected: "48 × 1000BASE-T (1GE)".
    var badge = $('nbf-selection');
    badge.hidden = selection.length < 2;
    if (selection.length > 1) {
      var kinds = {};
      selection.forEach(function (k) { kinds[typeByKey[k] || ''] = true; });
      var names = Object.keys(kinds);
      badge.textContent = names.length === 1 && names[0] ?
        t('{count} × {type} selected', { count: selection.length, type: names[0] }) :
        t('{count} ports selected', { count: selection.length });
    }

    var count = order.filter(function (k) { return areas[k]; }).length;
    $('nbf-count').textContent = t('{placed} of {total} placed', { placed: count, total: ports.length });
    var help;
    if (active) help = t('Drag the block to put port 1 in the correct position on the picture. Then drag the right and bottom edges until the last port is in the correct position.');
    else if (selection.length === 1 && !areas[selection[0]]) help = t('Placing {name}: click or drag on the picture.', { name: nameOf(selection[0]) });
    else if (selection.length > 1 && placed.length < selection.length) help = t('Click "Place as Block" to place the selected ports together.');
    else if (count === ports.length) help = t('All ports are placed.');
    else help = t('To select all ports of one type, use "Select all of type". To place one port, click it in the list and then click its position on the picture.');
    $('nbf-help').textContent = help;
  }

  function draw() { drawList(); drawCanvas(); drawFields(); }

  // ----- list and type selection -----
  // Every port with the same type as k; placedOnly limits it to ports on the picture.
  function sameType(k, placedOnly) {
    var type = typeByKey[k];
    if (!type) return [k];
    return order.filter(function (o) { return typeByKey[o] === type && (!placedOnly || areas[o]); });
  }

  // The ports of the saved block that holds k, if any (Bulk clicks pick the block, not the whole type).
  function blockOf(k) {
    var saved = savedBlocks.filter(function (b) { return b.keys.indexOf(k) >= 0; })[0];
    return saved && saved.keys.every(function (o) { return areas[o]; }) ? saved.keys.slice() : null;
  }

  function clickPort(k, e) {
    if (mode === 'bulk' && !e.shiftKey && !e.ctrlKey && !e.metaKey) {
      anchor = k;
      setSelection(sameType(k, false));
      return;
    }
    if (e.shiftKey && anchor) {
      var i = order.indexOf(anchor), j = order.indexOf(k);
      setSelection(order.slice(Math.min(i, j), Math.max(i, j) + 1));
      return;
    }
    anchor = k;
    if (e.ctrlKey || e.metaKey) {
      setSelection(isSelected(k) ? selection.filter(function (s) { return s !== k; }) : selection.concat([k]));
    } else {
      setSelection([k]);
    }
  }

  var types = {};
  ports.forEach(function (p) { if (p.kind !== 'modulebay') { types[typeOf(p)] = (types[typeOf(p)] || 0) + 1; } });
  Object.keys(types).forEach(function (name) {
    var option = document.createElement('option');
    option.value = name;
    option.textContent = name + ' (' + types[name] + ')';
    $('nbf-type').appendChild(option);
  });
  $('nbf-type').addEventListener('change', function (e) {
    var name = e.target.value;
    if (!name) return;
    setSelection(ports.filter(function (p) { return p.kind !== 'modulebay' && typeOf(p) === name; }).map(key));
    e.target.value = '';
  });

  // ----- pointer -----
  function point(e) {
    var r = canvas.getBoundingClientRect();
    return { x: clamp((e.clientX - r.left) / r.width, 0, 1), y: clamp((e.clientY - r.top) / r.height, 0, 1) };
  }

  var drag = null, marquee = null;
  canvas.addEventListener('pointerdown', function (e) {
    var p = point(e), handle = e.target.dataset.drag, areaNode = e.target.closest('.nbf-area');
    if (handle === 'e' || handle === 's') {
      snapshot();
      var placed = placedSelection();
      drag = { mode: handle, start: p, bounds: bounds(placed), orig: placed.map(function (k) { return Object.assign({}, areas[k]); }),
        keys: placed, block: blockActive() ? Object.assign({}, block) : null };
    } else if (areaNode) {
      var k = areaNode.dataset.key;
      if (e.ctrlKey || e.metaKey || e.shiftKey) { clickPort(k, e); return; }
      // Bulk: the whole type; Manual: just this port (a drag then moves only it).
      if (mode === 'manual' && !(handle === 'size' && isSelected(k))) setSelection([k]);
      else if (!isSelected(k)) setSelection(blockOf(k) || sameType(k, true));
      snapshot();
      var keys = placedSelection();
      drag = { mode: handle === 'size' ? 'size' : 'move', start: p, keys: keys,
        orig: keys.map(function (s) { return Object.assign({}, areas[s]); }), block: blockActive() ? Object.assign({}, block) : null };
    } else if (selection.length === 1 && !areas[selection[0]]) {
      snapshot();
      drag = { mode: 'place', key: selection[0], start: p };
      areas[selection[0]] = { x: p.x, y: p.y, w: 0, h: 0 };
    } else {
      marquee = { x1: p.x, y1: p.y, x2: p.x, y2: p.y, add: e.shiftKey || e.ctrlKey || e.metaKey };
      drag = { mode: 'marquee' };
    }
    canvas.setPointerCapture(e.pointerId);
    e.preventDefault();
  });

  canvas.addEventListener('pointermove', function (e) {
    if (!drag) return;
    var p = point(e), dx = p.x - (drag.start ? drag.start.x : 0), dy = p.y - (drag.start ? drag.start.y : 0);
    if (drag.mode === 'marquee') {
      marquee.x2 = p.x; marquee.y2 = p.y;
      drawCanvas();
      return;
    }
    if (drag.mode === 'place') {
      var a = areas[drag.key];
      a.x = Math.min(p.x, drag.start.x); a.y = Math.min(p.y, drag.start.y);
      a.w = Math.abs(dx); a.h = Math.abs(dy);
    } else if (drag.block) {
      dragBlock(drag, dx, dy);
    } else {
      dragAreas(drag, dx, dy);
    }
    dirty = true;
    drawCanvas(); drawFields();
  });

  // Block drags change its settings; the areas follow.
  function dragBlock(d, dx, dy) {
    var o = d.block, end = lastCell(o);
    if (d.mode === 'move') {
      block.x = o.x + dx; block.y = o.y + dy;
    } else if (d.mode === 'size') {
      block.w = Math.max(0.002, o.w + dx); block.h = Math.max(0.01, o.h + dy);
    } else if (d.mode === 'e' && end.col) {
      // Only the column pitch changes: the last column moves with the edge.
      block.pitchX = Math.max(0.001, o.pitchX + dx / end.col);
    } else if (d.mode === 's' && end.row) {
      block.pitchY = Math.max(0.001, o.pitchY + dy / end.row);
    }
    applyBlock(block);
  }

  // Free selections: move, resize one, or spread positions from the frame's left/top.
  function dragAreas(d, dx, dy) {
    breakBlock(d.keys);
    var b = d.bounds;
    d.keys.forEach(function (k, i) {
      var o = d.orig[i], a = areas[k];
      if (d.mode === 'move') {
        a.x = o.x + dx; a.y = o.y + dy;
      } else if (d.mode === 'size') {
        // Every selected port gets the size of the one with the handle: one size, not a delta each.
        a.w = Math.max(0.002, d.orig[0].w + dx); a.h = Math.max(0.01, d.orig[0].h + dy);
      } else if (d.mode === 'e') {
        var spanX = Math.max(...d.orig.map(function (q) { return q.x; })) - b.x1;
        if (spanX > 0) a.x = b.x1 + (o.x - b.x1) * Math.max(0, spanX + dx) / spanX;
      } else if (d.mode === 's') {
        var spanY = Math.max(...d.orig.map(function (q) { return q.y; })) - b.y1;
        if (spanY > 0) a.y = b.y1 + (o.y - b.y1) * Math.max(0, spanY + dy) / spanY;
      }
    });
  }

  canvas.addEventListener('pointerup', function () {
    if (!drag) return;
    if (drag.mode === 'marquee') {
      var x1 = Math.min(marquee.x1, marquee.x2), x2 = Math.max(marquee.x1, marquee.x2);
      var y1 = Math.min(marquee.y1, marquee.y2), y2 = Math.max(marquee.y1, marquee.y2);
      var hit = order.filter(function (k) {
        var a = areas[k];
        return a && a.x < x2 && a.x + a.w > x1 && a.y < y2 && a.y + a.h > y1;
      });
      var add = marquee.add;
      marquee = null;
      drag = null;
      setSelection(add ? selection.concat(hit) : hit);
      return;
    }
    if (drag.mode === 'place') {
      var a = areas[drag.key];
      var typeSize = sizeOfType(drag.key);
      if (typeSize || a.w < 0.004 || a.h < 0.03) {
        // A click (or a type that already has a size): that size, centred on the pointer.
        var size = typeSize || lastSize;
        a.w = size.w; a.h = size.h;
        a.x = drag.start.x - a.w / 2; a.y = drag.start.y - a.h / 2;
      }
      keepInside(a);
      lastSize = { w: a.w, h: a.h };
      var next = nextUnplaced(drag.key);
      selection = next ? [next] : [];
    } else {
      if (!drag.block) (drag.keys || []).forEach(function (k) { keepInside(areas[k]); });
      if (drag.mode === 'size' && drag.keys.length) {
        lastSize = { w: areas[drag.keys[0]].w, h: areas[drag.keys[0]].h };
        drag.keys.forEach(shareSize);
      }
    }
    drag = null;
    changed();
  });

  function keepInside(a) {
    a.w = Math.min(a.w, 1); a.h = Math.min(a.h, 1);
    a.x = clamp(a.x, 0, 1 - a.w); a.y = clamp(a.y, 0, 1 - a.h);
  }

  function nextUnplaced(after) {
    var start = order.indexOf(after);
    for (var n = 1; n <= order.length; n++) {
      var k = order[(start + n) % order.length];
      if (!areas[k]) return k;
    }
    return null;
  }

  // ----- keyboard -----
  document.addEventListener('keydown', function (e) {
    if (e.target.closest('input, select, textarea')) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { undo(); e.preventDefault(); return; }
    if (e.key === 'Escape') { setSelection([]); return; }
    var keys = placedSelection();
    if (!keys.length) return;
    var step = e.shiftKey ? 0.01 : 0.001;
    var moves = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
    if (moves[e.key]) {
      snapshot();
      if (blockActive()) {
        block.x += moves[e.key][0]; block.y += moves[e.key][1];
        applyBlock(block);
      } else {
        breakBlock(keys);
        keys.forEach(function (k) { areas[k].x += moves[e.key][0]; areas[k].y += moves[e.key][1]; keepInside(areas[k]); });
      }
      e.preventDefault();
      changed();
    } else if (e.key === 'Delete' || e.key === 'Backspace') {
      removeSelected();
      e.preventDefault();
    }
  });

  function removeSelected() {
    var keys = placedSelection();
    if (!keys.length) return;
    snapshot();
    keys.forEach(function (k) { delete areas[k]; });
    if (block && keys.some(function (k) { return block.keys.indexOf(k) >= 0; })) block = null;
    changed();
  }

  // ----- fields -----
  // X/Y move the selection's top left corner; W/H set the size of every selected port.
  ['x', 'y', 'w', 'h'].forEach(function (f) {
    $('nbf-' + f).addEventListener('change', function (e) {
      var keys = placedSelection();
      if (!keys.length) return;
      snapshot();
      var v = Number(e.target.value) / 100, b = bounds(keys);
      if (blockActive()) {
        if (f === 'x') block.x += v - b.x1;
        if (f === 'y') block.y += v - b.y1;
        if (f === 'w') block.w = Math.max(0.002, v);
        if (f === 'h') block.h = Math.max(0.01, v);
        applyBlock(block);
      } else {
        breakBlock(keys);
        keys.forEach(function (k) {
          var a = areas[k];
          if (f === 'x') a.x += v - b.x1;
          if (f === 'y') a.y += v - b.y1;
          if (f === 'w') a.w = Math.max(0.002, v);
          if (f === 'h') a.h = Math.max(0.01, v);
          keepInside(a);
        });
      }
      if (f === 'w' || f === 'h') keys.forEach(shareSize);
      changed();
    });
  });

  // Rows, order, group size and gap reshape the active block straight away.
  // Port gaps: the space between neighbouring ports, i.e. spacing minus port size.
  ['x', 'y'].forEach(function (axis) {
    $('nbf-gap-' + axis).addEventListener('change', function (e) {
      if (!ensureBlock()) return;
      snapshot();
      var v = Math.max(0, Number(e.target.value) / 100);
      if (axis === 'x') block.pitchX = block.w + v; else block.pitchY = block.h + v;
      applyBlock(block);
      changed();
    });
  });

  // Fields that shape a block work on a selection of placed ports too: they become a block first.
  function ensureBlock() {
    if (blockActive()) return true;
    if (selection.length < 2 || !selection.every(function (k) { return areas[k]; })) return false;
    block = blockFromAreas();
    return true;
  }

  ['nbf-rows', 'nbf-order', 'nbf-group', 'nbf-gap'].forEach(function (id) {
    $(id).addEventListener('change', function () {
      if (!ensureBlock()) return;
      snapshot();
      var s = blockSettings();
      block.rows = s.rows; block.order = s.order; block.group = s.group;
      if (id === 'nbf-gap') block.groupGap = s.groupGap;
      else if (block.group && !block.groupGap) block.groupGap = block.w * 0.75;
      applyBlock(block);
      changed();
    });
  });

  $('nbf-filter').addEventListener('input', drawList);
  // Port numbers: set the side for every selected port (a whole block at once in Bulk mode).
  $('nbf-label').addEventListener('change', function (e) {
    var keys = placedSelection();
    if (!keys.length) return;
    snapshot();
    var side = e.target.value;
    if (side === 'outside') {
      // Top row above, bottom row below, like the printed numbers on most switches.
      var ys = keys.map(function (k) { return areas[k].y; });
      var top = Math.min.apply(null, ys), bottom = Math.max.apply(null, ys);
      keys.forEach(function (k) {
        var y = areas[k].y;
        areas[k].label = Math.abs(y - top) < 0.001 ? 'top' : (Math.abs(y - bottom) < 0.001 ? 'bottom' : '');
      });
      e.target.value = '';
    } else {
      keys.forEach(function (k) { areas[k].label = side; });
    }
    changed();
  });
  $('nbf-mirror').checked = data.mirror_rows !== false;
  $('nbf-mirror').addEventListener('change', changed);
  document.querySelectorAll('[name="nbf-mode"]').forEach(function (radio) {
    radio.addEventListener('change', function (e) { mode = e.target.value; draw(); });
  });
  $('nbf-place').addEventListener('click', placeBlock);
  $('nbf-remove').addEventListener('click', removeSelected);
  $('nbf-undo').addEventListener('click', undo);

  // Zoom: the scroll wheel makes the canvas wider (up to 8x) inside a scrolling
  // box, keeping the point under the pointer in place. Pan by dragging with the
  // middle button, or with Space held. Areas are stored as fractions, so zoom
  // never changes them.
  var scroller = canvas.parentElement, zoom = 1, MAX_ZOOM = 8, spaceDown = false, panning = null;
  function setZoom(value, clientX, clientY) {
    var box = scroller.getBoundingClientRect(), r = canvas.getBoundingClientRect();
    var cx = clientX === undefined ? box.left + box.width / 2 : clientX;
    var cy = clientY === undefined ? box.top + box.height / 2 : clientY;
    var fx = (cx - r.left) / r.width, fy = (cy - r.top) / r.height;
    zoom = Math.min(MAX_ZOOM, Math.max(1, value));
    canvas.style.width = zoom * 100 + '%';
    // The box grows with the zoom, up to 60% of the window's height.
    scroller.style.height = zoom === 1 ? '' :
      Math.min(canvas.getBoundingClientRect().height, window.innerHeight * 0.6) + 'px';
    var r2 = canvas.getBoundingClientRect();
    scroller.scrollLeft += r2.left + fx * r2.width - cx;
    scroller.scrollTop += r2.top + fy * r2.height - cy;
    $('nbf-zoom-level').textContent = Math.round(zoom * 100) + '%';
  }
  scroller.addEventListener('wheel', function (e) {
    e.preventDefault();
    setZoom(zoom * (e.deltaY < 0 ? 1.25 : 1 / 1.25), e.clientX, e.clientY);
  }, { passive: false });
  $('nbf-zoom-reset').addEventListener('click', function () { setZoom(1); });

  document.addEventListener('keydown', function (e) {
    if (e.code === 'Space' && !e.target.closest('input, select, textarea, button')) {
      spaceDown = true;
      scroller.classList.add('nbf-pan-ready');
      e.preventDefault();
    }
  });
  document.addEventListener('keyup', function (e) {
    if (e.code === 'Space') { spaceDown = false; scroller.classList.remove('nbf-pan-ready'); }
  });
  // Capture phase, so a pan never starts a move or a box selection on the canvas.
  scroller.addEventListener('pointerdown', function (e) {
    if (e.button !== 1 && !(e.button === 0 && spaceDown)) return;
    panning = { x: e.clientX, y: e.clientY, left: scroller.scrollLeft, top: scroller.scrollTop };
    scroller.setPointerCapture(e.pointerId);
    e.stopPropagation();
    e.preventDefault();
  }, true);
  scroller.addEventListener('pointermove', function (e) {
    if (!panning) return;
    scroller.scrollLeft = panning.left - (e.clientX - panning.x);
    scroller.scrollTop = panning.top - (e.clientY - panning.y);
  });
  scroller.addEventListener('pointerup', function () { panning = null; });

  // A NetBox-style dialog that asks before `run`. Its button names the action (`label`).
  // NetBox doesn't offer Bootstrap to scripts, so a hidden button with data attributes opens it.
  function askFirst(question, label, run) {
    var box = document.createElement('div');
    box.className = 'modal fade';
    box.id = 'nbf-ask';
    box.tabIndex = -1;
    box.innerHTML = '<div class="modal-dialog"><div class="modal-content"><div class="modal-header"><h5 class="modal-title"></h5></div>' +
      '<div class="modal-body"></div><div class="modal-footer"><button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal"></button>' +
      '<button type="button" class="btn btn-danger" data-bs-dismiss="modal"></button></div></div></div>' +
      '<button type="button" hidden data-bs-toggle="modal" data-bs-target="#nbf-ask"></button>';
    box.querySelector('.modal-title').textContent = label;
    box.querySelector('.modal-body').textContent = question;
    box.querySelector('.btn-outline-secondary').textContent = t('Cancel');
    box.querySelector('.btn-danger').textContent = label;
    box.querySelector('.btn-danger').addEventListener('click', run);
    box.addEventListener('hidden.bs.modal', function () { box.remove(); });
    document.body.appendChild(box);
    var opener = box.lastElementChild;
    document.body.appendChild(opener);
    opener.click();
    opener.remove();
  }

  function startFromAuto() {
    snapshot();
    areas = {};
    block = null;
    ports.forEach(function (p) { if (p.auto) areas[key(p)] = Object.assign({}, p.auto); });
    changed();
  }

  $('nbf-auto').addEventListener('click', function () {
    if (!Object.keys(areas).length) { startFromAuto(); return; }
    askFirst(t('The automatic layout replaces all current port positions.'), t('Replace Port Positions'), startFromAuto);
  });

  // ----- save -----
  $('nbf-save').addEventListener('click', function () {
    var body = ports.filter(function (p) { return areas[key(p)]; }).map(function (p) {
      var a = areas[key(p)];
      var r4 = function (v) { return Math.round(v * 10000) / 10000; };
      var x = clamp(r4(a.x), 0, 1), y = clamp(r4(a.y), 0, 1);
      return { kind: p.kind, name: p.name, x: x, y: y, width: Math.min(r4(a.w), 1 - x), height: Math.min(r4(a.h), 1 - y),
        label_side: a.label || '' };
    });
    fetch(data.save_url, {
      method: 'PUT',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json', 'X-CSRFToken': data.csrf_token },
      // Blocks whose ports are all still placed are kept with the layout.
      body: JSON.stringify({
        placements: body,
        keep_hidden: true,  // ports this user may not view are not listed here, and keep their places
        mirror_rows: $('nbf-mirror').checked,
        blocks: savedBlocks.filter(function (b) { return b.keys.every(function (k) { return areas[k]; }); })
      })
    }).then(function (response) {
      if (!response.ok) return response.text().then(function (text) { throw new Error(response.status + ' ' + text.slice(0, 200)); });
      dirty = false;
      window.location.href = data.done_url;
    }).catch(function (error) {
      window.alert(t('The layout could not be saved: {error}', { error: error.message }));
    });
  });

  // Start with the first unplaced port picked, ready to place.
  var firstFree = order.filter(function (k) { return !areas[k]; })[0];
  selection = firstFree ? [firstFree] : [];
  draw();
})();
