# Progreso y lectura durante el desarrollo

## Purpose

Consultar qué falta por hacer sin detener a los agentes que trabajan en otras especificaciones.

## Requirements

### Requirement: Contar las tareas

Trama debe (SHALL) leer las casillas Markdown de tasks.md excluyendo bloques de código.

#### Scenario: Ejemplo de código dentro del plan
- **WHEN** un ejemplo de código contiene una casilla y el plan contiene tres tareas con una marcada
- **THEN** el panel contabiliza una tarea completada de tres.

### Requirement: Vincular el mapa a la lista

Trama debe (SHALL) representar cada entrada del filtro activo con una celda seleccionable. El mapa debe mantener el orden completo del filtro con independencia de la página visible y sincronizar la selección entre ambas vistas.

#### Scenario: Navegación por la cuadrícula
- **WHEN** se pulsa una celda del mapa de actividad
- **THEN** la selección corresponde al mismo elemento de la lista.

#### Scenario: Salto desde el mapa a otra página
- **WHEN** la lista muestra la primera página y se pulsa la celda 137 después de desplazar el mapa
- **THEN** se muestra la segunda página con la especificación 137 seleccionada y visible en la posición 37 entre las especificaciones de esa página
- **AND** el mapa marca esa celda y el progreso corresponde a la misma especificación.

#### Scenario: Selección desde la lista fuera de las filas visibles
- **WHEN** se selecciona una especificación de la lista cuya celda queda fuera de las filas visibles del mapa
- **THEN** el mapa se desplaza para mostrar y marcar esa celda sin cambiar el filtro ni perder las celdas de otras páginas.

### Requirement: Leer sin detener al agente

Trama debe (SHALL) mostrar el documento de la especificación con F2 desde la conversación.

#### Scenario: Lectura durante la ejecución
- **WHEN** el agente está desarrollando un cambio y la persona vuelve a leerlo
- **THEN** la terminal continúa ejecutándose y Retomar permite regresar a ella.

### Requirement: Distinguir revisión y cierre

Trama debe (SHALL) reservar el estado Hecha para los cambios archivados.

#### Scenario: Todas las tareas marcadas
- **WHEN** las tareas llegan al cien por cien y la propuesta aún no se ha archivado
- **THEN** el progreso muestra En revisión.

### Requirement: Seguir el cambio seleccionado

Trama debe (SHALL) mostrar un gráfico vertical compacto entre la leyenda de Actividad y el bloque de Progreso y tareas del cambio seleccionado. Los puntos conectados deben indicar su estado con símbolos o texto que se distingan sin depender del color.

#### Scenario: Recorrido de un cambio activo o archivado
- **WHEN** se selecciona el cambio `reservar-butacas` en la lista o en el mapa
- **THEN** «Sigue la trama» comienza con «Especificación creada» marcado y el nombre `reservar-butacas`
- **AND** siguen, en orden descendente, la rama propia con su origen, el desarrollo, las tareas individuales, la publicación, la pull request y la integración en la rama base
- **AND** se conservan el mapa, el resumen, el porcentaje cuando corresponde y la lista detallada.

#### Scenario: Cambio de idioma y terminal estrecha
- **WHEN** se cambia el idioma a inglés y se abre el panel con F4 en una terminal de 70 × 24
- **THEN** el título es «Follow the trama», los estados y acciones aparecen en inglés y los nombres y títulos originales se conservan
- **AND** todos los puntos y las tareas inferiores son accesibles por desplazamiento vertical sin desbordamiento horizontal.

#### Scenario: Sin cambio creado
- **WHEN** se selecciona una capacidad vigente, un borrador sin propuesta o se pierde la selección
- **THEN** se oculta el recorrido y dejan de estar disponibles los enlaces del cambio anterior.

#### Scenario: Respuesta tardía
- **WHEN** se selecciona otro cambio o proyecto mientras se consulta el anterior
- **THEN** se muestran de inmediato los datos locales de la nueva selección y la respuesta anterior no altera sus hitos ni sus acciones.

### Requirement: Identificar la rama de trabajo y su procedencia

Trama debe (SHALL) indicar si se creó la rama propia, mostrar su nombre real y conservar la referencia de partida del cambio independientemente de la selección posterior de base del proyecto.

#### Scenario: Rama creada desde una referencia conocida
- **WHEN** se crea `spec/reservas` desde `develop`, se cambia el selector a `main` y se vuelve a abrir el proyecto
- **THEN** el punto «Rama creada» está marcado con `spec/reservas` y sigue indicando que partió de `develop`.

#### Scenario: Propuesta importada sin rama
- **WHEN** se abre un cambio sin rama asignada
- **THEN** la creación de la rama está pendiente, los pasos que necesitan rama indican esa limitación y la consulta no crea una rama.

#### Scenario: Origen sin registrar
- **WHEN** se conoce la rama de trabajo pero falta el nombre de la referencia inicial
- **THEN** se muestra la rama conocida con «Origen desconocido» sin atribuirle la rama seleccionada actualmente.

### Requirement: Reflejar el desarrollo y cada tarea

Trama debe (SHALL) indicar el avance del desarrollo y mostrar debajo un punto por cada tarea contabilizada, en el orden de la lista inferior, con su título y el estado de su casilla. Las actualizaciones del plan deben reflejarse en ambas representaciones.

#### Scenario: Inicio del desarrollo
- **WHEN** una propuesta activa sin tareas marcadas pasa de la planificación a una ejecución de desarrollo en curso
- **THEN** el hito pasa de «Desarrollar especificación» pendiente a «En curso» aunque aún no se haya marcado ninguna casilla.

#### Scenario: Avance parcial
- **WHEN** el plan contiene tres tareas reales, una marcada, y una casilla de ejemplo en un bloque de código
- **THEN** el desarrollo figura en curso y se ven tres puntos de tarea, uno marcado y dos pendientes, aunque el agente haya terminado su turno.

#### Scenario: Revisión y archivo independientes de la fusión
- **WHEN** se marca la última tarea de un cambio activo y después se archiva el cambio
- **THEN** el hito de desarrollo muestra primero «En revisión» y después «Hecha», sin marcar por ello la subida, la solicitud ni la integración.

#### Scenario: Plan vacío o inaccesible
- **WHEN** no hay tareas definidas o no se pueden leer en el clon
- **THEN** se distingue la ausencia de tareas de la falta de acceso, se omiten los enlaces a tareas y siguen visibles los demás hitos sin deducir un avance del cien por cien.

### Requirement: Saltar al detalle de una tarea

Trama debe (SHALL) permitir activar cada título con clic o con teclado para desplazar el panel hasta la tarea correspondiente de la lista inferior, manteniendo el documento central, la selección, la sesión y las casillas sin cambios.

#### Scenario: Títulos repetidos y texto largo
- **WHEN** se pulsa la segunda de dos tareas con igual título tras redimensionar el panel
- **THEN** queda visible e identificada la segunda fila correspondiente con su texto completo, aunque el gráfico abrevie el título en una línea.

#### Scenario: Plan actualizado durante la lectura
- **WHEN** se inserta una tarea al principio del plan y se activa con Intro un título tras el refresco
- **THEN** se alcanza la fila que corresponde al orden actualizado y los refrescos posteriores sin cambios mantienen la posición de lectura.

### Requirement: Distinguir trabajo local y publicado

Trama debe (SHALL) mostrar si el trabajo actual de la rama está solo en local, coincide con el remoto, tiene diferencias o no se ha podido comprobar. La publicación y la creación de una solicitud deben poder observarse por separado.

#### Scenario: Rama aún local
- **WHEN** no hay remoto configurado o se comprueba que la rama no existe en el remoto
- **THEN** el gráfico indica que la rama está solo en local o sin publicar.

#### Scenario: Subida sin solicitud
- **WHEN** la punta remota coincide con la local y no quedan archivos pendientes de envío tras subir con U
- **THEN** se marca la publicación como sincronizada sin dar por creada una pull request.

#### Scenario: Cambios posteriores a la subida
- **WHEN** hay ediciones locales pendientes o los commits local y remoto difieren
- **THEN** se indican los cambios locales o la diferencia con el remoto y la versión actual no figura como sincronizada.

#### Scenario: Fallo de consulta
- **WHEN** no se obtiene respuesta del remoto configurado
- **THEN** se indica que el estado remoto está sin comprobar, se conserva la información local disponible y se puede navegar a las tareas.

### Requirement: Acceder a la pull request desde el recorrido

Trama debe (SHALL) ofrecer «Crear pull request» desde el gráfico con las mismas condiciones y revisión que el acceso existente con P. Solo debe mostrar una solicitud como creada cuando se confirme su asociación al repositorio, la rama del cambio y el destino correspondientes.

#### Scenario: Revisión desde el gráfico
- **WHEN** se activa «Crear pull request» con clic o Intro en un cambio que permite revisar el envío
- **THEN** se abre la misma revisión de archivos, rama, destino, título y descripción que con P, que sigue disponible
- **AND** si se cancela antes de confirmar, no se realiza ningún commit, subida ni creación de solicitud.

#### Scenario: Solicitud confirmada o reutilizada
- **WHEN** se confirma una solicitud nueva o se encuentra una abierta equivalente desde cualquiera de los accesos
- **THEN** el punto muestra la pull request creada con su estado, destino y enlace verificado, sin ofrecer crear un duplicado de la abierta.

#### Scenario: Formulario web o proveedor sin respuesta
- **WHEN** se ha subido la rama pero solo se dispone de un formulario web o falla la comprobación de la solicitud
- **THEN** el gráfico conserva la subida confirmada y muestra la solicitud sin comprobar hasta que se acredite su creación.

#### Scenario: Consulta de solo lectura
- **WHEN** se abre un cambio desde un clon de solo lectura
- **THEN** se pueden consultar los hitos y navegar a las tareas disponibles sin habilitar el envío ni la creación de solicitudes.

### Requirement: Verificar la integración en la rama base

Trama debe (SHALL) mostrar en el último punto la rama de partida como base prevista hasta conocer el destino efectivo de la solicitud asociada. Para marcar la integración, no debe quedar trabajo local pendiente y debe constar la fusión de la versión actual o la inclusión de sus commits propios en esa base.

#### Scenario: Base prevista antes de confirmar la solicitud
- **WHEN** la rama parte de `develop` y se cancela una revisión que sugería `main`
- **THEN** el último punto mantiene `develop` como base prevista.

#### Scenario: Destino distinto de la partida
- **WHEN** el cambio parte de `develop` y se confirma una pull request abierta hacia `main`
- **THEN** el origen sigue siendo `develop` y el último punto identifica `main` como rama base de integración, pendiente mientras no haya evidencia de fusión o inclusión.

#### Scenario: Punto de partida compartido
- **WHEN** una rama recién creada aún apunta al mismo commit inicial que la base
- **THEN** el punto de integración permanece pendiente.

#### Scenario: Integración verificada
- **WHEN** no quedan cambios locales pendientes y se verifica en `develop` la fusión de la versión actual por el proveedor o la inclusión de la punta con commits propios mediante Git
- **THEN** el último punto se marca como «En rama base · develop» sin alterar el estado de archivo de OpenSpec.

#### Scenario: Solicitud cerrada o trabajo posterior
- **WHEN** se cierra una solicitud sin fusionar y sin evidencia de integración por Git, o se añade trabajo local pendiente después de una fusión
- **THEN** se conserva el estado conocido de la solicitud y el último punto no da la versión actual por integrada.

#### Scenario: Base o integración sin verificar
- **WHEN** se desconoce el destino o faltan datos para comprobar la integración
- **THEN** el punto indica «Sin comprobar», conserva el nombre si se conoce y evita asumir que la base es `main` o `develop`.
### Requirement: Limitar la altura del mapa de actividad

Trama debe (SHALL) mostrar como máximo cinco filas de celdas en Actividad. Si el filtro ocupa más filas, el mapa debe permitir recorrerlas todas mediante desplazamiento vertical interno con teclado y rueda del ratón, sin desplazar a la vez la leyenda, el progreso ni las tareas.

#### Scenario: El mapa cabe en cinco filas
- **WHEN** las entradas del filtro ocupan entre una y cinco filas con el ancho disponible
- **THEN** se muestran todas las filas sin reservar filas sobrantes ni ofrecer desplazamiento interno.

#### Scenario: Primera celda de la sexta fila
- **WHEN** caben diez celdas por fila y el filtro pasa de 50 a 51 entradas
- **THEN** el mapa conserva la altura de cinco filas y permite ver la celda 51 al desplazarse hacia abajo y volver a la primera al desplazarse hacia arriba
- **AND** recorrer el mapa sin pulsar ninguna celda conserva la selección y la posición de la leyenda y del progreso.

#### Scenario: Actualización durante la exploración
- **WHEN** se exploran las últimas filas del mapa y se refrescan los estados sin cambiar el orden, la selección ni el ancho
- **THEN** las mismas filas permanecen a la vista.

#### Scenario: Cambio de ancho
- **WHEN** al ensanchar el panel las seis filas del mapa pasan a caber en cinco
- **THEN** se ven todas las celdas, desaparece el desplazamiento interno y se conserva la selección.
