# Spec Delta

## MODIFIED Requirements

### Requirement: Conmutar entre copias

Trama debe (SHALL) permitir elegir la raíz de la rama o la del proyecto original. Trama debe (SHALL) mostrar las pestañas Rama y Proyecto con la raíz actual seleccionada y permitir elegir directamente cada raíz disponible.

#### Scenario: Inspección de un worktree
- **WHEN** se selecciona una especificación con copia aislada
- **THEN** el árbol parte de la rama y el control Proyecto permite consultar la raíz original.

#### Scenario: Elegir una raíz de forma directa
- **WHEN** con una copia aislada se pulsa Proyecto dos veces y después Rama
- **THEN** el árbol muestra la raíz original tras ambas pulsaciones en Proyecto y vuelve a la copia aislada al pulsar Rama
- **AND** la pestaña activa coincide en todo momento con la raíz del árbol y ninguna pulsación abre un archivo externo.

#### Scenario: Explorar sin copia aislada
- **WHEN** se abre Archivos con F7 sin una rama asociada
- **THEN** Proyecto aparece activa y Rama se muestra deshabilitada
- **AND** intentar activar Rama mantiene la raíz del proyecto y no crea una copia.
