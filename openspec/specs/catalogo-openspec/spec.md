# Lectura de OpenSpec

## Purpose

Entender las capacidades actuales de un proyecto y distinguirlas de propuestas y cambios ya archivados.

## Requirements

### Requirement: Localizar la raíz

Trama debe (SHALL) resolver la raíz al elegir una carpeta dentro de OpenSpec.

#### Scenario: Selección desde una propuesta
- **WHEN** se selecciona openspec/changes/reservar-butacas
- **THEN** se abre el proyecto propietario con sus demás especificaciones.

### Requirement: Separar capacidades y cambios

Trama debe (SHALL) clasificar cambios activos, cambios archivados y documentos vigentes anidados.

#### Scenario: Filtro de especificaciones vigentes
- **WHEN** se elige el filtro Vigentes
- **THEN** se muestran los documentos spec.md de openspec/specs sin mezclar las propuestas.

### Requirement: Recorrer documentos

Trama debe (SHALL) mostrar la propuesta, el diseño, las tareas y los requisitos disponibles.

#### Scenario: Cambio con varios documentos
- **WHEN** una propuesta incluye documentos de varias capacidades
- **THEN** las flechas de la cabecera recorren sus documentos en el panel central.

### Requirement: Leer sin checkout

Trama debe (SHALL) consultar los documentos disponibles en HEAD si falta el árbol local de OpenSpec.

#### Scenario: Repositorio sin árbol de trabajo
- **WHEN** un clon sin copia de trabajo contiene propuestas en el último commit
- **THEN** el usuario puede leerlas sin restaurar archivos ni iniciar ediciones.

### Requirement: Delimitar las filas del catálogo

Trama debe (SHALL) presentar cada entrada de Todas, Cambios y Vigentes en una fila con título destacado, estado en texto, recuento cuando haya tareas y datos de Git agrupados. Debe separar las filas contiguas con un trazo horizontal visible a lo ancho de la tabla, incluso sin foco ni selección.

#### Scenario: Dos entradas con el mismo título
- **WHEN** Todas muestra «plano-de-sala» vigente y un cambio archivado homónimo con cinco tareas completadas
- **THEN** cada fila muestra su propio título en negrita y un separador visible entre ambas permite distinguirlas sin depender del color
- **AND** la primera muestra «Vigente» sin recuento y la segunda «Hecha» con 5/5.

#### Scenario: Fila con más datos que la siguiente
- **WHEN** un cambio con rama sincronizada, fuera de main y con la PR #8 en conflicto precede a otro sin rama propia
- **THEN** la sincronización, la integración, el número y la alerta de conflicto quedan antes del separador
- **AND** «Sin rama propia» aparece bajo el título siguiente o en su columna de Git, dentro de la segunda fila.

#### Scenario: Filtro sin resultados
- **WHEN** el filtro seleccionado carece de entradas
- **THEN** se muestra el mensaje de lista vacía correspondiente sin cabeceras, separadores ni filas seleccionables.

### Requirement: Adaptar la tabla al ancho disponible

Trama debe (SHALL) alinear los campos bajo cabeceras localizadas en la vista amplia y apilarlos en la vista compacta según el espacio disponible en la lista. Ambas disposiciones deben permitir leer todos los campos mediante desplazamiento vertical, sin desplazamiento horizontal ni solapamientos.

#### Scenario: Comparación en vista amplia
- **WHEN** la lista dispone de 76 celdas útiles y muestra entradas con 3/5 tareas, 5/5 tareas y sin tareas
- **THEN** los títulos, estados, tareas y datos de Git se alinean bajo «Especificación», «Estado», «Tareas» y «Git» respectivamente
- **AND** las dos primeras filas muestran junto al recuento una barra parcial y otra completa, y la tercera deja libre el espacio de tareas sin desplazar Git.

#### Scenario: Nombres largos en el lateral
- **WHEN** el panel izquierdo mide 28 o 22 columnas y contiene «gestionar-reservas-entrada» y «gestionar-reservas-salida»
- **THEN** ambos títulos se leen completos en sus propias filas, con el estado debajo y los datos de Git a continuación
- **AND** el recuento se alinea a la derecha junto al estado o pasa entero a la línea siguiente si falta espacio
- **AND** en español y en inglés se siguen leyendo el número y la alerta de una PR en conflicto.

#### Scenario: Redimensionado durante el trabajo
- **WHEN** se estrecha y vuelve a ampliar la lista mientras un agente trabaja en una entrada de título largo
- **THEN** se conservan el filtro, el orden, la entrada abierta y la posición del cursor sobre la misma entrada
- **AND** el indicador animado permanece junto al estado de su fila sin alterar letras del título, cifras ni otras filas.

### Requirement: Reconocer y activar una fila completa

Trama debe (SHALL) distinguir la entrada abierta y el cursor de teclado con marcas visibles que no dependan solo del color. Cada fila debe ofrecer una única parada de navegación y poder activarse desde cualquiera de sus líneas de contenido.

#### Scenario: Explorar sin perder la referencia
- **WHEN** con una especificación abierta se baja una fila con la flecha y se pasa el puntero sobre una tercera
- **THEN** la fila abierta mantiene su marca, la segunda muestra el cursor y el resaltado en toda su altura y la tercera solo recibe el efecto del puntero
- **AND** el documento sigue abierto hasta activar otra fila y al pulsar Intro se activa la segunda.

#### Scenario: Activación desde los detalles
- **WHEN** se pulsa la última línea de Git de una fila de varias líneas
- **THEN** se activa la misma entrada que al pulsar su título o la celda correspondiente del mapa
- **AND** las cabeceras y los separadores no añaden pasos al navegar con las flechas ni entradas al mapa.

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
