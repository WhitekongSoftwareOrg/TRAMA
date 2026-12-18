## MODIFIED Requirements

### Requirement: Separar capacidades y cambios

Trama debe (SHALL) clasificar cambios activos, cambios archivados y documentos vigentes anidados. Trama debe (SHALL) ofrecer las pestañas Todas, Cambios y Vigentes e identificar como activa la que corresponde a la lista mostrada. Cambios debe incluir solo borradores y propuestas activas. Todas debe conservar también las propuestas archivadas con sus tareas.

#### Scenario: Filtro de especificaciones vigentes
- **WHEN** se elige el filtro Vigentes
- **THEN** se muestran los documentos spec.md de openspec/specs sin mezclar las propuestas.

#### Scenario: Recorrer las tres vistas del catálogo
- **WHEN** en un proyecto con un cambio activo, uno archivado y una especificación vigente se seleccionan Cambios, Vigentes y Todas sucesivamente
- **THEN** Cambios muestra solo el cambio activo, Vigentes muestra solo la especificación y Todas reúne las tres entradas
- **AND** el mapa de actividad corresponde a la lista de la pestaña seleccionada.

#### Scenario: Usar el catálogo compacto
- **WHEN** se reduce la columna a 22 celdas y se elige una de las etiquetas compactas Todo, Plan o Base
- **THEN** se aplica respectivamente el filtro Todas, Cambios o Vigentes y se mantiene esa selección al ensanchar la columna.

### Requirement: Buscar en la lista de especificaciones

Trama debe (SHALL) ofrecer un campo de búsqueda en la lista del proyecto abierto. Al editar la consulta, debe mostrar solo las entradas del filtro activo cuyo nombre visible o alguno de sus documentos disponibles contenga el texto literal buscado, sin distinguir mayúsculas de minúsculas e ignorando los espacios al principio y al final de la consulta.

#### Scenario: Coincidencia parcial en el nombre
- **WHEN** se escribe «  PAGO  » en Vigentes y la lista contiene `ventas/pagos` y `envios`, con documentos que no mencionan «pago»
- **THEN** solo aparece `ventas/pagos` sin necesidad de confirmar la consulta.

#### Scenario: Coincidencia en un documento sin abrir
- **WHEN** se busca «reserva previa» en Todas y cinco entradas distintas contienen esa frase únicamente en su especificación vigente, propuesta, diseño, plan de tareas o requisito anidado de un cambio, respectivamente
- **THEN** se muestran las cinco entradas aunque esos documentos no se hayan abierto.

#### Scenario: Cambio del filtro con una consulta activa
- **WHEN** «entrega» coincide con una especificación vigente, un cambio activo y uno archivado, y se pasa de Todas a Cambios
- **THEN** se mantiene la consulta y solo aparece el cambio activo
- **AND** al pasar a Vigentes solo aparece la especificación vigente.

#### Scenario: Consulta en modo de solo lectura
- **WHEN** la consulta coincide únicamente con el contenido de un documento disponible en HEAD en un proyecto sin copia de trabajo
- **THEN** la entrada aparece y se puede leer sin restaurar archivos ni habilitar la edición.

### Requirement: Filtrar por el estado Pendiente

Trama debe (SHALL) ofrecer la pestaña «Pendientes» («Pending» en inglés) junto a Todas, Cambios y Vigentes. Debe mostrar únicamente las filas de Cambios con estado visible «Pendiente», conservando su orden, formato y navegación. Cada refresco debe aplicar el mismo filtro a la lista y al mapa de actividad.

#### Scenario: Selección en un catálogo mixto
- **WHEN** se abre un proyecto en Todas y se activa Pendientes con clic o teclado
- **THEN** aparecen los cambios pendientes sin tareas definidas o con 0/3 tareas y estado Pendiente
- **AND** quedan fuera las entradas en curso, en revisión, en espera de respuesta, hechas y vigentes
- **AND** al volver a Cambios se recuperan los borradores y las propuestas activas excluidas por su estado.

#### Scenario: Inicio del trabajo sin marcar tareas
- **WHEN** una de dos filas pendientes pasa a En curso con 0/3 tareas y se refresca el catálogo
- **THEN** Pendientes sigue activa y solo queda la otra fila
- **AND** al pulsar la única celda del mapa se abre esa misma entrada.

#### Scenario: Último resultado retirado
- **WHEN** la última fila deja de estar pendiente y se actualiza la vista
- **THEN** Pendientes permanece activa y muestra «Sin cambios pendientes.» o «No pending changes.» según el idioma
- **AND** no hay cabeceras, separadores, filas ni celdas del mapa seleccionables.

#### Scenario: Panel estrecho en ambos idiomas
- **WHEN** se reduce la lista a 22 columnas y se cambia de español a inglés
- **THEN** los cuatro filtros siguen accesibles sin solaparse y se conserva la selección de Pendientes con su etiqueta localizada.

### Requirement: Elegir una subpestaña en Cambios

Trama debe (SHALL) ofrecer solo dentro de Cambios las subpestañas Todos, Trabajando, Pendientes de subir y Por crear PR, con una única selección visible mediante texto o símbolo. Cada entrada en Cambios debe comenzar en Todos.

#### Scenario: Alcance de Todos
- **WHEN** se entra en Cambios desde Todas en un proyecto con un borrador, una propuesta activa, una archivada y una especificación vigente
- **THEN** Todos muestra solo el borrador y la propuesta activa en el orden habitual de Cambios
- **AND** al seleccionar Trabajando y pasar a Vigentes o Todas, las subpestañas desaparecen y esas vistas muestran su contenido habitual.

#### Scenario: Acceso en una lista estrecha
- **WHEN** se reduce la lista a 22 columnas y se cambia entre español e inglés
- **THEN** se conserva la selección y se puede activar cada opción traducida con teclado y con clic sin solapamientos ni desplazamiento horizontal.

### Requirement: Identificar los cambios por actividad y publicación

Trama debe (SHALL) incluir en Trabajando las filas con el indicador de actividad del agente, en Pendientes de subir las ramas propias con trabajo local por publicar y en Por crear PR las ramas sincronizadas con trabajo propio pendiente de integración y ausencia verificada de solicitud asociada. Debe evaluar la actividad independientemente de Git. Las propuestas archivadas quedan fuera de todas las subpestañas de Cambios.

#### Scenario: Agente con ediciones locales
- **WHEN** un agente trabaja en una rama con archivos modificados y otro está inactivo con tareas sin completar y sin rama
- **THEN** el primero aparece tanto al elegir Trabajando como al elegir Pendientes de subir y el segundo solo en Todos.

#### Scenario: Diferencias con el remoto
- **WHEN** se elige Pendientes de subir
- **THEN** aparecen las ramas con ediciones locales, commits exclusivos locales o trabajo propio aún sin publicar, incluso si hay una PR abierta, siempre que la propuesta siga activa o sea un borrador
- **AND** se excluyen las ramas limpias solo atrasadas, las recién creadas sin trabajo propio y las versiones ya integradas sin novedades locales.

#### Scenario: Publicación y solicitud sucesivas
- **WHEN** se confirma la sincronización de una rama con commits propios fuera de su base y el proveedor confirma que no existe solicitud asociada en ese repositorio
- **THEN** el cambio sale de Pendientes de subir y aparece en Por crear PR
- **AND** deja de aparecer en Por crear PR al confirmar una solicitud, aunque después se cierre sin fusionar o se integre.

#### Scenario: Información incompleta
- **WHEN** falla la consulta remota de una rama limpia o no se puede verificar la ausencia de PR para una rama sincronizada
- **THEN** la incertidumbre por sí sola no incluye el cambio en ninguno de los dos filtros de publicación y sigue disponible en Todos.

### Requirement: Incorporar a Vigentes los requisitos del cambio completado

Trama debe (SHALL) comprobar de nuevo las tareas al activar el botón, validar el cambio y archivar únicamente ese cambio con sincronización de sus deltas. Debe reflejar el resultado real en el catálogo sin iniciar una sesión de desarrollo ni realizar operaciones de escritura en Git.

#### Scenario: Cierre de un cambio con varias capacidades
- **WHEN** se activa el botón en un cambio válido con todas sus tareas marcadas que añade una capacidad y modifica otra
- **THEN** sin reiniciar Trama, «Vigentes» muestra la nueva capacidad y la existente actualizada una sola vez, conservando los requisitos y escenarios ajenos al cambio
- **AND** la propuesta sale de «Cambios» y de su mapa, y «Todas» la conserva como «Hecha» con sus tareas y sin el botón
- **AND** al reabrir el proyecto se conserva el resultado y los demás cambios siguen como estaban.

#### Scenario: Plan desactualizado
- **WHEN** se pulsa el botón después de que una edición externa haya dejado una tarea pendiente
- **THEN** Trama cancela el cierre, actualiza el recuento, oculta el botón y mantiene intactas las especificaciones vigentes.

#### Scenario: Validación fallida o conflicto de requisitos
- **WHEN** la validación falla o un delta entra en conflicto con los requisitos vigentes
- **THEN** Trama identifica el problema antes de sobrescribir contenido, conserva el cambio activo y permite volver a intentarlo tras la corrección.

#### Scenario: Fallo durante el archivado
- **WHEN** OpenSpec devuelve un error durante el cierre
- **THEN** Trama informa del fallo y vuelve a leer el catálogo sin anunciar un cierre satisfactorio.

#### Scenario: Doble activación
- **WHEN** se pulsa dos veces el botón antes de que termine el cierre
- **THEN** solo se tramita un archivado para ese cambio.

#### Scenario: Historial separado de la lista de trabajo
- **WHEN** se abre «Cambios» en un proyecto con borradores, cambios activos, propuestas archivadas y capacidades vigentes
- **THEN** solo los borradores y los cambios activos aparecen en la lista y el mapa, aunque sus nombres coincidan con los del historial.

#### Scenario: Cierre de la última propuesta
- **WHEN** se archiva la última propuesta visible en «Cambios» sin borradores
- **THEN** la vista permanece en «Cambios» sin filas ni selección y se puede consultar el archivo desde «Todas».
