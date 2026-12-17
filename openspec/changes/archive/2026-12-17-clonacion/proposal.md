# Importación de repositorios Git

## Why

Incorporar proyectos alojados fuera del equipo usando las credenciales de Git del usuario.

## What Changes

Este registro retrospectivo recoge el comportamiento que ya ofrece Trama.

- Interpretar una URL de clonación.
- Proteger el destino.
- Abrir la copia válida.

## Capabilities

### New Capabilities

- `clonacion` — Importación de repositorios Git.

## Impact

La referencia de implementación es [`panel/clone.py`](../../../../panel/clone.py), [`panel/repository.py`](../../../../panel/repository.py). El registro documenta la versión existente sin alterar su funcionamiento.
