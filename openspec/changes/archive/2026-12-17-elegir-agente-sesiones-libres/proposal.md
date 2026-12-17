# Proposal

## Why

Hoy las sesiones libres usan el agente de F9. Quien quiera trabajar en especificaciones con Codex y conversar con Pi tiene que cambiar el ajuste general cada vez que alterna entre ambos usos.

## What Changes

- Permitir elegir el agente al pulsar «＋ Sesión libre» o Ctrl+N entre las herramientas que Trama detecte instaladas, incluidas Codex, Claude Code, Pi y OpenCode.
- Desde un proyecto, conservar la elección de carpeta en cada apertura. Desde Inicio u otra pestaña libre, mantener fija la carpeta de Trama y pedir la confirmación del agente antes de arrancar.
- Preseleccionar el agente actual de F9 hasta que se abra correctamente una sesión libre. Recordar después el último agente utilizado para nuevas sesiones libres, incluso entre proyectos y tras reiniciar.
- Conservar el ajuste general, los permisos y las conversaciones existentes. Cancelar o fallar al abrir dejará intacta la última elección.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `sesiones` incorpora la elección del agente al abrir una conversación libre y recuerda esa preferencia de forma independiente.

## Impact

El cambio afecta al diálogo de apertura, a sus textos en español e inglés, a las preferencias locales y al agente que se entrega a tmux y se registra en SQLite. Se reutilizan la detección de herramientas y las reglas de permisos de `agentes`. Habrá que actualizar las pruebas de sesiones y preferencias y las instrucciones de apertura en el README y el manual. No se requieren nuevas dependencias.
