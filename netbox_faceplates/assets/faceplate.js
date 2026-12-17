/*
 * Faceplate tab: the Front/Rear switch and the hover card of each port.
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
  document.addEventListener('click', function (e) { if (!e.target.closest('.nbf-hovercard')) hideAll(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') hideAll(); });
})();
