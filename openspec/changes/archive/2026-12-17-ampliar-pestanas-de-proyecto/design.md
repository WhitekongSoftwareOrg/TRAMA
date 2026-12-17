# Design

## Context

`TabStrip.draw` compone una línea de texto y guarda intervalos horizontales para cada pestaña visible. `on_click` usa solo la columna del puntero. Si se aumenta la altura sin cambiar ese cálculo, toda la franja vertical de la × cerrará la pestaña. Además, el ancho disponible varía cuando aparece el botón de aviso.

El catálogo, Servicios y Diferencias usan botones con estado de selección. Archivos emplea un único botón que muestra la raíz actual y alterna al pulsarlo. Las barras del documento y de la terminal comparten la clase `.tabs` con varios filtros, aunque contienen acciones independientes.

## Goals / Non-Goals

**Goals**

- Hacer coincidir el contorno visible con las celdas que aceptan clics, incluso tras un cambio de tamaño.
- Distinguir la selección por la silueta y reservar el indicador para el estado de la sesión.
- Compartir la misma forma en los cinco grupos y conservar la selección propia de cada vista.

**Non-Goals**

- Quedan fuera la reordenación, los cambios de atajos y el rediseño de comandos individuales como Copiar, Pegar, Recargar o los accesos del pie.

## Decisions

### Dibujar tres filas en la barra actual

La primera fila define el perfil superior, la segunda contiene el indicador, el título y el cierre, y la tercera conecta la pestaña activa con el panel. En el boceto está activo «Motor».

```text
   ╭─────────────╮╭─────────────╮
 ‹ │ ● Motor   × ││ ◇ Docs    × │ ›  ＋
   │             │└─────────────┘
```

El fondo de selección y el acento del tema acompañan a la base abierta. El contorno sigue identificando la selección cuando un aviso sustituye al indicador habitual. Dos filas ahorrarían una línea, pero obligarían a integrar la base en la fila del título. Añadir solo separación horizontal mantendría la dificultad para acertar en vertical.

Mantener un único `TabStrip` permite reutilizar la navegación y el subconjunto visible de pestañas. Crear un botón por proyecto introduciría paradas de foco y exigiría coordinar controles anidados para el cierre. Alinear las flechas, ＋ y el aviso con los títulos de `#tab-line` sin cambiar los estilos generales de los botones.

### Compartir las medidas entre dibujo y clics en la barra superior

Calcular en celdas de terminal el intervalo de cada pestaña, incluidos sus dos laterales, y el de su cierre interior de tres celdas (` × `). Reutilizar esas medidas para las tres líneas y la detección del puntero. Cada límite derecho queda excluido para que dos pestañas contiguas nunca compartan una celda.

El botón izquierdo cierra únicamente dentro del intervalo de cierre en la fila central. El resto del rectángulo selecciona la pestaña, incluso el hueco de la base abierta. El botón central mantiene el cierre sobre cualquier fila. Descartar los clics fuera de los intervalos y conservar las acciones de rueda existentes.

### Adaptar el número de proyectos visibles

Partir del ancho real que queda en `#tabstrip` tras distribuir los botones. Conservar la ventana de pestañas que contiene la activa. Reservar bordes, indicador y cierre antes de acortar el nombre con puntos suspensivos. Medir por celdas con Rich para que los caracteres de doble ancho no desplacen la ×. Recalcular dibujo e intervalos juntos al cambiar la selección, el tamaño disponible o la presencia del aviso. Una segunda banda de pestañas reduciría de nuevo el espacio de lectura.

### Aplicar la misma silueta en los paneles

En el catálogo, «Cambios» queda unido a su lista. Los bordes y el relleno pertenecen a cada botón y reciben el mismo clic que la etiqueta.

```text
╭─────╮╭───────╮╭────────╮
│Todas││Cambios││Vigentes│
└─────┘│       │└────────┘
```

En `panel/style.tcss` aplicar un estilo común a las opciones de vista, con el estado seleccionado independiente del foco y del puntero. Mantener botones de Textual permite conservar la activación por teclado y el estado deshabilitado. Aplicar los bordes a toda la clase `.tabs` afectaría también a las acciones de documentos y terminal. Excluir asimismo los botones vecinos de abrir, recargar y cerrar.

| Grupo | Estado que determina la base abierta | Comportamiento |
| --- | --- | --- |
| Catálogo | Categoría de la pestaña de proyecto | Mantener la lista, el mapa y las etiquetas compactas de `#filters`. |
| Archivos | Raíz mostrada por el árbol | Sustituir el conmutador `#tree-root` por dos opciones directas. Elegir la raíz activa de nuevo conserva el árbol. Si no hay copia, deshabilitar Rama y seleccionar Proyecto. |
| Servicios | Filtro de puertos de `#port-filter` | Cambiar el filtro conserva los contenedores visibles. |
| Diferencias | Alcance de `#diff-choices` | Mantener el alcance al recargar y deshabilitar Rama completa si falta la rama. |

### Conservar el espacio de lectura

Reutilizar los márgenes verticales de los filtros para el contorno. Calcular el ancho del grupo tras reservar espacio para otras acciones. A los mínimos actuales de 22 columnas para catálogo y servicios y 17 para archivos, usar etiquetas localizadas cortas cuando haga falta y ofrecer el nombre completo al pasar el puntero. En Archivos, si ambas raíces y el botón ↗ no caben juntos, colocar ↗ en la cabecera. Conservar todas las opciones internas visibles y mantener el acceso a los paneles de una sola columna mediante F2, F7 y F12.

## Risks / Trade-offs

- **Dos filas menos para el contenido** → Comprobar a 80 × 24 que se puede elegir un proyecto, leer el documento y usar el pie de la aplicación.
- **Cierre involuntario tras redimensionar** → Probar las tres filas en la columna de la × antes y después del cambio de ancho, con nombres largos y un aviso simulado.
- **Confusión entre actividad y selección** → Mantener los símbolos y colores de estado y verificar la base abierta con ambas pestañas mostrando el mismo indicador.
- **Etiquetas recortadas o clics sobre una acción vecina** → Probar los anchos mínimos en ambos idiomas y pulsar las esquinas de cada opción junto a ↗, ↻ y ×.
