# Pestañas y distribución

## MODIFIED Requirements

### Requirement: Cambiar de pestaña

Trama debe (SHALL) ofrecer controles equivalentes por teclado y ratón. Desde Inicio, cualquier proyecto o una sesión libre debe poder abrirse o recuperarse una única pestaña global «Tareas programadas», incluso sin proyecto activo y en ventanas estrechas.

#### Scenario: Reapertura de la misma ruta
- **WHEN** la persona pulsa Ctrl+T y selecciona un proyecto ya abierto
- **THEN** se activa la pestaña existente del proyecto.

#### Scenario: Acceso permanente a las tareas
- **WHEN** se abre «Tareas programadas» con el ratón desde Inicio y se vuelve a solicitar con el teclado desde un proyecto y desde una sesión libre
- **THEN** se activa la misma pestaña con su filtro de búsqueda, su listado actualizado y la acción «Programar tarea»
- **AND** al regresar al proyecto se conserva su selección y al regresar a la sesión se recupera el mismo proceso.

#### Scenario: Acceso en una terminal estrecha
- **WHEN** se reduce la terminal a 48 columnas con varias pestañas abiertas
- **THEN** el acceso a «Tareas programadas» sigue disponible por teclado y ratón sin solapar los demás controles
- **AND** se puede volver al contexto anterior sin cerrar la conversación activa.
