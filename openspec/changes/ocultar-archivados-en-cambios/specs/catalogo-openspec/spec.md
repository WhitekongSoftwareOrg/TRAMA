## MODIFIED Requirements

### Requirement: Incorporar a Vigentes los requisitos del cambio completado

Trama debe (SHALL) comprobar de nuevo las tareas al activar el botón, validar el cambio y archivar únicamente ese cambio con sincronización de sus deltas. Debe reflejar el resultado real en el catálogo sin iniciar una sesión de desarrollo ni realizar operaciones de escritura en Git.

#### Scenario: Cierre de un cambio con varias capacidades
- **WHEN** se activa el botón en un cambio válido con todas sus tareas marcadas que añade una capacidad y modifica otra
- **THEN** sin reiniciar Trama, «Vigentes» muestra la nueva capacidad y la existente actualizada una sola vez, conservando los requisitos y escenarios ajenos al cambio
- **AND** la propuesta sale de «Cambios» y de su mapa, y «Todas» la conserva como «Hecha» con sus tareas y sin el botón
- **AND** al reabrir el proyecto se conserva el resultado y los demás cambios siguen como estaban.

#### Scenario: Plan desactualizado
- **WHEN** se pulsa el botón después de que una edición externa haya dejado una tarea pendiente
- **THEN** Trama cancela el cierre, actualiza el recuento, oculta el botón y mantiene intactas las especificaciones vigentes.

#### Scenario: Validación fallida o conflicto de requisitos
- **WHEN** la validación falla o un delta entra en conflicto con los requisitos vigentes
- **THEN** Trama identifica el problema antes de sobrescribir contenido, conserva el cambio activo y permite volver a intentarlo tras la corrección.

#### Scenario: Fallo durante el archivado
- **WHEN** OpenSpec devuelve un error durante el cierre
- **THEN** Trama informa del fallo y vuelve a leer el catálogo sin anunciar un cierre satisfactorio.

#### Scenario: Doble activación
- **WHEN** se pulsa dos veces el botón antes de que termine el cierre
- **THEN** solo se tramita un archivado para ese cambio.

#### Scenario: Historial separado de la lista de trabajo
- **WHEN** se abre «Cambios» en un proyecto con borradores, cambios activos, propuestas archivadas y capacidades vigentes
- **THEN** solo los borradores y los cambios activos aparecen en la lista y el mapa, aunque sus nombres coincidan con los del historial.

#### Scenario: Cierre de la última propuesta
- **WHEN** se archiva la última propuesta visible en «Cambios» sin borradores
- **THEN** la vista permanece en «Cambios» sin filas ni selección y se puede consultar el archivo desde «Todas».
