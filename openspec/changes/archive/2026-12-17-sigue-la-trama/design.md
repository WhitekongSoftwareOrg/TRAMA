# Design

## Context

El panel `#right` de `panel/app.py` ya tiene desplazamiento vertical y se abre con F4 en terminales estrechas. Contiene el mapa, la leyenda, el resumen y todas las tareas en un único `Static`. `Spec.tasks` en `panel/specs.py` proporciona pares de casilla y texto, sin un campo de título separado. El catálogo asocia cada cambio gestionado a su copia de trabajo, incluso después de archivarlo.

`Branch.base` guarda el commit inicial y `Branch.origin` identifica el documento de procedencia. La referencia elegida en la barra superior puede cambiar. `PullRequest` en `panel/pulls.py` permite elegir un destino distinto del origen. El resultado actual de la solicitud se presenta en el diálogo.

## Goals / Non-Goals

**Goals**

- Derivar los hitos de la misma selección y los mismos datos que alimentan la lista y la revisión.
- Mantener la lectura y los saltos a tareas utilizables durante los refrescos, sin esperar al proveedor.
- Conservar la procedencia y distinguir la versión local de la que se publicó o integró.

**Non-Goals**

- Cambiar el cálculo del porcentaje, el mapa de actividad, los avisos o el ciclo de archivado.
- Editar tareas desde el gráfico, lanzar agentes, publicar automáticamente, fusionar ramas o añadir proveedores.

## Decisions

### Un recorrido por selección

Insertar un bloque entre `#legend` y `#progress-head`. Usar una columna de símbolos conectados y una línea por tarea, con texto traducido mediante `panel/language.py` y estilos en `panel/style.tcss`. Los nombres y textos del proyecto se presentan como texto literal. Ejemplo de una propuesta aún activa con una copia local modificada después de subirla.

```text
Sigue la trama
✓ Especificación creada
│ reservar-butacas
✓ Rama creada
│ spec/reservas · desde develop
● Desarrollo en curso
├ ✓ 1.1 Elegir butaca
├ ○ 1.2 Confirmar reserva
◐ Remoto con cambios locales
✓ PR abierta #42 → main
○ En rama base · main
```

Derivar cada punto de forma independiente. Una PR puede estar abierta mientras hay tareas pendientes. El desarrollo usa la sesión de tipo `develop` asociada, las casillas y el archivo del cambio. Una conversación de planificación o un turno terminado por sí solos no acreditan desarrollo. Mantener los avisos de atención del panel actual aunque el hito muestre el avance de las tareas.

### Destinos de desplazamiento estables

Construir el gráfico y las filas inferiores desde la misma secuencia de `Spec.tasks`. Usar como título el texto de la casilla con su numeración, abreviado al ancho disponible. Conservar el texto íntegro en la fila de detalle. Identificar cada fila por proyecto, clave de cambio y posición dentro de la versión del plan, para admitir títulos repetidos. Usar filas direccionables en el mismo contenedor y desplazarlas a la vista tras calcular el diseño. Calcular el salto en líneas de texto fallaría con títulos largos y al redimensionar.

Actualizar solo lo que haya cambiado. Si cambia el plan, reconstruir ambos conjuntos de enlaces juntos y descartar activaciones de la versión anterior. Los refrescos sin cambios conservan el foco y el desplazamiento. El salto no llama a la selección de documento ni cambia de sesión.

### Origen y destino tienen vidas distintas

Al crear la rama en `panel/repository.py`, registrar la referencia elegida, resolviendo el seguimiento de HEAD a su rama en ese instante. Conservar los nombres de remoto y rama sin perder barras internas. Para HEAD separado mostrar el commit abreviado como pista y dejar el nombre sin determinar. Consultar el selector actual para reconstruir el pasado daría resultados falsos al cambiar de base.

Usar la rama de partida como base prevista mientras no haya un destino confirmado para este cambio. Mostrar el destino real de la solicitud asociada en cuanto se verifique, incluso si difiere del origen. Un destino editado y cancelado o una sugerencia del remoto no sustituyen esa base. Si solo se abrió el formulario web, conservar el destino solicitado como pista para consultar el proveedor, sin dar por creada la PR.

### Lectura de Git y del proveedor

- Reutilizar las comprobaciones de `Branch.status`, los archivos publicables y las referencias de `Access.heads` en `panel/git_ui.py`. Compartir datos estructurados con la etiqueta Git, evitando interpretar cadenas traducidas. Separar coincidencia del commit remoto y existencia de ediciones locales.
- Para localizar una solicitud, usar consultas de solo lectura del proveedor compatible por repositorio y rama de trabajo, comprobando destino e identidad de la solicitud si se conocen. Una única solicitud abierta inequívoca puede establecer el destino real. Ante varias candidatas sin asociación fiable, mostrar la incertidumbre. Asociar resultados de creación o reutilización por cualquiera de los accesos. Validar enlaces con las restricciones de `Forge`. Nunca invocar `Forge.request` para consultar estado, pues puede crear una solicitud.
- Actualizar en segundo plano solo para la selección visible, con tiempo límite, caché de duración acotada y una consulta en curso por contexto. Invalidar tras publicación o revisión y descartar respuestas de otro proyecto, rama, remoto, destino o versión. Evitar llamadas de red en cada redibujado. Si la consulta falla, distinguir el último dato confirmado del estado actual sin comprobar.
- Acreditar la integración por una fusión confirmada por el proveedor para la versión y destino correspondientes, incluso con squash, o por ascendencia Git de la punta del cambio en la base comprobada. Exigir trabajo propio posterior al punto de partida y ausencia de cambios locales pendientes para marcar el último hito. Una rama recién creada comparte el commit inicial con la base. Esa coincidencia no demuestra integración. Usar la referencia remota comprobada cuando el destino es remoto y la local para una base local sin remoto. Si faltan objetos o referencias, dejar el resultado sin comprobar, sin descargar ni cambiar de rama.

### Revisión compartida

Enlazar el hito accionable con `GitPanel.action_pull_request` y el diálogo actual. Así se conservan la vista previa, la confirmación, las protecciones de envío, la reutilización y el formulario web de `publicacion-git`. En una solicitud abierta confirmada, ofrecer su enlace. Si está cerrada sin fusionar, indicar ese resultado y permitir volver a la revisión. El acceso original permanece disponible bajo sus reglas actuales.

## Risks / Trade-offs

- Muchos títulos alargan el panel → mantener una sola línea por tarea y el desplazamiento común de F4.
- Una fusión anterior puede ocultar cambios posteriores → cotejar la versión de origen de la PR con la actual y señalar lo pendiente.
- Proveedores sin API o repositorios incompletos → mostrar «Sin comprobar» y conservar la navegación local. El formulario web solo acredita que se preparó un enlace.

## Migration Plan

Añadir a la base SQLite local de `panel/agents.py` una tabla auxiliar opcional por proyecto y rama con la referencia inicial y, por repositorio remoto, el destino e identificador de solicitud asociados. Guardar identificadores sin credenciales. Mantener el formato de la tabla `branches`, que admite inserciones posicionales, y su commit base. Los registros anteriores podrán carecer de datos. Una versión anterior podrá ignorar la tabla auxiliar sin cambiar copias de trabajo ni documentos OpenSpec.
