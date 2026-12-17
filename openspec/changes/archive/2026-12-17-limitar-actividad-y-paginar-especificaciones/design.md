# Design

## Context

En `panel/app.py`, `poll` construye `self.listed` con el orden del filtro activo. En Todas sitúa los archivados al final. `render_specs` usa esa misma secuencia para la lista, el mapa y la leyenda. Actualmente, tanto la lista como el mapa envían posiciones de la secuencia completa. El mapa comparte el desplazamiento del panel derecho con el progreso y las tareas.

## Goals / Non-Goals

**Objetivo.** Mantener una única correspondencia entre claves, celdas y filas al navegar, actualizar el catálogo o recuperar una pestaña.

**Fuera de alcance.** Cambiar la lectura de OpenSpec, cargar los datos por lotes, modificar los filtros, paginar las tareas, añadir preferencias o alterar los avisos de los agentes.

## Decisions

### Calcular la página a partir de la selección

Conservar la secuencia filtrada completa para el mapa y su leyenda. Con índices desde cero, la página de una selección de índice `i` comienza en `100 × (i // 100)`. Construir las filas de especificaciones solo para las siguientes 100 entradas a partir de ese inicio. Recortar el catálogo al leerlo dejaría el mapa y la búsqueda por clave incompletos.

Resolver primero la clave actual con `specs.locate`, también al volver a una pestaña o al pasar un cambio al archivo. Así se aprovecha la selección que ya guarda `panel/workspace.py` y se evita persistir un número de página que pueda quedar desfasado. Al elegir otro filtro se parte del primer resultado. Si desaparece la selección, usar la primera entrada disponible o el estado vacío. Conservar el resaltado provisional del teclado durante los refrescos cuando siga en la misma página.

### Integrar los controles en el recorrido de la lista

Usar acciones diferenciadas dentro de `OptionList`. Colocar «Anterior» antes del primer resultado si el inicio es mayor que cero y «Siguiente» después del último si quedan entradas. Un pie fijo revelaría la paginación desde el inicio. Traducir ambas acciones en `panel/language.py`. La navegación por documentos de la cabecera permanece independiente.

Asociar cada opción a una acción o a la clave de su especificación. Tener en cuenta la fila «Anterior» al resaltar la selección y animar las filas activas. Al avanzar, seleccionar la primera clave del bloque siguiente. Al retroceder, seleccionar la última del bloque anterior. Usar la selección de lectura sin reanudar automáticamente una sesión al paginar. Mantener el foco en la lista cuando esté visible, incluida la vista estrecha de F2. La selección directa de una especificación conserva su comportamiento habitual.

### Dar al mapa su propio desplazamiento

Envolver `Map` en un área desplazable de altura automática con un máximo de cinco filas en `panel/style.tcss`. Se proponen cinco para dejar espacio al progreso en terminales de 24 líneas. Limitar todo el panel derecho también recortaría las tareas. Mantener la leyenda y el progreso fuera del área interna y permitir pasar el foco entre ambas áreas desde F4.

Calcular las columnas con el ancho útil del mapa, incluida la reserva para la barra cuando haga falta. Al pulsar una celda, usar la fila del contenido completo y la columna para obtener el índice del filtro. Descartar los huecos de la última fila. Al cambiar la selección, hacer visible la celda correspondiente. Al redimensionar, recalcular las filas y ajustar el desplazamiento al rango válido.

## Risks / Trade-offs

- **Saltos durante la exploración** → Evitar que el refresco periódico vuelva a centrar el mapa o la lista si solo cambian estados. Mostrar la selección al navegar o restaurar la pestaña.
- **Desfase entre celdas y opciones** → Comprobar la correspondencia por clave a ambos lados de los límites 100 y 200, también con el mapa desplazado.
- **Coste de catálogos grandes** → La lista genera como máximo 100 filas de datos. El mapa y el cálculo de estados siguen recorriendo el filtro completo para conservar todas las celdas.
