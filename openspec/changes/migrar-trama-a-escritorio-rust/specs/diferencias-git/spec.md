## MODIFIED Requirements

### Requirement: Inspeccionar archivos

Trama debe (SHALL) mostrar el parche del archivo elegido sin modificar el índice Git.

#### Scenario: Recarga del visor
- **WHEN** se selecciona un archivo modificado y después se actualiza la lista
- **THEN** se distinguen eliminaciones y adiciones y se conservan los cambios locales.

#### Scenario: Decorar el parche en GPUI
- **WHEN** se selecciona un archivo con líneas añadidas y eliminadas
- **THEN** el editor de solo lectura distingue las líneas añadidas y eliminadas con decoraciones y signos y conserva la selección del alcance.
