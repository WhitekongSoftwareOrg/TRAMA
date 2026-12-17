# Proposal

## Why

El porcentaje de tareas permite saber cuánto queda por hacer, pero una propuesta archivada puede seguir solo en local. Quien revisa un cambio necesita ver de dónde partió, qué se ha publicado y qué falta para que llegue a su rama de destino.

## What Changes

- Añadir «Sigue la trama» («Follow the trama») bajo el mapa de actividad y su leyenda, antes del bloque de progreso y tareas. El gráfico vertical compacto seguirá al cambio seleccionado, activo o archivado.
- Mostrar la especificación creada con su nombre, la rama propia con su origen, el desarrollo y un punto por tarea. Cada título llevará a la fila correspondiente de la lista inferior.
- Distinguir trabajo local, subida al remoto, pull request e integración en la rama base identificada por nombre. Indicar cuándo no se puede comprobar un dato.
- Permitir abrir desde el gráfico la misma revisión de pull request que ofrece P y consultar la solicitud confirmada. Mantener la confirmación explícita de publicación y dejar la fusión en manos del equipo.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `progreso` incorpora el recorrido del cambio, la navegación a sus tareas y el acceso a la revisión desde el hito de pull request.

## Impact

El panel derecho de Textual combinará los datos de OpenSpec y las sesiones con el estado Git y las consultas de lectura admitidas por el proveedor. Hará falta conservar localmente la referencia de partida y el destino asociado al cambio, admitir registros anteriores y traducir los controles. Se reutilizarán los flujos de `ramas-git` y `publicacion-git`, sin cambiar sus condiciones de creación ni de envío. Las pruebas usarán repositorios temporales y proveedores simulados.
