# Recuperar escenarios de una revisión inicial

## Why

Codex puede entregar la condición y el resultado en el mismo campo. Un escenario así impedía procesar una revisión completa aunque contuviera ambos datos.

## What Changes

- Explicitar la separación de los campos y normalizar las respuestas combinadas que ya contienen el resultado.
- Conservar la validación del lote y mostrar el motivo del error cuando no es posible completarlo.

## Impact

La revisión sigue usando Codex en modo de solo lectura y solo escribe especificaciones vigentes nuevas después de validar el conjunto.
