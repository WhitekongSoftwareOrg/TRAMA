# Comprobar conflictos a petición del usuario

## Why

El proveedor puede tardar en calcular la compatibilidad de una PR o limitar las consultas. Condicionar el botón a ese dato impedía comprobar una rama cuando más se necesitaba.

## What Changes

- Mostrar la comprobación en el detalle de las solicitudes abiertas sin esperar a una alerta.
- Simular la fusión con Git solo al pulsar el botón y listar los archivos afectados.
- Separar la consulta de la apertura del agente y conservar el control manual de la resolución.

## Capabilities

### Modified Capabilities

- `publicacion-git` — Comprobación manual de conflictos y apertura opcional del agente.

## Impact

Afecta al catálogo, al diálogo de revisión, a la consulta del proveedor y al contexto inicial del agente.
