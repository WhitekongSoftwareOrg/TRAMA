# Filtrar la lista de Cambios por estado

## Why

Para encontrar qué agente trabaja ahora o qué rama queda por publicar hay que recorrer todas las filas, incluidos los cambios archivados. Las subpestañas permitirán localizar el trabajo pendiente sin perder el documento en lectura.

## What Changes

- Mostrar en Cambios cuatro subpestañas de selección única, en este orden: Todos, Trabajando, Pendientes de subir y Por crear PR.
- Abrir con Todos y mantener el alcance actual de Cambios. Filtrar por actividad real, trabajo local pendiente o rama sincronizada sin solicitud confirmada tras comprobar el proveedor.
- Actualizar los resultados y el mapa al cambiar los estados. Conservar la lectura, el orden y el acceso por teclado y ratón en ambos idiomas.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `catalogo-openspec` — Añadir filtros de estado dentro de Cambios sin alterar Todas ni Vigentes.

## Impact

Afecta a la lista Textual, sus estilos y traducciones, la lectura de actividad y datos de Git y las pruebas del catálogo. No cambia la publicación, la creación de solicitudes ni el almacenamiento de los proyectos.
