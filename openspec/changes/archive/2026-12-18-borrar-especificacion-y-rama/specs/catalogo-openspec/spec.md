## MODIFIED Requirements

### Requirement: Confirmar el borrado de la entrada abierta

Trama debe (SHALL) ofrecer «Borrar» por teclado y ratón en el detalle de borradores, cambios activos, propuestas archivadas y especificaciones vigentes locales con permisos de escritura. Antes de borrar debe identificar el tipo, nombre, copia de trabajo y ruta, explicar el alcance y solicitar confirmación explícita en el idioma de la interfaz.

#### Scenario: Confirmación desde un documento de la propuesta
- **WHEN** se lee el diseño de un cambio activo y se pulsa «Borrar» con el cursor de la lista sobre otra fila
- **THEN** el diálogo identifica el cambio abierto y advierte que se eliminará toda su carpeta, incluidos los archivos sin seguimiento, sin opción de deshacer en Trama
- **AND** «Cancelar» tiene el foco inicial y todavía no se ha eliminado nada.

#### Scenario: Cancelación en inglés
- **WHEN** se activa «Delete» con Intro sobre una especificación vigente y se pulsa Esc o se elige «Cancel»
- **THEN** se cierra el diálogo en inglés y se mantienen los archivos, la selección y el documento abierto.

#### Scenario: Entradas protegidas
- **WHEN** se abre una entrada de solo lectura de HEAD o un destino sin permisos de escritura
- **THEN** el borrado no está habilitado y no se restauran archivos.

### Requirement: Borrar un borrador local

Trama debe (SHALL) permitir quitar del catálogo local un borrador sin sesión desde «Cambios» → «Todos», con confirmación explícita y sin eliminar archivos y retirando la rama administrada verificada si es seguro.

#### Scenario: Confirmar el borrado de un borrador
- **WHEN** se abre un borrador sin sesión y se confirma «Borrar»
- **THEN** desaparece el registro local y no vuelve al reiniciar Trama
- **AND** se conservan la copia de trabajo, los archivos y el historial de sesiones. Se retira la rama identificada en el aviso.

#### Scenario: Conservar el borrador o la propuesta
- **WHEN** se cancela el diálogo, hay una sesión asociada abierta o aparece una propuesta en la copia antes de confirmar
- **THEN** Trama conserva el registro y sus archivos.

#### Scenario: Varias propuestas posibles
- **WHEN** la clave identifica una rama integrada y varias carpetas podrían corresponder al borrador
- **THEN** el aviso explica que se retirarán el registro y la rama, conservando todas las carpetas
- **AND** si cambia la lista antes de confirmar se cancela el borrado.

### Requirement: Limitar la eliminación al destino confirmado

Trama debe (SHALL) borrar solo la carpeta activa o archivada o el archivo `spec.md` confirmado. Debe conservar el desarrollo, historial, sesiones y copias. Debe retirar la rama administrada y la remota identificadas en el aviso. Si la ruta está en main, debe advertir de la publicación y exigir confirmación de la subida. Debe bloquear el borrado si hay desarrollo sin integrar o no puede validar la asociación.

#### Scenario: Descartar un cambio con tareas incompletas
- **WHEN** se confirma el borrado de `openspec/changes/reservas` con 1/3 tareas
- **THEN** desaparece la carpeta con los metadatos, propuesta, diseño, tareas, deltas y demás archivos
- **AND** se conservan la capacidad vigente, el cambio archivado homónimo y el cambio de otra copia.

#### Scenario: Retirar una capacidad con descendientes
- **WHEN** el diálogo indica que solo se eliminará `openspec/specs/ventas/spec.md` y se confirma
- **THEN** desaparece ese archivo y se conservan `ventas/notas.md`, `ventas/pagos/spec.md` y las propuestas que contienen deltas de ventas.

#### Scenario: Retirar un archivo histórico
- **WHEN** dos carpetas de archivo tienen el mismo nombre de cambio y distinta fecha
- **THEN** solo se elimina la carpeta fechada confirmada.

#### Scenario: Publicación en main
- **WHEN** se pulsa «Borrar y subir a main» tras revisar la ruta, la rama y el remoto
- **THEN** el commit publicado contiene únicamente la eliminación documental y el código se conserva
- **AND** si el remoto rechaza el envío atómico se conservan los documentos y la rama local.

#### Scenario: Desarrollo exclusivo
- **WHEN** la rama contiene commits de desarrollo fuera de main o modificaciones locales en archivos versionados
- **THEN** Trama explica el bloqueo y conserva los archivos y las referencias.
