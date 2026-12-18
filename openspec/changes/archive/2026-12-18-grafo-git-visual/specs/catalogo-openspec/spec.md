## MODIFIED Requirements

### Requirement: Representar ramas y especificaciones en el historial

Trama debe (SHALL) dibujar un árbol de solo lectura con la base seleccionada, las ramas locales y sus conexiones de historial verificables mediante carriles continuos, nodos de commit y etiquetas de rama junto al asunto. Debe identificar las especificaciones asociadas de todo el proyecto con independencia del filtro, la búsqueda y la página de la lista.

#### Scenario: Bifurcación y fusión
- **WHEN** de un mismo commit parten dos ramas de cambios y solo una vuelve a la base mediante un commit de fusión
- **THEN** se ve el origen común, la conexión de regreso de la rama fusionada y la línea abierta de la otra
- **AND** cada rama muestra su nombre y el cambio correspondiente, aunque se llegara desde una búsqueda sin resultados.

#### Scenario: Asociaciones ausentes
- **WHEN** hay una rama local sin vínculo, un cambio archivado con rama y una capacidad vigente homónima sin rama
- **THEN** se identifica la primera como «Sin especificación», se vincula la rama del cambio solo al archivado y se muestra la vigente en «Sin rama propia».

#### Scenario: Consulta sin efectos sobre Git
- **WHEN** se abre, recorre y cierra el árbol con archivos locales modificados
- **THEN** permanecen iguales la rama activa, las referencias, el índice, los archivos y los directorios de trabajo.

#### Scenario: Seguir una rama visualmente
- **WHEN** se consulta una fusión con commits en dos ramas
- **THEN** se pueden seguir las líneas de ambas ramas desde el nodo de fusión hasta el origen común sin buscar referencias numéricas
- **AND** las ramas que apuntan a la misma revisión comparten nodo y conservan sus nombres y estados.

#### Scenario: Ampliar el historial
- **WHEN** se amplía el gráfico en una terminal de 120 columnas
- **THEN** se leen los carriles, el asunto de cada commit visible, su autor, fecha y hash abreviado en columnas alineadas
- **AND** al reducirlo se recupera el documento abierto sin modificar el repositorio.
