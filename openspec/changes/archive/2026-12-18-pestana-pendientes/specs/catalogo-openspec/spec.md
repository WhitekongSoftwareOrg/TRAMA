# Pestaña Pendientes

## ADDED Requirements

### Requirement: Filtrar por el estado Pendiente

Trama debe (SHALL) ofrecer la pestaña «Pendientes» («Pending» en inglés) junto a Todas, Cambios y Vigentes. Debe mostrar únicamente las filas de Cambios con estado visible «Pendiente», conservando su orden, formato y navegación. Cada refresco debe aplicar el mismo filtro a la lista y al mapa de actividad.

#### Scenario: Selección en un catálogo mixto
- **WHEN** se abre un proyecto en Todas y se activa Pendientes con clic o teclado
- **THEN** aparecen los cambios pendientes sin tareas definidas o con 0/3 tareas y estado Pendiente
- **AND** quedan fuera las entradas en curso, en revisión, en espera de respuesta, hechas y vigentes
- **AND** al volver a Cambios se recuperan también los cambios excluidos.

#### Scenario: Inicio del trabajo sin marcar tareas
- **WHEN** una de dos filas pendientes pasa a En curso con 0/3 tareas y se refresca el catálogo
- **THEN** Pendientes sigue activa y solo queda la otra fila
- **AND** al pulsar la única celda del mapa se abre esa misma entrada.

#### Scenario: Último resultado retirado
- **WHEN** la última fila deja de estar pendiente y se actualiza la vista
- **THEN** Pendientes permanece activa y muestra «Sin cambios pendientes.» o «No pending changes.» según el idioma
- **AND** no hay cabeceras, separadores, filas ni celdas del mapa seleccionables.

#### Scenario: Panel estrecho en ambos idiomas
- **WHEN** se reduce la lista a 22 columnas y se cambia de español a inglés
- **THEN** los cuatro filtros siguen accesibles sin solaparse y se conserva la selección de Pendientes con su etiqueta localizada.
