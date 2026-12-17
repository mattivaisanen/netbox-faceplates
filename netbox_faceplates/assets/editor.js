/*
 * Manual layout editor: place each port as an area over the faceplate picture.
 *
 * Areas are kept as fractions (0-1) of the face, so the picture's resolution and
 * the window size don't matter. Saving sends every placement in one PUT to the
 * layout's placements API, which replaces them all at once.
 *
 *   - Click a port in the list, then click or drag on the picture to place it.
 *     After placing, the next unplaced port is picked, so a row goes quickly.
 *   - Drag an area to move it, drag its corner to resize, arrow keys nudge
 *     (Shift: bigger steps), Delete removes it.
 *   - Fill run: place the first and last port of a run, shift-click to select
 *     the run in the list, then Fill run spreads the rest evenly between them.
 */
(function () {
  'use strict';

  var data = JSON.parse(document.getElementById('nbf-editor-data').textContent);
  var strings = JSON.parse(document.getElementById('nbf-strings').textContent);
  var canvas = document.getElementById('nbf-canvas');
  var list = document.getElementById('nbf-ports');

  function t(text, values) {
    var out = strings[text] || text;
    Object.keys(values || {}).forEach(function (k) { out = out.replace('{' + k + '}', values[k]); });
    return out;
  }
  function key(p) { return p.kind + ':' + p.name; }
  function clamp(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }

  // ----- state -----
  var ports = data.ports;                       // every port on this face, in list order
  var areas = {};                               // key -> {x, y, w, h}
  data.placements.forEach(function (p) { areas[key(p)] = { x: p.x, y: p.y, w: p.w, h: p.h }; });
  var selected = null;                          // key of the selected port
  var anchor = null;                            // first port of a shift-click run
  var lastSize = { w: 0.024, h: 0.22 };         // size used when a port is placed by a click
  var dirty = false;

  canvas.style.aspectRatio = String(data.aspect);
  if (data.picture) canvas.style.backgroundImage = 'url("' + data.picture + '")';

  function changed() { dirty = true; draw(); }
  window.addEventListener('beforeunload', function (e) { if (dirty) { e.preventDefault(); e.returnValue = ''; } });

  // ----- drawing -----
  function draw() {
    var filter = document.getElementById('nbf-filter').value.toLowerCase();
    list.replaceChildren();
    var range = runKeys();
    ports.forEach(function (p) {
      var k = key(p);
      if (filter && p.name.toLowerCase().indexOf(filter) < 0) return;
      var item = document.createElement('button');
      item.type = 'button';
      item.className = 'list-group-item list-group-item-action' + (areas[k] ? ' nbf-placed' : '') +
        (k === selected ? ' list-group-item-primary' : (range.indexOf(k) >= 0 ? ' list-group-item-info' : ''));
      var name = document.createElement('span');
      name.textContent = (areas[k] ? '✓ ' : '') + p.name;
      var kind = document.createElement('span');
      kind.className = 'small text-muted';
      kind.textContent = p.type || data.kinds[p.kind];
      item.append(name, kind);
      item.addEventListener('click', function (e) {
        if (e.shiftKey && selected) { anchor = anchor || selected; } else { anchor = null; }
        select(k);
      });
      list.appendChild(item);
    });

    canvas.replaceChildren();
    ports.forEach(function (p) {
      var a = areas[key(p)];
      if (!a) return;
      var node = document.createElement('div');
      node.className = 'nbf-area' + (p.kind === 'modulebay' ? ' nbf-bay' : '') + (key(p) === selected ? ' nbf-selected' : '');
      node.style.left = a.x * 100 + '%';
      node.style.top = a.y * 100 + '%';
      node.style.width = a.w * 100 + '%';
      node.style.height = a.h * 100 + '%';
      node.title = p.name;
      node.dataset.key = key(p);
      if (key(p) === selected) {
        var handle = document.createElement('span');
        handle.className = 'nbf-handle';
        node.appendChild(handle);
      }
      canvas.appendChild(node);
    });

    var placed = ports.filter(function (p) { return areas[key(p)]; }).length;
    document.getElementById('nbf-count').textContent = t('{placed} of {total} placed', { placed: placed, total: ports.length });
    var help = placed === ports.length ? t('All ports are placed.') :
      (selected && !areas[selected] ? t('Placing {name}: click or drag on the picture.', { name: selected.split(':').slice(1).join(':') }) :
        t('Click a port in the list, then click or drag on the picture to place it.'));
    document.getElementById('nbf-help').textContent = help;

    var a = selected && areas[selected];
    document.getElementById('nbf-sel-name').textContent = selected ? selected.split(':').slice(1).join(':') : t('Nothing selected');
    ['x', 'y', 'w', 'h'].forEach(function (f) {
      var input = document.getElementById('nbf-' + f);
      input.disabled = !a;
      if (document.activeElement !== input) input.value = a ? (a[f] * 100).toFixed(2) : '';
    });
  }

  function select(k) { selected = k; draw(); }

  // The ports between the shift-click anchor and the selection, in list order.
  function runKeys() {
    if (!anchor || !selected) return [];
    var keys = ports.map(key), i = keys.indexOf(anchor), j = keys.indexOf(selected);
    return keys.slice(Math.min(i, j), Math.max(i, j) + 1);
  }

  function nextUnplaced(after) {
    var keys = ports.map(key), start = keys.indexOf(after);
    for (var n = 1; n <= keys.length; n++) {
      var k = keys[(start + n) % keys.length];
      if (!areas[k]) return k;
    }
    return after;
  }

  // ----- pointer: place, move, resize -----
  function point(e) {
    var r = canvas.getBoundingClientRect();
    return { x: clamp((e.clientX - r.left) / r.width, 0, 1), y: clamp((e.clientY - r.top) / r.height, 0, 1) };
  }

  var drag = null;
  canvas.addEventListener('pointerdown', function (e) {
    var p = point(e);
    var areaNode = e.target.closest('.nbf-area');
    if (areaNode) {
      var k = areaNode.dataset.key;
      select(k);
      drag = { mode: e.target.classList.contains('nbf-handle') ? 'resize' : 'move', key: k, start: p,
        orig: Object.assign({}, areas[k]) };
    } else if (selected && !areas[selected]) {
      drag = { mode: 'place', key: selected, start: p };
      areas[selected] = { x: p.x, y: p.y, w: 0, h: 0 };
    } else {
      return;
    }
    canvas.setPointerCapture(e.pointerId);
    e.preventDefault();
  });

  canvas.addEventListener('pointermove', function (e) {
    if (!drag) return;
    var p = point(e), a = areas[drag.key];
    if (drag.mode === 'move') {
      a.x = clamp(drag.orig.x + p.x - drag.start.x, 0, 1 - a.w);
      a.y = clamp(drag.orig.y + p.y - drag.start.y, 0, 1 - a.h);
    } else if (drag.mode === 'resize') {
      a.w = clamp(drag.orig.w + p.x - drag.start.x, 0.002, 1 - a.x);
      a.h = clamp(drag.orig.h + p.y - drag.start.y, 0.01, 1 - a.y);
    } else {
      a.x = Math.min(p.x, drag.start.x); a.y = Math.min(p.y, drag.start.y);
      a.w = Math.abs(p.x - drag.start.x); a.h = Math.abs(p.y - drag.start.y);
    }
    changed();
  });

  canvas.addEventListener('pointerup', function () {
    if (!drag) return;
    var a = areas[drag.key];
    if (drag.mode === 'place') {
      if (a.w < 0.004 || a.h < 0.03) {
        // A click: the last size used, centred on the click.
        a.w = lastSize.w; a.h = lastSize.h;
        a.x = clamp(drag.start.x - a.w / 2, 0, 1 - a.w);
        a.y = clamp(drag.start.y - a.h / 2, 0, 1 - a.h);
      }
      lastSize = { w: a.w, h: a.h };
      selected = nextUnplaced(drag.key);
    } else if (drag.mode === 'resize') {
      lastSize = { w: a.w, h: a.h };
    }
    drag = null;
    changed();
  });

  // ----- keyboard -----
  document.addEventListener('keydown', function (e) {
    if (e.target.closest('input, select, textarea') || !selected || !areas[selected]) return;
    var a = areas[selected], step = e.shiftKey ? 0.01 : 0.001;
    var moves = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
    if (moves[e.key]) {
      a.x = clamp(a.x + moves[e.key][0], 0, 1 - a.w);
      a.y = clamp(a.y + moves[e.key][1], 0, 1 - a.h);
      e.preventDefault();
      changed();
    } else if (e.key === 'Delete' || e.key === 'Backspace') {
      delete areas[selected];
      e.preventDefault();
      changed();
    }
  });

  // ----- number fields -----
  ['x', 'y', 'w', 'h'].forEach(function (f) {
    document.getElementById('nbf-' + f).addEventListener('change', function (e) {
      var a = selected && areas[selected];
      if (!a) return;
      a[f] = clamp(Number(e.target.value) / 100, 0, 1);
      a.w = Math.min(a.w, 1 - a.x);
      a.h = Math.min(a.h, 1 - a.y);
      changed();
    });
  });
  document.getElementById('nbf-filter').addEventListener('input', draw);

  // ----- tools -----
  document.getElementById('nbf-remove').addEventListener('click', function () {
    if (selected && areas[selected]) { delete areas[selected]; changed(); }
  });

  document.getElementById('nbf-auto').addEventListener('click', function () {
    if (Object.keys(areas).length && !window.confirm(t('Replace all placements with the auto layout?'))) return;
    areas = {};
    ports.forEach(function (p) { if (p.auto) areas[key(p)] = Object.assign({}, p.auto); });
    changed();
  });

  document.getElementById('nbf-fill').addEventListener('click', function () {
    var run = runKeys();
    var first = areas[run[0]], last = areas[run[run.length - 1]];
    if (run.length < 3 || !first || !last) { window.alert(t('Place the first and the last port of the run first.')); return; }
    var rows = Number(document.getElementById('nbf-rows').value);
    var vertical = document.getElementById('nbf-flow').value === 'vertical';
    var n = run.length, cols = Math.ceil(n / rows);
    function cell(i) { return vertical ? { col: Math.floor(i / rows), row: i % rows } : { col: i % cols, row: Math.floor(i / cols) }; }
    var end = cell(n - 1);
    var dx = end.col ? (last.x - first.x) / end.col : 0;
    var dy = end.row ? (last.y - first.y) / end.row : first.h * 1.3;
    run.forEach(function (k, i) {
      var c = cell(i);
      areas[k] = {
        x: clamp(first.x + c.col * dx, 0, 1 - first.w), y: clamp(first.y + c.row * dy, 0, 1 - first.h),
        w: first.w, h: first.h
      };
    });
    anchor = null;
    changed();
  });

  // ----- save -----
  document.getElementById('nbf-save').addEventListener('click', function () {
    var body = ports.filter(function (p) { return areas[key(p)]; }).map(function (p) {
      var a = areas[key(p)];
      var r4 = function (v) { return Math.round(v * 10000) / 10000; };
      var x = clamp(r4(a.x), 0, 1), y = clamp(r4(a.y), 0, 1);
      return { kind: p.kind, name: p.name, x: x, y: y, width: Math.min(r4(a.w), 1 - x), height: Math.min(r4(a.h), 1 - y) };
    });
    fetch(data.save_url, {
      method: 'PUT',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json', 'X-CSRFToken': data.csrf_token },
      body: JSON.stringify(body)
    }).then(function (response) {
      if (!response.ok) return response.text().then(function (text) { throw new Error(response.status + ' ' + text.slice(0, 200)); });
      dirty = false;
      window.location.href = data.done_url;
    }).catch(function (error) {
      window.alert(t('Saving failed: {error}', { error: error.message }));
    });
  });

  // Start with the first unplaced port picked, ready to place.
  selected = ports.length ? (ports.some(function (p) { return !areas[key(p)]; }) ? nextUnplaced(key(ports[ports.length - 1])) : key(ports[0])) : null;
  draw();
})();
