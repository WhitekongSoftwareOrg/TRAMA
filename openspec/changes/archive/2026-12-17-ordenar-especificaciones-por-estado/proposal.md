# Proposal

## Why

En «Todas», Trama coloca los cambios archivados al final. Así, una especificación ya desarrollada que aún requiere integración y subida a GitHub puede quedar oculta entre muchos cambios cerrados, y los cambios pendientes se mezclan con los que están en curso.

## What Changes

- Mostrar primero las entradas en estado «Pendiente».
- Situar a continuación las especificaciones «Hecha» cuyo trabajo aún no esté integrado en la rama base elegida y tenga cambios pendientes de subir a GitHub.
- Mantener después el resto del catálogo. Conservar el orden relativo previo dentro de cada grupo y la selección al actualizar los datos.
- Mantener el comportamiento de «Cambios» y «Vigentes», los estados de progreso y los indicadores de publicación, integración en `main` y solicitudes de integración.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `catalogo-openspec` incorpora un criterio de ordenación exclusivo del filtro «Todas».

## Impact

El cambio afecta a la lista y su mapa de actividad en `panel/app.py` y a los datos que proporcionan `panel/git_ui.py` y `panel/repository.py`. Las pruebas cubrirán la interfaz y la comparación de revisiones con datos locales aislados. La ordenación no requiere nuevas dependencias, cambios persistentes ni operaciones de publicación.
