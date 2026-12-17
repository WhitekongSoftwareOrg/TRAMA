# Persistencia, sesiones libres y terminal

## Why

Mantener procesos independientes incluso al cambiar de vista o cerrar Trama.

## What Changes

Este registro retrospectivo recoge el comportamiento que ya ofrece Trama.

- Mantener procesos en segundo plano.
- Aislar las conversaciones libres.
- Abrir la shell del proyecto.
- Transmitir entradas válidas.

## Capabilities

### New Capabilities

- `sesiones` — Persistencia, sesiones libres y terminal.

## Impact

La referencia de implementación es [`panel/agents.py`](../../../../panel/agents.py), [`panel/workspace.py`](../../../../panel/workspace.py), [`panel/app.py`](../../../../panel/app.py), [`panel/widgets.py`](../../../../panel/widgets.py). El registro documenta la versión existente sin alterar su funcionamiento.
