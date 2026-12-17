/*
 * Faceplate tab: the Front/Rear switch, the hover card of each port (with
 * "Connect cable" on free ports), picking several ports for one cable, and
 * scroll-wheel zoom with drag to pan.
 *
 * The page holds one SVG per face; each port is a <g class="nbf-port" data-port="i">.
 * Card data comes from the "nbf-cards" JSON element (one list per face, same order
 * as the ports), text translations from "nbf-strings" (strings.py).
 */
(function () {
  'use strict';

  var cards = JSON.parse(document.getElementById('nbf-cards').textContent);
  var strings = JSON.parse(document.getElementById('nbf-strings').textContent);
  var cableNode = document.getElementById('nbf-cable');
  var cable = cableNode ? JSON.parse(cableNode.textContent) : null;  // null: no cable permission, or a type preview

  // NetBox's cable form with these ports (same model) as the A side.
  function connectUrl(model, pks) {
    var query = 'a_terminations_type=' + encodeURIComponent(model) +
      pks.map(function (pk) { return '&a_terminations=' + pk; }).join('') +
      '&b_terminations_type=' + encodeURIComponent(model) +
      '&return_url=' + encodeURIComponent(cable.return_url);
    return cable.add_url + '?' + query;
  }
  function connectable(card) {
    return cable && card && card.pk && card.status === 'free' && card.kind_key !== 'modulebay';
  }

  function t(text, values) {
    var out = strings[text] || text;
    Object.keys(values || {}).forEach(function (k) { out = out.replace('{' + k + '}', values[k]); });
    return out;
  }

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'text') node.textContent = attrs[k]; else node.setAttribute(k, attrs[k]);
    });
    (children || []).forEach(function (c) { if (c) node.appendChild(c); });
    return node;
  }

  // Front/Rear switch: show one face, its actions, and hide the other.
  document.querySelectorAll('.nbf-side').forEach(function (button) {
    button.addEventListener('click', function () {
      var face = button.getAttribute('data-face');
      document.querySelectorAll('.nbf-side').forEach(function (b) {
        var on = b === button;
        b.classList.toggle('active', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      document.querySelectorAll('.nbf-face-wrap, .nbf-face-actions, .nbf-legend').forEach(function (node) {
        node.classList.toggle('d-none', node.getAttribute('data-face') !== face);
      });
      hideAll();
    });
  });

  function statusLabel(card) {
    if (card.kind_key === 'modulebay') return card.status === 'connected' ? t('Module installed') : t('Empty');
    if (card.disabled) return t('Disabled');
    return { connected: t('Connected'), planned: t('Planned cable'), free: t('Not connected') }[card.status];
  }

  // "Interface · 1000BASE-T · via cable #9": the cable (linked) only when there is one.
  function typeLine(card) {
    var line = el('div', { class: 'small text-muted mb-2', text: card.kind + (card.type ? ' · ' + card.type : '') });
    if (card.cable) {
      var cableText = card.cable.url ? t('via cable') + ' ' : '';
      line.appendChild(document.createTextNode(' · ' + cableText));
      line.appendChild(card.cable.url ? el('a', { href: card.cable.url, text: card.cable.text })
        : document.createTextNode(card.cable.text));
    }
    return line;
  }

  function buildCard(card) {
    var badgeClass = card.disabled ? 'disabled' : card.status;
    var rows = el('dl');
    card.rows.forEach(function (row) {
      var value = row.url ? el('a', { href: row.url, text: row.text }) : document.createTextNode(row.text);
      rows.appendChild(el('dt', { text: row.label }));
      rows.appendChild(el('dd', {}, [value]));
    });
    var close = el('button', { type: 'button', class: 'btn-close ms-auto', 'aria-label': t('Close') });
    close.addEventListener('click', hideAll);
    var buttons = el('div', { class: 'd-flex gap-2' }, [
      // No trace for an interface with no cable: there is nothing to follow. Front and rear
      // ports keep it, as their path continues through the other side of the panel.
      card.trace_url && !(card.kind_key === 'interface' && card.status === 'free') ? el('a', { class: 'btn btn-sm btn-primary', href: card.trace_url }, [
        el('i', { class: 'mdi mdi-transit-connection-variant' }), document.createTextNode(' ' + t('Trace'))
      ]) : null,
      connectable(card) ? el('a', { class: 'btn btn-sm btn-success nbf-connect', href: connectUrl(card.model, [card.pk]) }, [
        el('i', { class: 'mdi mdi-ethernet-cable' }), el('span', { text: ' ' + t('Connect cable') })
      ]) : null,
      card.url ? el('a', { class: 'btn btn-sm', href: card.url, text: t('Open') }) : null
    ]);
    return [
      el('div', { class: 'card-header' }, [
        el('strong', { text: card.name }),
        el('span', { class: 'badge nbf-badge-' + badgeClass, text: statusLabel(card) }),
        close
      ]),
      el('div', { class: 'card-body' }, [
        typeLine(card),
        card.rows.length ? rows : null,
        buttons
      ])
    ];
  }

  var pinned = null; // a card opened by click or keyboard stays until closed
  var active = null;  // the port whose card is showing
  var built = new Map();  // card contents already built, per port (built once, reused on every hover)

  function hideAll() {
    pinned = null;
    document.querySelectorAll('.nbf-hovercard').forEach(function (c) { c.classList.add('d-none'); });
    if (active) active.classList.remove('nbf-active');
    active = null;
  }

  function show(port, pin, event) {
    var wrap = port.closest('.nbf-face-wrap');
    var face = Number(wrap.getAttribute('data-face'));
    var card = cards[face][Number(port.getAttribute('data-port'))];
    var stage = port.closest('.nbf-stage');
    var box = stage.querySelector('.nbf-hovercard');
    if (!card || !box) return;
    if (active !== port) {
      if (active) active.classList.remove('nbf-active');
      port.classList.add('nbf-active');
      active = port;
      if (!built.has(port)) built.set(port, buildCard(card));
      box.replaceChildren.apply(box, built.get(port));
    }
    updateConnect(box, card);
    box.classList.remove('d-none');
    // Just below the mouse pointer (below the port when opened from the keyboard),
    // kept inside the faceplate's width.
    var stageBox = stage.getBoundingClientRect(), portBox = port.getBoundingClientRect();
    var x = event && event.clientX ? event.clientX : portBox.left + portBox.width / 2;
    var y = event && event.clientY ? event.clientY + 14 : portBox.bottom + 6;
    var left = Math.max(0, Math.min(x - stageBox.left - 16, stageBox.width - box.offsetWidth));
    box.style.left = left + 'px';
    box.style.top = (y - stageBox.top) + 'px';
    if (pin) pinned = port;
  }

  // Picking several free ports (Ctrl-click, or "Select multiple") to connect them as one cable's A side,
  // e.g. both fibres of a duplex pair. Picks must be of one kind (all front ports, all interfaces...).
  var picks = [];  // {port, card}
  var pickMode = false;
  var pickButton = document.getElementById('nbf-pick-mode');
  var connectButton = document.getElementById('nbf-connect-picked');
  function cardOf(port) {
    var face = Number(port.closest('.nbf-face-wrap').getAttribute('data-face'));
    return cards[face][Number(port.getAttribute('data-port'))];
  }
  function updatePicks() {
    document.querySelectorAll('.nbf-port.nbf-picked').forEach(function (p) { p.classList.remove('nbf-picked'); });
    picks.forEach(function (pick) { pick.port.classList.add('nbf-picked'); });
    if (!connectButton) return;
    connectButton.classList.toggle('d-none', !picks.length);
    if (picks.length) {
      connectButton.querySelector('span').textContent = picks.length > 1
        ? t('Connect {count} ports', { count: picks.length }) : t('Connect cable');
      connectButton.href = connectUrl(picks[0].card.model, picks.map(function (p) { return p.card.pk; }));
    }
  }
  // The card's Connect button: this port alone, or together with the picked ports
  // ("Connect 3 ports") while some are picked.
  function updateConnect(box, card) {
    var button = box.querySelector('.nbf-connect');
    if (!button) return;
    var pks = picks.filter(function (p) { return p.card.model === card.model; }).map(function (p) { return p.card.pk; });
    if (pks.indexOf(card.pk) < 0) pks.push(card.pk);
    button.href = connectUrl(card.model, pks);
    button.querySelector('span').textContent = ' ' + (pks.length > 1 ? t('Connect {count} ports', { count: pks.length })
      : t('Connect cable'));
  }

  function togglePick(port) {
    var card = cardOf(port);
    if (!connectable(card)) return;
    var at = picks.findIndex(function (p) { return p.port === port; });
    if (at >= 0) picks.splice(at, 1);
    else {
      if (picks.length && picks[0].card.model !== card.model) picks = [];  // one kind per cable end
      picks.push({ port: port, card: card });
    }
    updatePicks();
  }
  if (pickButton) {
    pickButton.addEventListener('click', function () {
      pickMode = !pickMode;
      pickButton.classList.toggle('active', pickMode);
      pickButton.setAttribute('aria-pressed', pickMode ? 'true' : 'false');
      if (!pickMode) { picks = []; updatePicks(); }
    });
  }

  document.querySelectorAll('.nbf-port').forEach(function (port) {
    // pointerenter fires once per port (mouseenter on SVG can lag behind fast moves in some browsers).
    port.addEventListener('pointerenter', function (e) { if (!pinned && e.pointerType !== 'touch') show(port, false, e); });
    port.addEventListener('click', function (e) {
      e.stopPropagation();
      if (cable && (pickMode || e.ctrlKey || e.metaKey)) { togglePick(port); return; }
      show(port, true, e);
    });
    port.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); show(port, true); }
    });
  });
  document.querySelectorAll('.nbf-stage').forEach(function (stage) {
    stage.addEventListener('mouseleave', function () { if (!pinned) hideAll(); });
  });
  document.addEventListener('click', function (e) {
    if (justPanned) { justPanned = false; return; }
    if (!e.target.closest('.nbf-hovercard')) hideAll();
  });

  // Zoom: the faceplate sits in a box that grows with the zoom (up to 60% of
  // the window's height, like the editor). The scroll wheel scales it around the pointer (the page doesn't scroll while
  // the pointer is over it), dragging pans while zoomed, and the reset button
  // or a double click shows all of it again.
  var justPanned = false;
  var MAX_ZOOM = 8;
  document.querySelectorAll('.nbf-stage').forEach(function (stage) {
    var svg = stage.querySelector('svg.nbf-face');
    if (!svg || stage.hasAttribute('data-no-zoom')) return;  // the device page preview doesn't zoom
    var box = el('div', { class: 'nbf-zoombox' });
    svg.parentNode.insertBefore(box, svg);
    box.appendChild(svg);
    var reset = el('button', { type: 'button', class: 'btn btn-sm nbf-zoom-reset d-none', title: t('Reset zoom') },
      [el('i', { class: 'mdi mdi-magnify-close' })]);
    box.appendChild(reset);
    var zoom = { s: 1, x: 0, y: 0 };  // scale and offset in pixels

    function apply() {
      zoom.s = Math.min(MAX_ZOOM, Math.max(1, zoom.s));
      // Like the editor: the box grows with the zoom, up to 60% of the window's height.
      var vb = svg.viewBox.baseVal, w = box.clientWidth, full = w * vb.height / vb.width;  // unzoomed height
      var h = zoom.s === 1 ? full : Math.min(full * zoom.s, window.innerHeight * 0.6);
      box.style.height = zoom.s === 1 ? '' : h + 'px';
      // Keep the faceplate covering the box: no empty space at the edges.
      zoom.x = Math.min(0, Math.max(w - w * zoom.s, zoom.x));
      zoom.y = Math.min(0, Math.max(h - full * zoom.s, zoom.y));
      svg.style.transform = zoom.s === 1 ? '' : 'translate(' + zoom.x + 'px,' + zoom.y + 'px) scale(' + zoom.s + ')';
      stage.classList.toggle('nbf-zoomed', zoom.s > 1);
      reset.classList.toggle('d-none', zoom.s === 1);
    }

    box.addEventListener('wheel', function (e) {
      e.preventDefault();
      if (!pinned) hideAll();
      var r = box.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
      var next = Math.min(MAX_ZOOM, Math.max(1, zoom.s * (e.deltaY < 0 ? 1.25 : 1 / 1.25)));
      // The point under the pointer stays under the pointer.
      zoom.x = mx - (mx - zoom.x) * next / zoom.s;
      zoom.y = my - (my - zoom.y) * next / zoom.s;
      zoom.s = next;
      apply();
    }, { passive: false });

    var pan = null;
    box.addEventListener('pointerdown', function (e) {
      if (zoom.s === 1 || e.button !== 0 || e.target.closest('.nbf-zoom-reset')) return;
      pan = { x: e.clientX, y: e.clientY, ox: zoom.x, oy: zoom.y, moved: false, id: e.pointerId };
    });
    box.addEventListener('pointermove', function (e) {
      if (!pan) return;
      var dx = e.clientX - pan.x, dy = e.clientY - pan.y;
      if (!pan.moved && Math.abs(dx) + Math.abs(dy) < 4) return;
      if (!pan.moved) { pan.moved = true; box.setPointerCapture(pan.id); hideAll(); }
      zoom.x = pan.ox + dx;
      zoom.y = pan.oy + dy;
      apply();
    });
    box.addEventListener('pointerup', function () {
      if (pan && pan.moved) justPanned = true;  // the click that ends a drag must not open a card
      pan = null;
    });
    function home() { zoom = { s: 1, x: 0, y: 0 }; apply(); }
    reset.addEventListener('click', function (e) { e.stopPropagation(); home(); });
    box.addEventListener('dblclick', home);
    window.addEventListener('resize', home);
  });
})();
