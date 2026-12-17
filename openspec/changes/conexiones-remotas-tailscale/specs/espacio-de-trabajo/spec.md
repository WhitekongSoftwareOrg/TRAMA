# Pestañas y distribución

## MODIFIED Requirements

### Requirement: Adaptar las barras al espacio

Trama debe (SHALL) dar acceso a las barras ocultas en ventanas estrechas. La barra superior debe ofrecer Conexiones desde el inicio, los proyectos y las sesiones libres, con un control compacto cuando falte espacio.

#### Scenario: Explorador en una sola columna
- **WHEN** la vista principal carece de espacio para el explorador y se pulsa F7
- **THEN** el explorador ocupa la vista y Esc permite volver.

#### Scenario: Acceso global a las conexiones
- **WHEN** se activa Conexiones con el teclado o el ratón desde la barra superior
- **THEN** se abre el panel de conexiones de la instancia en el idioma seleccionado, español o inglés
- **AND** Esc devuelve el foco a la vista anterior sin cambiar la pestaña ni la selección.

#### Scenario: Barra superior estrecha con una base Git
- **WHEN** se reduce de 110 a 48 columnas la terminal con un proyecto editable y un nombre de rama largo
- **THEN** se puede seguir abriendo Conexiones desde la barra superior sin solapar los controles de base, actualización o ajustes.
