/*
 * Layout form: show only the settings of the chosen mode. The Manual layout
 * section (picture) and the Auto layout section are found by one of their
 * fields, so this does not depend on the section headings' language.
 */
(function () {
  'use strict';
  const mode = document.getElementById('id_mode');
  if (!mode) return;
  const section = (id) => {
    const field = document.getElementById(id);
    return field ? field.closest('.field-group') : null;
  };
  const manual = section('id_image');
  const auto = section('id_adapter_ports');
  // The side of the numbers is an auto layout setting (manual layouts set it per port in the editor).
  const sideField = document.getElementById('id_label_side');
  const side = sideField ? sideField.closest('.row') : null;

  function update() {
    const isManual = mode.value === 'manual';
    if (manual) manual.hidden = !isManual;
    if (auto) auto.hidden = isManual;
    if (side) side.hidden = isManual;
  }
  // NetBox's selects are TomSelect widgets; they still fire change on the original element.
  mode.addEventListener('change', update);
  update();
})();
