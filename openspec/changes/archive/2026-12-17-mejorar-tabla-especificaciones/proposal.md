# Proposal

## Why

En la lista de especificaciones, una línea en blanco separa entradas de altura variable. Al recorrerlas cuesta asociar cada aviso, recuento o solicitud de integración con su título, especialmente cuando una propuesta y una especificación vigente se llaman igual.

## What Changes

- Presentar cada entrada como una fila con un límite visible, el título destacado y una posición estable para el estado y las tareas. Agrupar la información de Git dentro de la misma fila.
- Usar columnas con cabeceras cuando haya espacio y apilar los campos en el panel lateral habitual. Mantener legibles los títulos largos y las alertas en ambas disposiciones.
- Distinguir de un vistazo la especificación abierta, el cursor de teclado y la fila bajo el puntero. Permitir activar la fila completa sin añadir pasos de navegación.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `catalogo-openspec` incorpora requisitos de presentación y navegación de la tabla en los tres filtros existentes.

## Impact

El cambio se limita a la lista de especificaciones de la interfaz de terminal, sus estilos, traducciones y pruebas. Se conservarán el orden del catálogo, el mapa de actividad, las acciones y los criterios actuales de progreso, avisos e integración Git. Los datos, la persistencia y las dependencias se mantienen intactos.
