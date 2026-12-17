# Evitar solicitudes duplicadas por especificación

## Why

Tras abrir una solicitud, la acción de crearla seguía disponible. Repetirla podía subir cambios antes de descubrir que ya existía una revisión.

## What Changes

- Consultar las solicitudes de la rama en GitHub.com y GitLab.com antes de ofrecer la creación.
- Mostrar el enlace confirmado y recordar la asociación al reiniciar.
- Conservar la subida independiente y distinguir el formulario web de una solicitud confirmada.

## Capabilities

### Modified Capabilities

- `publicacion-git` — Una solicitud por rama de especificación.

## Impact

Afecta al detalle de la especificación, al atajo P, a los ajustes de Git, a la consulta del proveedor y al almacenamiento local.
