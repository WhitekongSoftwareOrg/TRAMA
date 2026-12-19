# Proposal

## Why

Cuando llegan varios avisos durante una edición, los mensajes desaparecen antes de poder revisarlos. La lista de Actividad debe permitir localizar y abrir cada especificación que aún requiere una visita sin interrumpir el trabajo actual.

## What Changes

- Iluminar las filas accesibles con novedades de agente aún sin revisar, con una señal que también se distinga sin color.
- Mantener la marca mientras se explora el catálogo o el historial de avisos. Retirarla al acceder al destino correspondiente y recuperarla ante un nuevo aviso.
- Conservar las dos vías de acceso, los indicadores de actividad, la prioridad de las preguntas y el historial de la campana.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `avisos` — Asociar las novedades a su especificación y registrar su revisión desde la lista o las notificaciones.
- `catalogo-openspec` — Distinguir las filas pendientes de revisión sin alterar su selección, orden ni activación.

## Impact

Afecta al seguimiento de avisos y a la lista de Actividad en GPUI y en la terminal Rust. Se reutilizan los eventos de la ejecución actual, sin almacenamiento adicional, vigilancia de archivos ni nuevas notificaciones. La migración a Rust comparte estas vistas. Los deltas añaden requisitos independientes y conservan los escenarios vigentes.
