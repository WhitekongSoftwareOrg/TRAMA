# Previsualizar y editar Markdown en la terminal

## Why

El panel central de Trama ya da formato al Markdown, pero para corregir una frase hay que salir del lector o pedir el cambio a un agente. Poder pasar de la lectura al texto fuente del mismo documento permitirá corregirlo y comprobar el resultado sin salir de la terminal.

## What Changes

- Abrir cada documento en una previsualización con títulos, listas, énfasis y bloques de código diferenciados. Conservar la navegación y la copia del Markdown original.
- Añadir **Editar** en la barra del documento para abrir el Markdown en un editor multilínea. Mantener **Modificar (M)** como acción independiente para trabajar con el agente.
- Permitir **Guardar** o **Cancelar** y volver a la previsualización del mismo documento. Proteger el borrador ante refrescos, errores y cambios externos.
- Limitar la edición directa a los archivos locales editables de cambios activos y especificaciones vigentes. Mantener los cambios archivados y las consultas de Git sin copia local en modo de lectura.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `catalogo-openspec` — Precisar la presentación inicial al recorrer documentos y añadir la edición manual del archivo abierto en su copia de trabajo.

## Impact

Afecta al lector, la barra del documento, el manejo del foco, la lectura y escritura local, los textos en español e inglés, las pruebas y el manual. Se aprovecharán Textual y Rich. La edición manual no iniciará sesiones, operaciones de Git ni acciones del ciclo de vida de OpenSpec.
