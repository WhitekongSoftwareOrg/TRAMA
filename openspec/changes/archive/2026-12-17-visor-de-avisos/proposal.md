# Proposal

## Why

El aviso de la barra de pestañas ocupa espacio y solo permite saltar a la sesión prioritaria. Cuando coinciden varios agentes, cuesta volver a un resultado concreto una vez que desaparece la notificación.

## What Changes

- Sustituir el botón con el texto de F11 de la barra de pestañas por una campana en el pie de Trama, accesible incluso sin pendientes.
- Reunir en un visor los avisos de preguntas, fin de turno y archivado de todos los proyectos y sesiones libres durante la ejecución de Trama. Permitir buscarlos y recorrerlos del más reciente al más antiguo, incluidos los ya consultados.
- Abrir desde cada fila la terminal que originó el aviso con su especificación seleccionada. Conservar F11 como acceso directo a los pendientes, con prioridad para las preguntas.
- Mantener la presentación de los avisos emergentes y permitir que un clic abra directamente la lectura de la especificación asociada. Ofrecer la misma acción en el escritorio cuando admita activación y Trama siga abierta.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `avisos` — Incorporar la campana, la consulta ordenada y la navegación por aviso, conservando la prioridad de F11 y la detección actual.

## Impact

Afecta a la emisión y presentación de avisos en `panel/activity.py` y `panel/app.py`, la navegación de `panel/workspace.py` y `panel/recent.py`, los estilos, las traducciones, las pruebas de actividad y la documentación de uso. Se reutilizarán las asociaciones locales de sesiones y cambios. El visor no requiere migrar SQLite, guardar conversaciones ni modificar el seguimiento de archivados.
