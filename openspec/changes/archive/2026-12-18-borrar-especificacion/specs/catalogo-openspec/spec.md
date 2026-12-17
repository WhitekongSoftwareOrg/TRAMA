# Borrado desde el catálogo

## ADDED Requirements

### Requirement: Confirmar el borrado de la entrada abierta

Trama debe (SHALL) ofrecer «Borrar» por teclado y ratón en el detalle de cambios activos y especificaciones vigentes locales editables. Antes de borrar debe identificar el tipo, nombre, copia de trabajo y ruta, explicar el alcance y solicitar confirmación explícita en el idioma de la interfaz.

#### Scenario: Confirmación desde un documento de la propuesta
- **WHEN** se lee el diseño de un cambio activo y se pulsa «Borrar» con el cursor de la lista sobre otra fila
- **THEN** el diálogo identifica el cambio abierto y advierte que se eliminará toda su carpeta, incluidos los archivos sin seguimiento, sin opción de deshacer en Trama
- **AND** «Cancelar» tiene el foco inicial y todavía no se ha eliminado nada.

#### Scenario: Cancelación en inglés
- **WHEN** se activa «Delete» con Intro sobre una especificación vigente y se pulsa Esc o se elige «Cancel»
- **THEN** se cierra el diálogo en inglés y se mantienen los archivos, la selección y el documento abierto.

#### Scenario: Entradas protegidas
- **WHEN** se abre una propuesta archivada, un borrador sin carpeta, una entrada de solo lectura de HEAD o un destino sin permisos de escritura
- **THEN** el borrado no está habilitado y no se restauran archivos.

### Requirement: Limitar la eliminación al destino confirmado

Trama debe (SHALL) eliminar exclusivamente la carpeta completa del cambio activo confirmado o el archivo `spec.md` vigente confirmado en la copia indicada. Debe conservar el historial, las sesiones, las ramas y las demás copias sin archivar, sincronizar deltas ni ejecutar operaciones de escritura en Git.

#### Scenario: Descartar un cambio con tareas incompletas
- **WHEN** se confirma el borrado de `openspec/changes/reservas` con 1/3 tareas
- **THEN** desaparece la carpeta con los metadatos, propuesta, diseño, tareas, deltas y demás archivos
- **AND** se conservan la capacidad vigente, el cambio archivado homónimo y el cambio de otra copia.

#### Scenario: Retirar una capacidad con descendientes
- **WHEN** el diálogo indica que solo se eliminará `openspec/specs/ventas/spec.md` y se confirma
- **THEN** desaparece ese archivo y se conservan `ventas/notas.md`, `ventas/pagos/spec.md` y las propuestas que contienen deltas de ventas.

### Requirement: Proteger el destino y el trabajo en curso

Trama debe (SHALL) verificar al confirmar que el destino sigue siendo el mismo, editable, seguro y sin modificaciones desde el aviso. Debe impedir el borrado si la entrada tiene una edición sin guardar, un agente trabajando o un cierre en curso, e indicar la causa del bloqueo.

#### Scenario: Cambio externo durante el diálogo
- **WHEN** antes de confirmar se modifica un delta, aparece otro archivo en la propuesta, desaparece el destino o se pierde el permiso de escritura
- **THEN** se cancela la operación sin borrar ni recrear archivos y se avisa de que hay que revisar de nuevo el destino.

#### Scenario: Ruta insegura
- **WHEN** un enlace simbólico sustituye una carpeta de la ruta o el archivo vigente antes de confirmar
- **THEN** se rechaza la operación sin seguir el enlace ni eliminarlo.

#### Scenario: Actividad en otra pestaña
- **WHEN** otra pestaña tiene un borrador sin guardar, un turno de agente activo o un archivado en curso sobre la misma entrada de la misma copia
- **THEN** Trama impide borrar esa entrada y conserva el borrador o la operación en curso.

### Requirement: Reflejar el resultado del borrado en el catálogo

Trama debe (SHALL) actualizar el catálogo, el mapa y el lector tras el intento sin reiniciar, conservando el filtro, la subpestaña y la búsqueda. Solo debe anunciar el éxito cuando haya eliminado el destino completo.

#### Scenario: Último resultado de una búsqueda
- **WHEN** se elimina la única coincidencia de una búsqueda en Vigentes
- **THEN** se muestra el estado sin coincidencias, sin celdas ni documento residual
- **AND** al limpiar la búsqueda y al reabrir el proyecto la entrada eliminada sigue ausente.

#### Scenario: Quedan otras entradas
- **WHEN** se borra la única fila de la segunda página de 101 resultados
- **THEN** se vuelve a la primera página con 100 filas, el mapa correspondiente y una selección válida cuyo documento sustituye al eliminado.

#### Scenario: Fallo del sistema de archivos
- **WHEN** el sistema devuelve un error durante el borrado
- **THEN** Trama identifica la ruta afectada y el motivo en el idioma activo, vuelve a leer el estado real y no anuncia éxito.
