# Design

## Context

`Store.catalog` reúne las entradas del proyecto y las de sus ramas gestionadas. En `panel/app.py`, el refresco del catálogo aplica la categoría y construye `self.listed`. Tanto la lista como el mapa usan sus índices, mientras que la selección se resuelve por clave sobre el catálogo completo. Una búsqueda puede ocultar la entrada seleccionada sin eliminarla del catálogo.

## Goals / Non-Goals

**Goals**

- Usar las mismas fuentes de texto, identidades y límites de lectura que el visor.
- Mantener la consulta en la pestaña correspondiente y conservar la navegación al actualizar el catálogo.

**Non-Goals**

- Quedan fuera la búsqueda global entre proyectos, el historial de sesiones, las expresiones regulares y el resaltado de fragmentos.

## Decisions

### Aplicar la consulta después de la categoría

Añadir un campo de Textual junto a los filtros, accesible con teclado y ratón. Guardar la consulta en memoria con la categoría de cada pestaña. Al cambiar de categoría se reutilizará la consulta. Al abrir otro proyecto en la misma pestaña se vaciará. Una consulta global filtraría por error los demás proyectos.

Usar la lista ya ordenada por categoría como entrada de la búsqueda. Con la consulta vacía tras eliminar espacios exteriores, devolver esa lista sin leer documentos. Comparar por subcadena con `casefold()`, conservando signos, tildes y espacios interiores. Esto permite buscar literalmente texto Markdown como `[ ]`.

### Clasificar cada entrada una sola vez

Recorrer las entradas en orden. Si coincide `Spec.title`, añadir la entrada al primer grupo y omitir la lectura. Así se respeta el nombre mostrado, incluidas las rutas anidadas y los títulos archivados sin prefijo de fecha. En los demás casos recorrer `Spec.documents()` y consultar cada texto disponible mediante `Spec.content()`. La primera coincidencia basta para incorporar la entrada al segundo grupo. Concatenar ambos grupos conserva los empates y evita que la frecuencia de una palabra desplace a un nombre.

Usar los documentos del visor evita otro recorrido del repositorio que podría incluir archivos ajenos al catálogo. Los borradores sin documentos siguen siendo localizables por nombre. Si falta un objeto de Git, omitirlo para que el aviso del visor no cuente como contenido.

### Compartir resultados y resolver la selección por clave

Asignar los resultados a `self.listed` y mantener `self.items` completo para las sesiones y el estado del proyecto. Conservar la selección y el documento si la clave sigue visible. En caso contrario, mostrar el primer resultado desde su primer documento, sin mover el foco del campo ni conectar con un agente. Si no quedan resultados, limpiar la selección, el lector y el mapa y mostrar el mensaje de búsqueda vacía en el idioma activo. Evitar que una selección oculta active acciones o se use para calcular un índice.

## Risks / Trade-offs

- **Lecturas repetidas durante el refresco** → Reutilizar temporalmente el texto normalizado por ruta y versión del archivo o revisión de Git. Invalidarlo al cambiar la fuente o el contenido disponible. Evitar un índice persistente que requiera sincronización adicional.
- **Atajos al escribir** → Mientras se edita el campo, tratar las letras como texto y comprobar que la actualización de la lista mantiene el foco.
- **Cambios de orden durante la navegación** → Resolver por clave la fila y la celda tras cada actualización. Comprobar la pertenencia al resultado antes de consultar su posición.
