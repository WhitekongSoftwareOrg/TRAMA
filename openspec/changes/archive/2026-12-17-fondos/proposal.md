# Paisajes y renderizado de terminal

## Why

Mostrar el selector sobre escenas locales legibles tanto en terminales gráficas como de texto.

## What Changes

Este registro retrospectivo recoge el comportamiento que ya ofrece Trama.

- Rotar escenas locales.
- Adaptar el renderizado.
- Conservar los controles.

## Capabilities

### New Capabilities

- `fondos` — Paisajes y renderizado de terminal.

## Impact

La referencia de implementación es [`panel/scenery.py`](../../../../panel/scenery.py), [`panel/dot_art.py`](../../../../panel/dot_art.py), [`scripts/build_scenes.mjs`](../../../../scripts/build_scenes.mjs). El registro documenta la versión existente sin alterar su funcionamiento.
