/*
 * Layout form: show only the settings of the chosen mode. The Manual layout
 * section (picture) and the Auto layout section are found by one of their
 * fields, so this does not depend on the section headings' language.
 * A layout belongs to a device type, to a device, or is a template: once one
 * is chosen, the fields of the others are hidden until it is cleared.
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
  // "Each adapter / each port" only matters for auto layouts with ports per adapter of 2 or more.
  const perField = document.getElementById('id_label_per');
  const per = perField ? perField.closest('.row') : null;
  const adapterPorts = document.getElementById('id_adapter_ports');

  const row = (id) => {
    const field = document.getElementById(id);
    return field ? field.closest('.row') : null;
  };
  const deviceType = document.getElementById('id_device_type');
  const device = document.getElementById('id_device');
  const template = section('id_name');
  // A field with a value or an error stays visible, so nothing wrong is hidden.
  const hide = (element, hidden) => {
    if (element) element.hidden = hidden && !element.querySelector('.is-invalid, [aria-invalid="true"]');
  };

  function updateOwner() {
    const hasType = Boolean(deviceType && deviceType.value);
    const hasDevice = Boolean(device && device.value);
    const name = document.getElementById('id_name');
    hide(row('id_device'), hasType && !hasDevice);
    hide(row('id_device_type'), hasDevice && !hasType);
    hide(template, (hasType || hasDevice) && !(name && name.value));
  }

  function update() {
    const isManual = mode.value === 'manual';
    if (manual) manual.hidden = !isManual;
    if (auto) auto.hidden = isManual;
    if (side) side.hidden = isManual;
    if (per) per.hidden = isManual || !(adapterPorts && Number(adapterPorts.value) >= 2);
  }
  // NetBox's selects are TomSelect widgets; they still fire change on the original element.
  mode.addEventListener('change', update);
  if (adapterPorts) adapterPorts.addEventListener('input', update);
  [deviceType, device].forEach((field) => field && field.addEventListener('change', updateOwner));
  update();
  updateOwner();
})();
