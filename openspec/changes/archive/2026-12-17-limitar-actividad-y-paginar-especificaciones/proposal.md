# Proposal

## Why

Al crecer el catálogo, el mapa de Actividad empuja la leyenda y el progreso hacia abajo. En la lista de Especificaciones, consultar entradas antiguas exige recorrer una lista cada vez más larga.

## What Changes

- Mostrar hasta cinco filas del mapa a la vez y permitir desplazarse por todas las demás dentro de Actividad.
- Dividir la lista de cada filtro en páginas de hasta 100 especificaciones, respetando el orden actual.
- Ofrecer «Siguiente» después de la entrada 100 solo si hay más resultados. Hasta llegar a esa entrada, la primera página tendrá el aspecto de una lista sin paginar.
- Mantener la selección sincronizada entre el mapa completo, la página de la lista, el documento y el progreso.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `catalogo-openspec` — Navegación por páginas de 100 entradas en Todas, Cambios y Vigentes.
- `progreso` — Desplazamiento independiente del mapa y selección de entradas de cualquier página.

## Impact

El cambio afecta a la presentación y la navegación en Textual, los textos en español e inglés y las pruebas de interfaz. Se conserva la lectura completa del catálogo, incluidas las copias de trabajo y la consulta de HEAD. No requiere dependencias nuevas ni cambios en los datos guardados.
