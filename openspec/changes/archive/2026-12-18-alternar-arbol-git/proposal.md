# Alternar entre especificaciones y árbol Git

## Why

Para saber qué trabajo sigue fuera de la rama base hoy hay que recorrer las filas del catálogo. Un árbol permite ver dónde se separan las ramas, cuáles se han integrado y a qué especificaciones corresponden.

## What Changes

- Añadir un botón «Árbol Git» en la lista que cambie el contenido del mismo panel y permita volver con «Especificaciones» sin perder la lectura.
- Mostrar la base seleccionada, las ramas locales y sus vínculos con el catálogo completo, incluidas las ramas sin especificación y las entradas sin rama propia.
- Distinguir el trabajo integrado, el que sigue fuera de la base y los casos sin verificar mediante texto y conexiones del historial. Mantener intactos los indicadores actuales de la lista.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `catalogo-openspec` — Añadir la vista alternativa de árbol Git y el retorno al estado de la lista.

## Impact

Afecta al panel izquierdo de Textual, al estado por pestaña, a las consultas locales de Git, a las traducciones y a las pruebas del catálogo y del repositorio. La vista será de solo lectura y no requerirá servicios nuevos.
