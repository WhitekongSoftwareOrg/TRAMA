# Design

## Context

En `panel/app.py`, `#footer` contiene cinco botones, la ayuda contextual y el crédito de Inicio. La distribución recalcula las etiquetas de F2, F3 y F12 según el ancho y la vista. F4 y F7 también reciben traducciones al cambiar de idioma. La barra mide una fila y pierde el relleno de los botones por debajo de 92 columnas. Añadir prefijos sin medirlos podría juntar los controles o recortar F12.

## Goals / Non-Goals

**Goals**

Mantener una composición estable al cambiar de idioma, vista o tamaño. El icono y la tecla deben poder leerse incluso cuando solo quede sitio para la versión compacta.

**Non-Goals**

Quedan fuera la barra superior, el botón de regreso de la conversación, los atajos, la lógica de los paneles y la configuración de fuentes.

## Decisions

1. **Un botón por acción.** Conservar los botones y sus identificadores. Componer su etiqueta a partir del texto original traducido, con el icono a la izquierda, la tecla en negrita y el nombre en peso normal. Separar icono y nombre en controles distintos añadiría paradas de foco y zonas de clic independientes. Aplicar el formato después de traducir evita alterar las claves de `panel/language.py` o acumular prefijos al redibujar.

2. **Símbolos de terminal.** Probar esta correspondencia con una fuente monoespaciada estándar. Los emoji de ancho variable y los caracteres privados de Nerd Fonts complican la alineación y dependen de la fuente instalada.

   | Tecla | Símbolo propuesto | Referencia visual |
   | --- | --- | --- |
   | F2 | ≡ | Líneas de un documento |
   | F3 | ↺ | Historial de sesiones |
   | F4 | ◔ | Avance parcial |
   | F7 | ▤ | Archivo |
   | F12 | ⇄ | Intercambio entre servicios |

3. **Presupuesto en celdas.** Medir el ancho renderizado de los botones visibles, separaciones y ayuda de la vista. Usar una celda entre elementos y al menos una entre botones. Reducir primero el relleno exterior de los botones, después usar las variantes breves existentes y, si aún falta espacio, conservar icono y tecla sin el nombre. Recuperar la versión larga al ampliar. Los umbrales fijos por botón no reflejan la longitud conjunta de los textos traducidos.

4. **Estados del tema.** Limitar los estilos a `#footer` en `panel/style.tcss`. Usar el fondo de la tarjeta en reposo, el fondo suave y el acento en foco o bajo el puntero, y el fondo de selección con subrayado para los paneles visibles. Mantener el subrayado al enfocar un botón seleccionado. Reutilizar la clase `selected` de `arrange_sidebars` evita que la indicación quede desfasada al cambiar el ancho.

## Risks / Trade-offs

- Un símbolo puede ocupar dos celdas o faltar en la fuente de destino → verificar los cinco con la fuente estándar y sustituir cualquier glifo problemático por uno de una celda antes de fijar la selección.
- Las etiquetas breves ofrecen menos contexto → mostrar el nombre completo siempre que quepa y comprobar la recuperación tras redimensionar en español e inglés.
