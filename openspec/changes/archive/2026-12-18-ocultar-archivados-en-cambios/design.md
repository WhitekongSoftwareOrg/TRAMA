## Context

El catálogo lee activos, borradores, archivos y capacidades. La lista y el mapa comparten la selección.

## Goals / Non-Goals

Quitar el historial de Cambios sin borrar archivos ni cambiar el estado Hecha o las asociaciones de Git.

## Decisions

Filtrar por tipo de entrada. Una propuesta puede modificar varias capacidades con otros nombres. El archivo de OpenSpec identifica el cierre incluso en copias de solo lectura. Si se archiva la selección en Cambios, mantener la pestaña y seleccionar la primera fila disponible o dejar la vista vacía. Una apertura explícita del historial se atiende en Todas.

## Risks / Trade-offs

Un archivo manual sin sincronización también pertenece al historial. Se conserva entero en Todas. La exclusión se aplica antes de la búsqueda, la paginación y los filtros de actividad y publicación. Las ramas archivadas con trabajo por publicar se pueden consultar desde Todas.
