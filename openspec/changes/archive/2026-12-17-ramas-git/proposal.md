# Identidad, base y aislamiento Git

## Why

Trabajar en distintas especificaciones sin mezclar los archivos ni cambiar el checkout principal.

## What Changes

Este registro retrospectivo recoge el comportamiento que ya ofrece Trama.

- Configurar la identidad.
- Mantener la referencia de origen.
- Crear una rama desde la selección.
- Aislar cambios paralelos.
- Advertir sobre el acceso.

## Capabilities

### New Capabilities

- `ramas-git` — Identidad, base y aislamiento Git.

## Impact

La referencia de implementación es [`panel/repository.py`](../../../../panel/repository.py), [`panel/git_ui.py`](../../../../panel/git_ui.py), [`panel/agents.py`](../../../../panel/agents.py). El registro documenta la versión existente sin alterar su funcionamiento.
