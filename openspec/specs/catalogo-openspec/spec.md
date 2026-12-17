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
