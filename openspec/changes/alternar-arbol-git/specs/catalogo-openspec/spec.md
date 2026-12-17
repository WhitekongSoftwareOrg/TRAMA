# Árbol Git del catálogo

## ADDED Requirements

### Requirement: Alternar entre la lista y el árbol Git

Trama debe (SHALL) abrir cada proyecto nuevo en la lista y ofrecer en el propio panel un botón accesible por teclado y ratón que indique la vista de destino. Al alternar debe sustituir una vista por la otra en el mismo espacio y conservar el contexto de lectura por pestaña.

#### Scenario: Ida y vuelta desde la segunda página
- **WHEN** se pulsa «Árbol Git» en la segunda página de Cambios con una búsqueda activa, un diseño abierto y el cursor en otra fila
- **THEN** el árbol sustituye a la lista, sus filtros, búsqueda y paginación, el mapa de la lista queda inactivo y el diseño sigue abierto
- **AND** al activar «Especificaciones» con Intro se recuperan filtro, consulta, página, desplazamiento, cursor, mapa y documento si los datos siguen iguales.

#### Scenario: Actualización mientras se consulta el árbol
- **WHEN** desaparece la única coincidencia de la segunda página durante la consulta del árbol y se vuelve a la lista
- **THEN** se aplica la búsqueda al catálogo actualizado y se muestra la primera página con una selección válida y el mapa correspondiente.

#### Scenario: Dos proyectos abiertos
- **WHEN** se deja el primero en el árbol, se abre otro proyecto y se vuelve al primero
- **THEN** el segundo empieza en su lista y el primero recupera su árbol sin mezclar ramas ni documentos.

#### Scenario: Panel compacto
- **WHEN** se alternan las vistas en un panel de 22 columnas en español y en inglés
- **THEN** el botón muestra «Árbol Git» o «Especificaciones» y «Git tree» o «Specifications» respectivamente, sin solapar los controles
- **AND** se pueden leer nombres largos y estados traducidos mediante desplazamiento vertical sin depender del color.

### Requirement: Representar ramas y especificaciones en el historial

Trama debe (SHALL) dibujar un árbol de solo lectura con la base seleccionada, las ramas locales y sus conexiones de historial verificables. Debe identificar las especificaciones asociadas de todo el proyecto con independencia del filtro, la búsqueda y la página de la lista.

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

### Requirement: Distinguir la integración en la base del árbol

Trama debe (SHALL) identificar la base elegida y mostrar para cada rama comparada «Integrada», «Sin integrar» o «Sin verificar» según la evidencia disponible sobre su trabajo actual. Debe renovar la comparación al abrir el árbol, al actualizar el catálogo o al cambiar la base.

#### Scenario: Publicación y tareas independientes de la integración
- **WHEN** una rama limpia apunta a un antepasado de la base y otra publicada tiene un commit posterior a la bifurcación que sigue fuera de la base
- **THEN** la primera aparece «Integrada» y la segunda «Sin integrar» aunque ambas especificaciones estén hechas.

#### Scenario: Integración con cambio de hash
- **WHEN** la base contiene el commit de fusión confirmado para la revisión exacta de una rama limpia tras un squash
- **THEN** aparece «Integrada» aunque el hash original quede fuera del historial de la base
- **AND** si se añade trabajo local pendiente, al refrescar aparece «Sin integrar».

#### Scenario: Cambio de base con respuesta tardía
- **WHEN** una revisión está en main y fuera de develop y se cambia la base de main a develop mientras sigue en curso la consulta anterior
- **THEN** el árbol identifica develop y muestra «Sin integrar» incluso después de llegar la respuesta de main
- **AND** la lista conserva su indicación de integración en main.

#### Scenario: Historial incompleto
- **WHEN** faltan objetos necesarios para comparar una rama
- **THEN** aparece «Sin verificar» sin inventar conexiones y las demás ramas comprobables conservan sus estados.

#### Scenario: Proyecto sin historial disponible
- **WHEN** se abre el árbol en una carpeta sin Git, en un repositorio sin commits o cuando falla la lectura del repositorio
- **THEN** se explica la situación en el idioma activo y se puede volver a la lista con el mismo botón.
