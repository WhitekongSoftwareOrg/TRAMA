# Ramas de especificaciones en el margen del catálogo

## Why

Al recorrer la lista cuesta reconocer qué ramas siguen abiertas y cuáles ya se integraron. Un dibujo junto a cada fila permite verlo sin perder el orden de trabajo ni salir del catálogo.

## What Changes

- Dibujar en el borde izquierdo de la lista de escritorio GPUI la base seleccionada y las ramas asociadas a las entradas visibles. Omitir commits individuales y ramas ajenas.
- Distinguir por la forma las ramas abiertas, integradas y sin verificar. Mantener todas las entradas sin rama, incluidas las externas, con una marca independiente.
- Representar derivaciones conocidas entre especificaciones incluso si la hija aparece antes que la madre.
- Conservar el contenido, el orden, la navegación y el mapa de actividad. La lista sigue siendo la única vista del catálogo en GPUI.

## Capabilities

### New Capabilities

### Modified Capabilities

- `catalogo-openspec` — Añadir el gráfico de ramas a las filas ya ordenadas de la lista de escritorio.

## Impact

Afecta a la presentación GPUI y a la lectura de asociaciones y estados Git por proyecto. Se conserva el árbol independiente de terminal. El cambio no requiere nuevas dependencias, escrituras en Git ni modificaciones de los criterios de búsqueda, publicación o clasificación.
