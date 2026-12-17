/*
 * Faceplate tab: the Front/Rear switch, the hover card of each port, and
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
      card.trace_url ? el('a', { class: 'btn btn-sm btn-primary', href: card.trace_url }, [
        el('i', { class: 'mdi mdi-transit-connection-variant' }), document.createTextNode(' ' + t('Trace'))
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
        el('div', { class: 'small text-muted mb-2', text: card.kind + (card.type ? ' · ' + card.type : '') }),
        card.rows.length ? rows : null,
        buttons
      ])
    ];
  }

  var pinned = null; // a card opened by click or keyboard stays until closed

  function hideAll() {
    pinned = null;
    document.querySelectorAll('.nbf-hovercard').forEach(function (c) { c.classList.add('d-none'); });
    document.querySelectorAll('.nbf-port.nbf-active').forEach(function (p) { p.classList.remove('nbf-active'); });
  }

  function show(port, pin, event) {
    var wrap = port.closest('.nbf-face-wrap');
    var face = Number(wrap.getAttribute('data-face'));
    var card = cards[face][Number(port.getAttribute('data-port'))];
    var stage = port.closest('.nbf-stage');
    var box = stage.querySelector('.nbf-hovercard');
    if (!card || !box) return;
    document.querySelectorAll('.nbf-port.nbf-active').forEach(function (p) { p.classList.remove('nbf-active'); });
    port.classList.add('nbf-active');
    box.replaceChildren.apply(box, buildCard(card));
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

  document.querySelectorAll('.nbf-port').forEach(function (port) {
    port.addEventListener('mouseenter', function (e) { if (!pinned) show(port, false, e); });
    port.addEventListener('click', function (e) { e.stopPropagation(); show(port, true, e); });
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

  // Zoom: the scroll wheel zooms around the pointer by narrowing the SVG's
  // viewBox (stays sharp), dragging pans while zoomed, and the reset button
  // or a double click goes back to the whole faceplate.
  var justPanned = false;
  var MAX_ZOOM = 8;
  document.querySelectorAll('.nbf-stage').forEach(function (stage) {
    var svg = stage.querySelector('svg.nbf-face');
    if (!svg) return;
    var full = svg.viewBox.baseVal, W = full.width, H = full.height;
    var view = { x: 0, y: 0, w: W, h: H };
    var reset = el('button', { type: 'button', class: 'btn btn-sm nbf-zoom-reset d-none', title: t('Reset zoom') },
      [el('i', { class: 'mdi mdi-magnify-close' })]);
    stage.appendChild(reset);

    function apply() {
      view.w = Math.min(W, Math.max(W / MAX_ZOOM, view.w));
      view.h = view.w * H / W;
      view.x = Math.min(W - view.w, Math.max(0, view.x));
      view.y = Math.min(H - view.h, Math.max(0, view.y));
      svg.setAttribute('viewBox', [view.x, view.y, view.w, view.h].join(' '));
      var zoomed = view.w < W - 0.5;
      stage.classList.toggle('nbf-zoomed', zoomed);
      reset.classList.toggle('d-none', !zoomed);
    }
    function toFace(e) {
      var r = svg.getBoundingClientRect();
      return { x: view.x + (e.clientX - r.left) / r.width * view.w, y: view.y + (e.clientY - r.top) / r.height * view.h,
        fx: (e.clientX - r.left) / r.width, fy: (e.clientY - r.top) / r.height };
    }

    svg.addEventListener('wheel', function (e) {
      e.preventDefault();
      if (!pinned) hideAll();
      var p = toFace(e), factor = e.deltaY < 0 ? 1 / 1.25 : 1.25;
      view.w *= factor;
      view.h = view.w * H / W;
      view.w = Math.min(W, Math.max(W / MAX_ZOOM, view.w));
      view.h = view.w * H / W;
      // Keep the point under the pointer where it is.
      view.x = p.x - p.fx * view.w;
      view.y = p.y - p.fy * view.h;
      apply();
    }, { passive: false });

    var pan = null;
    svg.addEventListener('pointerdown', function (e) {
      if (view.w >= W - 0.5 || e.button !== 0) return;
      pan = { x: e.clientX, y: e.clientY, view: Object.assign({}, view), moved: false, id: e.pointerId };
    });
    svg.addEventListener('pointermove', function (e) {
      if (!pan) return;
      var r = svg.getBoundingClientRect(), dx = e.clientX - pan.x, dy = e.clientY - pan.y;
      if (!pan.moved && Math.abs(dx) + Math.abs(dy) < 4) return;
      if (!pan.moved) { pan.moved = true; svg.setPointerCapture(pan.id); hideAll(); }
      view.x = pan.view.x - dx / r.width * view.w;
      view.y = pan.view.y - dy / r.height * view.h;
      apply();
    });
    svg.addEventListener('pointerup', function () {
      if (pan && pan.moved) justPanned = true;  // the click that ends a drag must not open a card
      pan = null;
    });
    function home() { view = { x: 0, y: 0, w: W, h: H }; apply(); }
    reset.addEventListener('click', function (e) { e.stopPropagation(); home(); });
    svg.addEventListener('dblclick', home);
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') hideAll(); });
})();
