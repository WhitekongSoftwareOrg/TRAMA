# Spec Delta

## ADDED Requirements

### Requirement: Limitar la altura del mapa de actividad

Trama debe (SHALL) mostrar como máximo cinco filas de celdas en Actividad. Si el filtro ocupa más filas, el mapa debe permitir recorrerlas todas mediante desplazamiento vertical interno con teclado y rueda del ratón, sin desplazar a la vez la leyenda, el progreso ni las tareas.

#### Scenario: El mapa cabe en cinco filas
- **WHEN** las entradas del filtro ocupan entre una y cinco filas con el ancho disponible
- **THEN** se muestran todas las filas sin reservar filas sobrantes ni ofrecer desplazamiento interno.

#### Scenario: Primera celda de la sexta fila
- **WHEN** caben diez celdas por fila y el filtro pasa de 50 a 51 entradas
- **THEN** el mapa conserva la altura de cinco filas y permite ver la celda 51 al desplazarse hacia abajo y volver a la primera al desplazarse hacia arriba
- **AND** recorrer el mapa sin pulsar ninguna celda conserva la selección y la posición de la leyenda y del progreso.

#### Scenario: Actualización durante la exploración
- **WHEN** se exploran las últimas filas del mapa y se refrescan los estados sin cambiar el orden, la selección ni el ancho
- **THEN** las mismas filas permanecen a la vista.

#### Scenario: Cambio de ancho
- **WHEN** al ensanchar el panel las seis filas del mapa pasan a caber en cinco
- **THEN** se ven todas las celdas, desaparece el desplazamiento interno y se conserva la selección.

## MODIFIED Requirements

### Requirement: Vincular el mapa a la lista

Trama debe (SHALL) representar cada entrada del filtro activo con una celda seleccionable. El mapa debe mantener el orden completo del filtro con independencia de la página visible y sincronizar la selección entre ambas vistas.

#### Scenario: Navegación por la cuadrícula
- **WHEN** se pulsa una celda del mapa de actividad
- **THEN** la selección corresponde al mismo elemento de la lista.

#### Scenario: Salto desde el mapa a otra página
- **WHEN** la lista muestra la primera página y se pulsa la celda 137 después de desplazar el mapa
- **THEN** se muestra la segunda página con la especificación 137 seleccionada y visible en la posición 37 entre las especificaciones de esa página
- **AND** el mapa marca esa celda y el progreso corresponde a la misma especificación.

#### Scenario: Selección desde la lista fuera de las filas visibles
- **WHEN** se selecciona una especificación de la lista cuya celda queda fuera de las filas visibles del mapa
- **THEN** el mapa se desplaza para mostrar y marcar esa celda sin cambiar el filtro ni perder las celdas de otras páginas.
