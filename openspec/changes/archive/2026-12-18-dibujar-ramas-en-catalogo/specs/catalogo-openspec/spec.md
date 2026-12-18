# Gráfico de ramas en la lista de escritorio

## ADDED Requirements

### Requirement: Dibujar las ramas junto a las filas del escritorio

Solo en el escritorio GPUI, Trama debe (SHALL) dibujar en el margen izquierdo de la lista un gráfico de solo lectura con la base seleccionada y las ramas propias de las entradas visibles. Debe representar las derivaciones verificables entre ellas y distinguir las entradas sin rama. El dibujo pertenece a cada fila y carece de controles propios.

#### Scenario: Dos ramas de una base común
- **WHEN** dos cambios visibles parten de develop, acumulan varios commits y existe otra rama sin especificación
- **THEN** se ven dos bifurcaciones de un mismo tronco alineadas con sus filas, sin nodos de commits, filas de base ni trazos de la rama ajena.

#### Scenario: Especificación recién creada sin rama
- **WHEN** se crea una especificación sin asociarle una rama y se refresca el catálogo
- **THEN** sigue visible una sola vez en Todas y en cada filtro que le corresponda, en su posición habitual, con una marca aislada y con las mismas acciones disponibles
- **AND** si después se le asocia una rama, el gráfico sustituye la marca por el ramal sin duplicar la entrada.

#### Scenario: Entrada externa sin rama
- **WHEN** una vigente creada fuera de Trama comparte título con una propuesta archivada que tiene rama propia
- **THEN** ambas conservan su lugar en Todas y únicamente la propuesta tiene un ramal
- **AND** la vigente muestra una marca aislada también al elegir Vigentes.

#### Scenario: Hija antes que su origen
- **WHEN** B procede de la rama de A y la lista muestra B, C y A en ese orden
- **THEN** un trazo secundario conecta B con A sin atribuir C a esa derivación y se conserva la secuencia B, C, A
- **AND** al filtrar A se indica que el origen de B queda fuera de vista sin añadir A ni simular una salida directa desde la base.

### Requirement: Mostrar la integración de cada rama en el margen

El gráfico de GPUI debe (SHALL) distinguir por forma una rama abierta con trabajo sin integrar en la base seleccionada, una integrada y una cuya integración no se puede verificar. El estado de las tareas, la publicación y la presencia de una solicitud de integración son independientes de esta comparación.

#### Scenario: Trabajo hecho con distinto resultado de integración
- **WHEN** dos propuestas hechas tienen ramas que parten de main y solo la primera está integrada en esa base, aunque ambas estén publicadas
- **THEN** el primer ramal vuelve al tronco y el segundo queda abierto, distinguibles incluso sin color.

#### Scenario: Base distinta del destino de la solicitud
- **WHEN** una rama integrada en main tiene trabajo fuera de develop y se elige develop mientras queda una consulta de main en curso
- **THEN** el gráfico muestra la rama abierta tras verificar develop y conserva ese resultado al llegar la respuesta anterior sin modificar los indicadores de publicación de la fila.

#### Scenario: Información incompleta
- **WHEN** una rama asociada carece de historial suficiente y otra entrada carece de rama
- **THEN** la primera muestra una marca de estado desconocido distinta de la marca sin rama y de ambos estados verificados, sin sugerir una fusión.

### Requirement: Respetar la secuencia y la interacción del catálogo al dibujar

Trama debe (SHALL) ajustar el gráfico de GPUI a las filas que entrega el catálogo después de ordenar, filtrar, buscar y paginar. Debe conservar contenido, selección, navegación, documento y correspondencia con el mapa de actividad según las reglas vigentes.

#### Scenario: Orden de trabajo distinto del historial
- **WHEN** Todas entrega dos pendientes B y D, una hecha G sin integrar y pendiente de subir, y las demás A, C, E y F, con fechas de commits en sentido inverso
- **THEN** la lista y el mapa mantienen B, D, G, A, C, E, F una sola vez y cada marca corresponde a su entrada.

#### Scenario: Búsqueda y paginación
- **WHEN** una búsqueda devuelve 101 entradas con coincidencias por nombre antes que por contenido y se pasa a la segunda página
- **THEN** solo se dibuja la entrada 101 en esa página y al volver se recuperan las mismas 100 primeras en su orden
- **AND** al cambiar a una subpestaña de Cambios o a Pendientes solo se dibujan las filas del nuevo resultado en su orden habitual.

#### Scenario: Panel estrecho y selección
- **WHEN** se estrecha el panel con un título largo y se pulsa el margen de esa fila
- **THEN** el dibujo permanece alineado sin tapar título ni estado y se obtiene la misma selección y lectura que al pulsar el título
- **AND** el teclado recorre la fila en una sola parada y un refresco exclusivo del gráfico conserva el documento abierto.
