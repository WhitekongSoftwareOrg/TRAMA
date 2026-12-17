# Diseño de las subpestañas de Cambios

## Context

En `panel/app.py`, la categoría determina la lista que usan la tabla y el mapa. El renderizado busca la clave del documento abierto entre las filas visibles. Al ocultar esa fila se pierde esa garantía. Además, la actividad puede cambiar sin que se modifiquen los documentos.

## Goals / Non-Goals

Mantener una única lista filtrada y separar su cursor del documento abierto. El filtro será temporal y local a la vista. Quedan fuera las preferencias persistentes, las operaciones de Git y una bandeja de PR abiertas.

## Decisions

- **Filtrar después de elegir la categoría.** Conservar el catálogo completo para resolver el documento abierto. Aplicar una sola condición a Cambios y entregar las claves resultantes a tabla y mapa. Duplicar las listas permitiría que una celda activase otra fila. Admitir que la clave abierta carezca de índice visible.
- **Usar señales independientes.** Compartir el criterio del indicador Trabajando con la tabla. Un estado único por cambio ocultaría ediciones pendientes durante un turno. Recalcular al variar la actividad confirmada o los datos de Git, evitando reconstruir la lista en cada fotograma.
- **Leer datos estructurados.** En `panel/repository.py` conservar los recuentos locales y remotos por separado para evitar analizar etiquetas traducidas. Combinar ediciones, adelanto local y trabajo propio desde el origen con la evidencia de integración en la base efectiva del recorrido. Una rama sin remoto con trabajo propio cuenta como pendiente. Una diferencia sin dirección conocida por sí sola resulta insuficiente.
- **Distinguir consulta completa de consulta pendiente.** En `panel/git_ui.py` asociar la cobertura de la consulta de solicitudes al repositorio, ramas y revisión consultados. Reutilizar la comprobación por lotes y las asociaciones verificadas de `panel/pulls.py`. Un diccionario vacío tras un error no acredita ausencia. Descartar respuestas obsoletas. Evitar consultas por fila al pulsar una subpestaña.
- **Adaptar los controles al ancho.** Distribuir las opciones traducidas en varias líneas cuando falte espacio para una sola. Mantener el orden de foco y una marca de selección independiente del color.

## Risks / Trade-offs

- Si el proveedor no responde, Por crear PR puede omitir candidatos. Todos mantiene el acceso y el siguiente refresco válido actualiza el filtro.
- Si un refresco elimina la fila abierta, conservar su documento y retirar únicamente la marca de la tabla hasta que vuelva a ser visible. Probar también el caso sin filas.

## Migration Plan

El estado reside en memoria. El despliegue y la reversión se limitan a la interfaz y al cálculo de los estados, sin migrar datos locales.
