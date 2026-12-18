## MODIFIED Requirements

### Requirement: Editar el Markdown del documento abierto

En terminal, Trama debe (SHALL) ofrecer el botón «Editar» en la barra del documento para abrir el texto fuente completo en un editor multilínea dentro de la terminal. En GPUI los documentos se muestran directamente en el editor sin botón Editar. La edición manual debe estar disponible para archivos locales editables de cambios activos y especificaciones vigentes, con controles de teclado y ratón en el idioma de la interfaz.

#### Scenario: Edición de un requisito de un cambio activo
- **WHEN** se abre el segundo de dos documentos de requisitos y en terminal se activa «Editar» con un clic o con Intro sobre el botón
- **THEN** el editor recibe el foco y muestra el Markdown de ese segundo documento con sus marcadores, líneas en blanco y sangría originales
- **AND** escribir «m», pulsar Intro y pegar otra línea modifica únicamente el borrador, sin iniciar un agente, abrir otra aplicación ni escribir en disco.

#### Scenario: Edición manual y modificación asistida
- **WHEN** se consulta una especificación vigente local con permisos de escritura
- **THEN** el editor permite corregir directamente su archivo y muestra qué archivo se va a editar
- **AND** «Modificar» o M desde la previsualización conserva el flujo del agente para proponer un cambio con las diferencias.

#### Scenario: Documentos protegidos y ausencia de archivo
- **WHEN** se consulta un cambio archivado, un documento de HEAD sin copia local o un archivo sin permiso de escritura
- **THEN** se conserva la previsualización del contenido disponible sin habilitar la edición ni restaurar archivos
- **AND** si todavía no hay documento, el mensaje de espera tampoco se puede editar.

#### Scenario: Interfaz en inglés
- **WHEN** se abre un documento editable con la interfaz en inglés y se accede al editor
- **THEN** se ofrecen «Save» y «Cancel» y se conserva el idioma original del documento.

### Requirement: Guardar o descartar la edición manual

Trama debe (SHALL) escribir solo al elegir «Guardar» y únicamente en el archivo abierto en su copia de trabajo. Tras guardar o cancelar, debe volver en terminal a la previsualización y en GPUI al editor integrado del mismo documento y conservar la selección. Los cambios pendientes deben quedar protegidos frente a salidas involuntarias.

#### Scenario: Guardar en la copia seleccionada
- **WHEN** existen dos copias de la misma propuesta y se cambia `# Reservas` por `# Butacas` en la copia de la rama del cambio y se pulsa «Guardar»
- **THEN** la vista muestra el título «Butacas» y al reabrir el editor aparece `# Butacas`
- **AND** solo cambia esa línea en el archivo de la rama y la copia del proyecto original queda intacta.

#### Scenario: Cancelar una corrección
- **WHEN** se modifica una lista y se pulsa «Cancelar» y se confirma el descarte
- **THEN** se vuelve a ver la lista guardada sin haber escrito en el archivo.

#### Scenario: Salida accidental con cambios pendientes
- **WHEN** se intenta cambiar de documento, cerrar la pestaña o salir de Trama con cambios sin guardar
- **THEN** se puede seguir editando con el borrador intacto y la salida no descarta ni guarda cambios sin una decisión explícita.

### Requirement: Alternar entre la lista y el árbol Git

En terminal, Trama debe (SHALL) abrir cada proyecto nuevo en la lista y ofrecer en el propio panel un botón accesible por teclado y ratón que indique la vista de destino. Al alternar debe sustituir una vista por la otra en el mismo espacio y conservar el contexto de lectura por pestaña.

En escritorio GPUI se debe conservar la lista sin ofrecer el árbol Git. Los escenarios siguientes de árbol corresponden al modo terminal.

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

En terminal, Trama debe (SHALL) dibujar un árbol de solo lectura con la base seleccionada, las ramas locales y sus conexiones de historial verificables. Debe identificar las especificaciones asociadas de todo el proyecto con independencia del filtro, la búsqueda y la página de la lista.

En escritorio GPUI se debe conservar la lista sin ofrecer el árbol Git. Los escenarios siguientes de árbol corresponden al modo terminal.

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

### Requirement: Distinguir la integración en la base del árbol

En terminal, Trama debe (SHALL) identificar la base elegida y mostrar para cada rama comparada «Integrada», «Sin integrar» o «Sin verificar» según la evidencia disponible sobre su trabajo actual. Debe renovar la comparación al abrir el árbol, al actualizar el catálogo o al cambiar la base.

En escritorio GPUI se debe conservar la lista sin ofrecer el árbol Git. Los escenarios siguientes de árbol corresponden al modo terminal.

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
