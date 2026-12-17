# Configuration

Set in `configuration.py`; every setting is optional.

```python
PLUGINS_CONFIG = {
    'netbox_faceplates': {
        'front_port_kinds': ['interface', 'frontport', 'consoleport', 'consoleserverport', 'modulebay'],
        'rear_port_kinds': ['rearport', 'powerport', 'poweroutlet'],
        'elevation_faceplates': True,
        'elevation_auto_without_image': True,
        'device_page_preview': True,
        'component_tab_faceplates': True,
        'max_image_size_mb': 5,
    },
}
```

| Setting | Default | Meaning |
|---|---|---|
| `front_port_kinds`, `rear_port_kinds` | see above | What each side shows when a layout doesn't choose. Kinds: `interface`, `frontport`, `rearport`, `consoleport`, `consoleserverport`, `powerport`, `poweroutlet`, `modulebay`. |
| `elevation_faceplates` | `True` | Draw faceplates in rack elevations. `False` leaves elevations as NetBox draws them. |
| `elevation_auto_without_image` | `True` | In elevations, devices without a layout get an auto faceplate when their type has no picture for that side. `False`: only devices with a layout. |
| `device_page_preview` | `True` | A small front faceplate preview on the device page, under Management, for devices that have a faceplate. |
| `component_tab_faceplates` | `True` | The faceplate above the list on a device's Interfaces, Front ports, Rear ports, Console and Power tabs. |
| `max_image_size_mb` | `5` | Largest picture accepted for a manual layout. |
