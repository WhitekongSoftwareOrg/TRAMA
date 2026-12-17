# Proposal

## Why

Quien trabaja habitualmente con permisos totales tiene que volver a elegirlos dentro del cliente al abrir cada sesión. Trama ya recuerda el agente predeterminado y puede recordar también cómo debe iniciarlo.

## What Changes

- Añadir junto al selector de agente de F9 una opción «Permisos totales por defecto», común a los proyectos del usuario y desactivada inicialmente. Explicar antes de guardar qué acciones puede autorizar sin confirmación.
- Solicitar el modo de acceso completo propio de cada cliente compatible al abrir una sesión libre, crear o modificar una propuesta, iniciar un desarrollo o reanudar una conversación que necesita un proceso nuevo.
- Indicar cuándo la CLI no permite solicitar ese modo. Conservar en ese caso el arranque habitual y respetar las restricciones del cliente.
- Mantener las terminales activas, la revisión inicial de solo lectura, la shell y el cometido de cada fase. Desactivar la opción recupera el comportamiento anterior en los siguientes arranques.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `agentes` — Ampliar «Aplicar preferencias» para incluir la elección persistente de permisos y definir cómo trasladarla al arranque de cada cliente.

## Impact

Afecta a los ajustes locales y su traducción, al lanzamiento en tmux y a la reanudación desde el historial de Codex, Claude Code, OpenCode y Pi. Se actualizarán las pruebas de esos flujos, el README y el manual. La preferencia pertenece a Trama y no requiere cambiar los archivos de los proyectos, la configuración global de las CLI ni las asociaciones de sesiones en SQLite.
