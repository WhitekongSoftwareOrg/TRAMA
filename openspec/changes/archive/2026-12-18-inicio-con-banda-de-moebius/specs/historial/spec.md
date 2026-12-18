## ADDED Requirements

### Requirement: Buscar sesiones desde el panel de escritorio

Trama debe (SHALL) mostrar bajo los proyectos de Inicio de escritorio las sesiones recientes y un campo independiente que filtre el historial local completo con los criterios de texto de F3. Debe permitir reanudar la fila elegida con las mismas reglas de recuperación que F3.

#### Scenario: Encontrar una sesión anterior a los recientes
- **WHEN** hay seis conversaciones más nuevas que «Revisión» del proyecto Lumbre y se escribe «revision LUMBRE» en el buscador inferior
- **THEN** la conversación antigua aparece en el panel sin abrir otro diálogo y sin cambiar la consulta ni la selección de carpetas
- **AND** al activarla con Intro o con el ratón se recupera esa conversación y, si sigue viva, se enfoca su terminal sin duplicarla.

#### Scenario: Limpiar una consulta sin coincidencias
- **WHEN** se introduce una consulta sin resultados y se pulsa Intro en el campo de sesiones
- **THEN** se indica que no hay coincidencias y no se abre ningún proyecto ni sesión
- **AND** al borrar la consulta vuelve la lista de recientes en su orden original.

#### Scenario: Consultar el historial aparte
- **WHEN** se abre F3 desde el buscador inferior, se cambia el filtro de cliente y se cierra sin elegir sesión
- **THEN** el foco vuelve al buscador de Inicio con su consulta y resultados anteriores.
