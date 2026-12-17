# Cierre de sesiones libres y seguimiento de la integración

## Why

Al reabrir Trama reaparecían pestañas que el usuario había cerrado. Además, una especificación terminada y sincronizada podía seguir pendiente de integración o bloqueada por conflictos.

## What Changes

- Distinguir el cierre explícito de una pestaña libre de la salida de Trama y conservar el acceso al historial.
- Mostrar la relación con main y el estado de la PR en la lista de especificaciones.
- Ofrecer una sesión de resolución de conflictos que trabaje en la rama de la PR existente.

## Capabilities

### Modified Capabilities

- `sesiones` — Ciclo de vida y recuperación de pestañas libres.
- `publicacion-git` — Integración, conflictos y actualización de solicitudes.

## Impact

Afecta a tmux, el registro local de pestañas, las consultas de Git y de los proveedores, el catálogo y el inicio de agentes.
