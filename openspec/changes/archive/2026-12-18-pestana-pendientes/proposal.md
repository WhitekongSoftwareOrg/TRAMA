# Pestaña Pendientes en el catálogo

## Why

Para elegir el próximo cambio hay que recorrer la lista de Cambios y buscar las filas con estado «Pendiente». Una pestaña específica permitirá verlas juntas.

## What Changes

- Añadir «Pendientes» («Pending») junto a Todas, Cambios y Vigentes, manteniendo Todas como vista inicial.
- Mostrar las filas de Cambios cuyo estado visible sea «Pendiente», en el mismo orden y con el mismo formato.
- Actualizar la lista y el mapa al cambiar el estado y avisar cuando no queden resultados.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `catalogo-openspec` — Filtrar la lista de especificaciones por el estado Pendiente.

## Impact

Afecta a los filtros y al refresco del catálogo en Textual, los estilos, las traducciones y las pruebas de interfaz. Se conserva el cálculo de estados y el formato de los documentos OpenSpec.
