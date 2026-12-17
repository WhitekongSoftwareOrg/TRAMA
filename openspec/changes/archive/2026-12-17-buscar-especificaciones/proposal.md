# Proposal

## Why

Los filtros de la lista distinguen las especificaciones vigentes de los cambios, pero localizar una entrada por una frase exige abrir documentos uno a uno. Una búsqueda en la propia lista permitirá encontrarla aunque solo se recuerde parte del nombre o del texto.

## What Changes

- Incorporar un campo de búsqueda que actualice los resultados al escribir dentro de **Todas**, **Cambios** o **Vigentes**.
- Buscar en el nombre visible y en el texto de los documentos disponibles de cada entrada. Mostrar primero las coincidencias por nombre y después las exclusivas de contenido, sin repetir entradas ni alterar el orden relativo de cada grupo.
- Mantener la lista, el mapa de actividad y el lector sincronizados. Indicar cuándo la consulta no tiene resultados y recuperar la lista del filtro activo al borrarla.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `catalogo-openspec` — Añadir la búsqueda por nombre y contenido al catálogo del proyecto abierto.

## Impact

El cambio afectará a la lectura y clasificación de entradas en `panel/specs.py`, la lista en `panel/app.py`, el estado de cada pestaña en `panel/workspace.py`, los textos y estilos de la interfaz y las pruebas de catálogo y navegación. Aprovechará los documentos locales y los disponibles en Git en modo de solo lectura, sin dependencias nuevas ni cambios en el formato OpenSpec.
