# Diseño del cierre manual

## Context

`Spec.state` en `panel/specs.py` ya distingue «En revisión», «Hecha» y «Vigente». El catálogo puede leer desde una copia local o desde una instantánea de Git. La aplicación gestiona las acciones de la entrada abierta en `panel/app.py`.

## Goals / Non-Goals

El cierre debe funcionar en la copia editable que contiene el cambio, incluso sin metadatos de Trama. Las casillas de `tasks.md` son la evidencia de desarrollo disponible. Quedan fuera comprobar el código, marcar casillas, fusionar ramas y publicar.

## Decisions

1. Colocar el botón localizado en el detalle para conservar una sola parada de teclado por fila. Reutilizar el recuento real de tareas y exigir un total positivo. Un porcentaje redondeado podría ocultar tareas pendientes.
2. Capturar la raíz de trabajo y la identidad del cambio al pulsar. Serializar los cierres por raíz, releer el plan y ejecutar la CLI en segundo plano desde esa raíz. Descartar la petición si la entrada ya no es activa o editable. Evitar que una selección posterior redirija la operación.
3. Ejecutar `openspec validate <cambio> --strict` y comprobar la aplicación de los deltas antes de modificar el catálogo. Ensayar el archivado en una copia temporal aislada de los documentos OpenSpec para detectar conflictos de combinación que la validación individual pueda omitir. Detenerse ante conflictos, ausencia de deltas aplicables o cambios en los documentos desde la comprobación. Usar `openspec archive <cambio> --json` con sincronización y validación habilitadas. Mover solo la carpeta dejaría «Vigentes» sin actualizar.
4. Recargar desde disco y comprobar el archivo y las capacidades afectadas antes de anunciar éxito. Aprovechar la selección del archivo fechado si el cambio sigue abierto. Una marca local independiente se perdería al sincronizar.

## Risks / Trade-offs

- Ediciones externas durante el cierre → comprobar las versiones justo antes de escribir y comunicar cualquier resultado parcial sin reintentar automáticamente.
- CLI ausente o incompatible → mostrar el diagnóstico en el idioma de la interfaz y conservar la posibilidad de reintentar.
- Coste del ensayo → limitarlo al cierre explícito y limpiar la copia temporal incluso si falla.
