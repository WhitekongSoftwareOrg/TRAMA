# Design

## Context

`action_free` en `panel/app.py` pide una ruta a `FreeSessionFolder` si hay proyecto y abre directamente `free_root` en los demás casos. `open_independent` toma el agente de `prefs.tool`, que también usa el trabajo con especificaciones. El arranque, el registro de sesiones y los títulos ya admiten el identificador de cada agente.

## Goals / Non-Goals

**Goals**

- Hacer que la carpeta y el agente confirmados lleguen juntos al arranque y al registro de la sesión.
- Conservar el acceso rápido a la carpeta cuando se acepta el agente preseleccionado.

**Non-Goals**

Quedan fuera la instalación de clientes, las preferencias por proyecto, recordar la carpeta, cambiar de agente en una conversación abierta y modificar los permisos o la recuperación desde F3.

## Decisions

### Un diálogo para todos los orígenes

Ampliar el diálogo de `panel/widgets.py` para devolver la pareja de ruta y agente o una cancelación. Mostrar el agente preseleccionado en un control «Agente» traducible y permitir cambiarlo antes de confirmar. Con proyecto, mantener el foco inicial en la lista de carpetas. Un clic o Intro sobre una carpeta confirma la pareja. Sin proyecto, mostrar la ruta fija de la instalación y una acción «Abrir» accesible con Intro. Cambiar de agente por sí solo nunca inicia el proceso.

Dos diálogos sucesivos añadirían una confirmación a cada apertura desde un proyecto. La solución elegida conserva el atajo habitual en esa vista. En Inicio y en una pestaña libre sustituye explícitamente la apertura inmediata para permitir elegir también allí.

### Una preferencia local por usuario

Añadir a `Preferences` un identificador de texto `free_tool`, inicialmente vacío. En cada apertura, filtrar `TOOLS` con `installed()` como en F9. Preseleccionar, en orden, el agente libre guardado si está disponible, el de F9 si está disponible y el primer instalado en el orden del catálogo. Si no queda ninguno, avisar y detener la apertura. Resolver una alternativa para el diálogo no modifica lo guardado.

Reutilizar `settings.json` permite conservar la elección entre proyectos y reinicios. Sobrescribir `tool` afectaría a las especificaciones. Deducirla del historial confundiría reanudaciones con elecciones nuevas.

### Guardar al completar la apertura

Pasar la elección explícita a `open_independent` únicamente en modo `free`. Mantener la validación de la carpeta y la comprobación del ejecutable en el arranque. Usar el mismo identificador en `mux.start` y `store.remember`, con el idioma y la política de permisos habituales. Al abrir correctamente la pestaña nueva, guardar el identificador en las preferencias. Incluir la aceptación del valor preseleccionado. Guardar mientras se recorre el selector haría persistir elecciones canceladas.

La escritura pertenece al flujo de creación. Hacerla en `open_free_tab` también actualizaría la preferencia al recuperar una pestaña existente.

## Risks / Trade-offs

- Si desaparece una CLI con el diálogo abierto, mostrar el error de arranque y conservar la preferencia anterior. No reintentar con otro agente.
- Si falla la escritura de preferencias después de abrir la pestaña, mantener la sesión operativa y avisar en el idioma activo de que la elección no se ha podido guardar.
- El nuevo control puede desplazar las rutas en terminales pequeños. Comprobar el diálogo a 80 × 24 con teclado y ratón en ambos idiomas.

## Migration Plan

Los ajustes anteriores carecen de `free_tool` y partirán del valor vacío. El campo adicional se ignora al volver a una versión anterior. Los registros de SQLite ya contienen el agente de la sesión y se conservan sin migración.
