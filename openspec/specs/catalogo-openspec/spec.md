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

Trama debe (SHALL) mostrar la propuesta, el diseño, las tareas y los requisitos disponibles. Cada documento debe abrirse por defecto en una previsualización de Markdown en el panel central de la terminal, con texto seleccionable y desplazamiento vertical.

#### Scenario: Cambio con varios documentos
- **WHEN** una propuesta incluye documentos de varias capacidades
- **THEN** las flechas de la cabecera recorren sus documentos en el panel central.

#### Scenario: Lectura con formato desde el primer momento
- **WHEN** se abre una especificación con el encabezado `# Reservas`, una lista con `**Fecha**` y un bloque de código
- **THEN** se ve «Reservas» como título y «Fecha» destacada en una viñeta, sin mostrar los marcadores de título ni de negrita
- **AND** el bloque conserva sus líneas y sangría, incluidos los caracteres Markdown literales del ejemplo.

#### Scenario: Navegación y copia desde la previsualización
- **WHEN** se pasa con la flecha de la propuesta a un requisito y se pulsa «Copiar»
- **THEN** el requisito aparece con formato y el portapapeles recibe su Markdown original con los marcadores
- **AND** recorrer y copiar los documentos deja intactos los archivos.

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

### Requirement: Editar el Markdown del documento abierto

Trama debe (SHALL) ofrecer el botón «Editar» en la barra del documento para abrir el texto fuente completo en un editor multilínea dentro de la terminal. La edición manual debe estar disponible para archivos locales editables de cambios activos y especificaciones vigentes, con controles de teclado y ratón en el idioma de la interfaz.

#### Scenario: Edición de un requisito de un cambio activo
- **WHEN** se abre el segundo de dos documentos de requisitos y se activa «Editar» con un clic o con Intro sobre el botón
- **THEN** el editor recibe el foco y muestra el Markdown de ese segundo documento con sus marcadores, líneas en blanco y sangría originales
- **AND** escribir «m», pulsar Intro y pegar otra línea modifica únicamente el borrador, sin iniciar un agente, abrir otra aplicación ni escribir en disco.

#### Scenario: Edición manual y modificación asistida
- **WHEN** se consulta una especificación vigente local con permisos de escritura
- **THEN** «Editar» permite corregir directamente su archivo y muestra qué archivo se va a editar
- **AND** «Modificar» o M desde la previsualización conserva el flujo del agente para proponer un cambio con las diferencias.

#### Scenario: Documentos protegidos y ausencia de archivo
- **WHEN** se consulta un cambio archivado, un documento de HEAD sin copia local o un archivo sin permiso de escritura
- **THEN** se conserva la previsualización del contenido disponible sin habilitar la edición ni restaurar archivos
- **AND** si todavía no hay documento, el mensaje de espera tampoco se puede editar.

#### Scenario: Interfaz en inglés
- **WHEN** se abre un documento editable con la interfaz en inglés y se activa «Edit»
- **THEN** se ofrecen «Save» y «Cancel» y se conserva el idioma original del documento.

### Requirement: Guardar o descartar la edición manual

Trama debe (SHALL) escribir solo al elegir «Guardar» y únicamente en el archivo abierto en su copia de trabajo. Tras guardar o cancelar, debe volver a la previsualización del mismo documento y conservar la selección. Los cambios pendientes deben quedar protegidos frente a salidas involuntarias.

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

### Requirement: Proteger la edición ante cambios externos y errores

Trama debe (SHALL) conservar el borrador durante los refrescos y evitar sobrescribir un documento que haya cambiado o desaparecido desde que comenzó la edición. Si no puede guardar, debe explicar el motivo y mantener el texto disponible para copiarlo o reintentar.

#### Scenario: Escritura de otro proceso
- **WHEN** un agente cambia el archivo durante la edición, se refresca el catálogo y se pulsa «Guardar»
- **THEN** se avisa del conflicto, se conserva el borrador en el editor y se mantiene intacta la versión del agente
- **AND** al descartar el borrador se previsualiza la versión del agente.

#### Scenario: Error de escritura o pérdida del destino
- **WHEN** se pulsa «Guardar» después de perder el permiso de escritura o de que se retire el archivo
- **THEN** se informa del fallo en el idioma activo y se conserva el borrador sin truncar, recrear ni sustituir el archivo por otro.
### Requirement: Buscar en la lista de especificaciones

Trama debe (SHALL) ofrecer un campo de búsqueda en la lista del proyecto abierto. Al editar la consulta, debe mostrar solo las entradas del filtro activo cuyo nombre visible o alguno de sus documentos disponibles contenga el texto literal buscado, sin distinguir mayúsculas de minúsculas e ignorando los espacios al principio y al final de la consulta.

#### Scenario: Coincidencia parcial en el nombre
- **WHEN** se escribe «  PAGO  » en Vigentes y la lista contiene `ventas/pagos` y `envios`, con documentos que no mencionan «pago»
- **THEN** solo aparece `ventas/pagos` sin necesidad de confirmar la consulta.

#### Scenario: Coincidencia en un documento sin abrir
- **WHEN** se busca «reserva previa» en Todas y cinco entradas distintas contienen esa frase únicamente en su especificación vigente, propuesta, diseño, plan de tareas o requisito anidado de un cambio, respectivamente
- **THEN** se muestran las cinco entradas aunque esos documentos no se hayan abierto.

#### Scenario: Cambio del filtro con una consulta activa
- **WHEN** «entrega» coincide con una especificación vigente, un cambio activo y uno archivado, y se pasa de Todas a Cambios
- **THEN** se mantiene la consulta y solo aparecen los dos cambios
- **AND** al pasar a Vigentes solo aparece la especificación vigente.

#### Scenario: Consulta en modo de solo lectura
- **WHEN** la consulta coincide únicamente con el contenido de un documento disponible en HEAD en un proyecto sin copia de trabajo
- **THEN** la entrada aparece y se puede leer sin restaurar archivos ni habilitar la edición.

### Requirement: Priorizar coincidencias por nombre

Trama debe (SHALL) mostrar primero las entradas cuyo nombre visible coincida y después las que coincidan solo por contenido. Cada entrada debe aparecer una sola vez y conservar su orden relativo dentro de su grupo según la lista sin búsqueda del filtro activo.

#### Scenario: Prioridad y desempate con varias coincidencias
- **WHEN** la lista inicial contiene en orden `cobros`, `pago-movil`, `pedidos` y `validar-pago`, y se busca «pago»
- **AND** el texto aparece en varios documentos de `cobros` y `pago-movil`, en el contenido de `pedidos` y solo en el nombre de `validar-pago`
- **THEN** la lista muestra exactamente `pago-movil`, `validar-pago`, `cobros` y `pedidos`, en ese orden.

### Requirement: Navegar por los resultados de la búsqueda

Trama debe (SHALL) mantener la selección, el lector y el mapa de actividad asociados a los resultados visibles y permitir recuperar la lista completa del filtro activo desde el buscador.

#### Scenario: Selección que deja de coincidir
- **WHEN** una consulta excluye la entrada seleccionada y deja dos resultados
- **THEN** se selecciona el primero y el lector muestra su documento disponible
- **AND** al pulsar la segunda celda del mapa se selecciona y se abre el segundo resultado de la lista.

#### Scenario: Ningún resultado
- **WHEN** la consulta no coincide con ninguna entrada de una lista con datos
- **THEN** se indica que no hay coincidencias, el campo sigue editable y no quedan filas, celdas ni documentos de la selección anterior visibles.

#### Scenario: Recuperación de la lista
- **WHEN** se borra la consulta o se dejan únicamente espacios
- **THEN** vuelven todas las entradas del filtro activo en su orden original y el mapa vuelve a corresponder a esa lista.
