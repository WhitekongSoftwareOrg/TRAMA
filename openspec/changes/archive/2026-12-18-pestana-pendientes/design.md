# Diseño de la pestaña Pendientes

## Context

En `panel/app.py`, la categoría distingue las capacidades vigentes del resto de entradas. El estado de la fila también tiene en cuenta la actividad del agente. Los anchos actuales de los tres botones compactos ya suman 19 columnas.

## Goals / Non-Goals

**Goals**

Mantener una única regla de pertenencia para la tabla y el mapa, incluso durante los cambios de actividad.

**Non-Goals**

Conservar los estados actuales, la persistencia de sesiones y los documentos del proyecto.

## Decisions

- Filtrar el conjunto de Cambios por el resultado de `state(item)` antes de traducirlo. Contar casillas sin marcar incluiría trabajo iniciado y excluiría propuestas pendientes sin plan. Usar solo `item.state()` omitiría las esperas de respuesta.
- Recalcular `listed` antes de pintar la tabla y el mapa cuando cambien las tareas o la actividad. Ocultar filas después de pintar dejaría índices incorrectos en el mapa.
- Mantener la categoría al perder una coincidencia. Separar la visibilidad de la fila de la sesión abierta para evitar que un refresco cambie a Todas o interrumpa al agente.
- Distribuir los botones en dos filas cuando falte ancho para mantener etiquetas legibles en ambos idiomas. Reservar la altura adicional solo en ese caso.

## Risks / Trade-offs

- Una fila puede desaparecer mientras tiene el cursor → conservar la referencia por clave si sigue visible y ajustar el cursor a una fila válida o dejar la lista vacía.
- La segunda fila reduce el espacio vertical → comprobar el acceso a la lista y el desplazamiento con el panel estrecho.
