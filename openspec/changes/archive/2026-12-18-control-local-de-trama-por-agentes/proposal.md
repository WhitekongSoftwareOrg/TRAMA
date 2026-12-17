# Control local de Trama desde los agentes

## Why

Trama puede iniciar agentes, pero estos carecen de una forma común de consultar la interfaz, actuar sobre la pestaña correcta y comprobar el resultado. Una petición como «abre el diseño de reservar-butacas y muéstrame el progreso a las cinco» exige hoy que la persona intervenga en la terminal.

## What Changes

- Ofrecer `trama agent` desde el clon y la instalación, con ayuda para agentes, catálogo de acciones, contexto y respuestas JSON. Una skill incluida con Trama explicará su uso.
- Cubrir todas las acciones de usuario de Trama, incluidas las que solo se ofrecen en botones, menús o diálogos. Mantener las condiciones de cada acción, las revisiones humanas y los límites de la sesión.
- Permitir elegir un documento concreto, abrir y cerrar secciones de forma explícita y guardar un tema válido, con comprobación del estado resultante.
- Permitir programar una acción para un instante futuro, consultar su estado y cancelarla. La ejecutará la instancia autorizada mientras esté abierta. Las tareas programadas serán independientes de las casillas de OpenSpec.
- Mantener el control en el equipo local y separado del canal para Android y web.

## Capabilities

### New Capabilities

- `control-por-agentes` — Descubrimiento, autorización, ejecución inmediata o programada y comprobación de acciones de Trama mediante una interfaz local.

### Modified Capabilities

- `agentes` — Facilitar la CLI y la skill a las sesiones interactivas compatibles según su fase y contexto.
- `catalogo-openspec` — Abrir directamente un documento identificado dentro de una entrada del catálogo.
- `espacio-de-trabajo` — Solicitar y consultar el estado abierto o cerrado de cada sección en una pestaña o en la instancia.
- `preferencias` — Consultar los temas disponibles y aplicar uno por identificador conservando los demás ajustes.

## Impact

Afecta al lanzador, el instalador, la aplicación Textual, los procesos de agente en tmux, el almacenamiento local de tareas en SQLite, la traducción, la documentación y las pruebas. Se añaden requisitos mediante deltas independientes. Se conservan el arranque interactivo, las reglas de Git, los permisos de cliente y el alcance de `conexiones-remotas-tailscale`. No se requiere un servidor MCP ni un servicio de red nuevo.
