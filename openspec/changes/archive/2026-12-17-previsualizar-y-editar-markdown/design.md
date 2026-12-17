# Edición de Markdown en el lector de Trama

## Context

`Spec.documents()` enumera las rutas del documento vigente o de los artefactos de un cambio. El catálogo puede obtenerlos del proyecto, de una copia de trabajo aislada o de una instantánea de Git. En `panel/app.py`, el refresco periódico vuelve a consultar el catálogo y el lector identifica el documento por su posición. Esa posición puede cambiar si un agente añade un artefacto.

`Document` en `panel/widgets.py` conserva la fuente para «Copiar» y genera texto seleccionable con Rich al variar el ancho. La lectura local de `panel/specs.py` limita la entrada a 500 000 caracteres, sustituye caracteres inválidos y devuelve texto vacío ante errores. Esas condiciones impiden usar la vista como origen fiable para escribir.

## Goals / Non-Goals

**Objetivos**

- Separar la previsualización, el borrador y la versión en disco, manteniendo el foco y el destino correctos.
- Permitir una corrección local aunque no haya un agente instalado y mantener en marcha las sesiones existentes.

**Fuera de alcance**

- Editor general de archivos, vista dividida en vivo, autoguardado, fusión automática y persistencia de borradores entre reinicios.
- Generación de propuestas, validación automática, sincronización o archivado al guardar.

## Decisions

### Mantener el lector y abrir un editor de Textual

Conservar `Document` como vista inicial y añadir «Editar» junto a «Copiar» en la barra del documento. Darle una acción distinta de `edit`, reservada a «Modificar» con agente. Abrir una pantalla modal con un `TextArea` enfocado, la ruta relativa al proyecto o a la copia activa y controles localizados para guardar y cancelar. Una pantalla modal aprovecha el patrón de `NewSpec` y evita que las letras activen acciones de la lista. Un editor externo obligaría a gestionar otro proceso y el retorno a la terminal.

Mantener las funciones de selección, copia y pegado de `panel/clipboard.py`. Impedir que los atajos globales de cambio de contexto atraviesen el editor. Si una acción pudiera cerrar la edición con cambios pendientes, ofrecer seguir editando o confirmar el descarte. Cancelar sin cambios vuelve directamente al lector.

### Vincular el borrador al archivo completo

Al abrir, comprobar que el elemento es local, vigente o de un cambio activo, que el documento pertenece a la entrada y que es un archivo regular editable dentro de la raíz correspondiente. Indicar en el editor si se está corrigiendo directamente una especificación vigente. «Modificar» seguirá pidiendo una propuesta nueva para esa misma especificación.

Leer el archivo completo en UTF-8 estricto y conservar su contenido inicial, ruta, raíz y clave de entrada. Si falla la lectura, informar del error sin abrir un borrador vacío. Mantener el borrador en memoria separado del lector. Derivarlo del texto presentado perdería marcadores y podría truncar el documento. El sondeo puede seguir actualizando el catálogo y el progreso sin reemplazar el borrador ni redirigirlo al documento que ocupe ahora su posición.

### Guardar de forma explícita y volver a leer

Antes de sustituir el archivo, volver a comprobar la identidad del destino, su pertenencia a la copia, los permisos y el contenido frente a la versión inicial. Si hay discrepancias, detener el guardado y mantener el editor abierto para copiar el borrador o cancelar. Evitar la escritura directa que truncaría el original ante un fallo. Preparar un temporal en el mismo directorio, preservar los permisos y los finales de línea, reemplazar de forma atómica y limpiar el temporal ante errores.

Tras guardar o descartar, resolver de nuevo el documento por su ruta, refrescar la previsualización desde disco y devolver el foco al lector. Si ya no existe, actualizar el catálogo sin recrearlo. Reutilizar el recuento habitual al guardar tareas.

## Risks / Trade-offs

- **Escritura concurrente** → Comparar justo antes del reemplazo reduce el intervalo de carrera con procesos externos que no comparten un bloqueo. El reemplazo atómico protege de escrituras parciales.
- **Poco espacio en la cabecera** → Ajustar el título flexible y comprobar que las flechas, «Copiar» y «Editar» siguen accesibles en ambos idiomas.
- **Edición de una versión parcial** → Probar documentos que superen el límite del lector y distinguir archivos vacíos de fallos de lectura. Comprobar que se conserva la última línea tras corregir la primera.
