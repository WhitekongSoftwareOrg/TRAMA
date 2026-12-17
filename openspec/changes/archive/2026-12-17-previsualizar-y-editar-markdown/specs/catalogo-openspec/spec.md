# Lectura y edición de documentos de OpenSpec

## MODIFIED Requirements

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

## ADDED Requirements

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
