# Actividad y avisos entre sesiones

## Why

Saber qué agente espera una decisión aunque el usuario esté en otra pestaña.

## What Changes

Este registro retrospectivo recoge el comportamiento que ya ofrece Trama.

- Señalar trabajo en curso.
- Avisar de preguntas.
- Priorizar la atención.
- Diferenciar el fin del turno.
- Notificar el archivado.

## Capabilities

### New Capabilities

- `avisos` — Actividad y avisos entre sesiones.

## Impact

La referencia de implementación es [`panel/activity.py`](../../../../panel/activity.py), [`panel/watch.py`](../../../../panel/watch.py), [`panel/app.py`](../../../../panel/app.py), [`panel/workspace.py`](../../../../panel/workspace.py). El registro documenta la versión existente sin alterar su funcionamiento.
