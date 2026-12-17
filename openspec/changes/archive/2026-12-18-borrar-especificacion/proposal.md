# Borrar una especificación desde Trama

## Why

El catálogo permite editar documentos y cerrar cambios terminados, pero obliga a salir de Trama para descartar una propuesta completa o retirar una especificación vigente.

## What Changes

- Ofrecer «Borrar» en el detalle de una entrada local editable y pedir confirmación con el tipo, la copia y la ruta exacta.
- Eliminar la carpeta completa del cambio activo o únicamente el archivo `spec.md` de la capacidad vigente. Conservar el histórico y las demás copias.
- Evitar pérdidas de trabajo si el destino cambia o está en uso. Reflejar el resultado real en el catálogo sin archivar ni publicar.

## Capabilities

### New Capabilities

### Modified Capabilities

- `catalogo-openspec` — Añadir el borrado confirmado de la entrada abierta y la actualización de la vista tras la operación.

## Impact

Afecta a la lectura y gestión de rutas locales en `panel/specs.py`, al detalle y los diálogos de Textual, a las traducciones, las pruebas del catálogo y la guía de uso. No requiere dependencias nuevas ni cambios en Git, tmux o la API de agentes.
