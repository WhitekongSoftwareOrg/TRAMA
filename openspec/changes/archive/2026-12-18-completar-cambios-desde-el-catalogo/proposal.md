# Completar cambios desde el catálogo

## Why

Tras sincronizar un proyecto, un cambio desarrollado fuera de Trama puede quedar «En revisión» con todas sus tareas marcadas. Falta una acción directa para incorporar sus requisitos a «Vigentes» y conservar el cambio como «Hecha».

## What Changes

- Ofrecer «Marcar como completada» en el detalle de cada cambio activo editable con al menos una tarea y todas marcadas, con independencia de dónde se desarrolló.
- Al pulsar, volver a comprobar el plan, validar el cambio y sincronizar sus requisitos mediante el archivado de OpenSpec.
- Actualizar el catálogo al terminar o explicar qué impide el cierre. Mantener el cierre independiente de Git y de las sesiones de agente.

## Capabilities

### New Capabilities

### Modified Capabilities

- `catalogo-openspec` — Permitir el cierre manual del cambio abierto y reflejar sus efectos en «Cambios» y «Vigentes».

## Impact

Afecta al detalle de la selección en Textual, la lectura de tareas, la ejecución local de la CLI OpenSpec, las traducciones y las pruebas del catálogo. Se mantienen los estados y el recuento definidos en `progreso`.
