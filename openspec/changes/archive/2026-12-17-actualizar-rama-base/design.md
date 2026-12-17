# Diseño

## Context

El selector guarda una rama local, una referencia de seguimiento remoto o una cadena vacía para seguir HEAD. Una especificación puede estar abierta en un worktree distinto. La comprobación de permisos de publicación usa el destino de subida, que puede diferir del remoto de lectura.

## Decisions

- Consultar solo la rama de lectura mediante un fetch acotado y sin interacción. Comparar los commits sin mover la base elegida ni escribir FETCH_HEAD. Resolver el upstream configurado de una rama local y, si falta, buscar el mismo nombre en origin o en el único remoto.
- Programar las consultas fuera del hilo de interfaz, por proyecto abierto. Descartar resultados de otra selección y evitar consultas simultáneas del mismo proyecto.
- Al pulsar el botón, volver a comprobar la base y el remoto. Una rama activa requiere una copia limpia y avance directo. Una rama local inactiva se actualiza sin cambiar de rama y solo si está libre en los demás worktrees. Para una referencia remota se mueve únicamente esa referencia.
- No reescribir commits, crear merges, guardar cambios en stash ni modificar ramas spec/. Al actualizar el checkout se vuelve a leer el catálogo del proyecto.

## Risks

Los cambios externos durante una consulta pueden invalidar el resultado. Se vuelve a verificar la referencia antes de aplicarlo y se comprueba su valor anterior al actualizar referencias inactivas. Si falla la red, se conserva la base local para seguir trabajando.
