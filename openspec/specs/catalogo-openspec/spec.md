# Lectura de OpenSpec

## Purpose

Entender las capacidades actuales de un proyecto y distinguirlas de propuestas y cambios ya archivados.

## Requirements

### Requirement: Localizar la raíz

Trama debe (SHALL) resolver la raíz al elegir una carpeta dentro de OpenSpec.

#### Scenario: Selección desde una propuesta
- **WHEN** se selecciona openspec/changes/reservar-butacas
- **THEN** se abre el proyecto propietario con sus demás especificaciones.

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

### Requirement: Recorrer documentos

Trama debe (SHALL) mostrar la propuesta, el diseño, las tareas y los requisitos disponibles. Cada documento debe abrirse por defecto en una previsualización de Markdown en el panel central de la terminal, con texto seleccionable y desplazamiento vertical.

#### Scenario: Cambio con varios documentos
- **WHEN** una propuesta incluye documentos de varias capacidades
- **THEN** las flechas de la cabecera recorren sus documentos en el panel central.

#### Scenario: Lectura con formato desde el primer momento
- **WHEN** se abre una especificación con el encabezado `# Reservas`, una lista con `**Fecha**` y un bloque de código
- **THEN** se ve «Reservas» como título y «Fecha» destacada en una viñeta, sin mostrar los marcadores de título ni de negrita
- **AND** el bloque conserva sus líneas y sangría, incluidos los caracteres Markdown literales del ejemplo.

#### Scenario: Navegación y copia desde la previsualización
- **WHEN** se pasa con la flecha de la propuesta a un requisito y se pulsa «Copiar»
- **THEN** el requisito aparece con formato y el portapapeles recibe su Markdown original con los marcadores
- **AND** recorrer y copiar los documentos deja intactos los archivos.

### Requirement: Leer sin checkout

Trama debe (SHALL) consultar los documentos disponibles en HEAD si falta el árbol local de OpenSpec.

#### Scenario: Repositorio sin árbol de trabajo
- **WHEN** un clon sin copia de trabajo contiene propuestas en el último commit
- **THEN** el usuario puede leerlas sin restaurar archivos ni iniciar ediciones.

### Requirement: Delimitar las filas del catálogo

Trama debe (SHALL) presentar cada entrada de Todas, Cambios y Vigentes en una fila con título destacado, estado en texto, recuento cuando haya tareas y datos de Git agrupados. Debe separar las filas contiguas con un trazo horizontal visible a lo ancho de la tabla, incluso sin foco ni selección.

#### Scenario: Dos entradas con el mismo título
- **WHEN** Todas muestra «plano-de-sala» vigente y un cambio archivado homónimo con cinco tareas completadas
- **THEN** cada fila muestra su propio título en negrita y un separador visible entre ambas permite distinguirlas sin depender del color
- **AND** la primera muestra «Vigente» sin recuento y la segunda «Hecha» con 5/5.

#### Scenario: Fila con más datos que la siguiente
- **WHEN** un cambio con rama sincronizada, fuera de main y con la PR #8 en conflicto precede a otro sin rama propia
- **THEN** la sincronización, la integración, el número y la alerta de conflicto quedan antes del separador
- **AND** «Sin rama propia» aparece bajo el título siguiente o en su columna de Git, dentro de la segunda fila.

#### Scenario: Filtro sin resultados
- **WHEN** el filtro seleccionado carece de entradas
- **THEN** se muestra el mensaje de lista vacía correspondiente sin cabeceras, separadores ni filas seleccionables.

### Requirement: Adaptar la tabla al ancho disponible

Trama debe (SHALL) alinear los campos bajo cabeceras localizadas en la vista amplia y apilarlos en la vista compacta según el espacio disponible en la lista. Ambas disposiciones deben permitir leer todos los campos mediante desplazamiento vertical, sin desplazamiento horizontal ni solapamientos.

#### Scenario: Comparación en vista amplia
- **WHEN** la lista dispone de 76 celdas útiles y muestra entradas con 3/5 tareas, 5/5 tareas y sin tareas
- **THEN** los títulos, estados, tareas y datos de Git se alinean bajo «Especificación», «Estado», «Tareas» y «Git» respectivamente
- **AND** las dos primeras filas muestran junto al recuento una barra parcial y otra completa, y la tercera deja libre el espacio de tareas sin desplazar Git.

#### Scenario: Nombres largos en el lateral
- **WHEN** el panel izquierdo mide 28 o 22 columnas y contiene «gestionar-reservas-entrada» y «gestionar-reservas-salida»
- **THEN** ambos títulos se leen completos en sus propias filas, con el estado debajo y los datos de Git a continuación
- **AND** el recuento se alinea a la derecha junto al estado o pasa entero a la línea siguiente si falta espacio
- **AND** en español y en inglés se siguen leyendo el número y la alerta de una PR en conflicto.

#### Scenario: Redimensionado durante el trabajo
- **WHEN** se estrecha y vuelve a ampliar la lista mientras un agente trabaja en una entrada de título largo
- **THEN** se conservan el filtro, el orden, la entrada abierta y la posición del cursor sobre la misma entrada
- **AND** el indicador animado permanece junto al estado de su fila sin alterar letras del título, cifras ni otras filas.

### Requirement: Reconocer y activar una fila completa

Trama debe (SHALL) distinguir la entrada abierta y el cursor de teclado con marcas visibles que no dependan solo del color. Cada fila debe ofrecer una única parada de navegación y poder activarse desde cualquiera de sus líneas de contenido.

#### Scenario: Explorar sin perder la referencia
- **WHEN** con una especificación abierta se baja una fila con la flecha y se pasa el puntero sobre una tercera
- **THEN** la fila abierta mantiene su marca, la segunda muestra el cursor y el resaltado en toda su altura y la tercera solo recibe el efecto del puntero
- **AND** el documento sigue abierto hasta activar otra fila y al pulsar Intro se activa la segunda.

#### Scenario: Activación desde los detalles
- **WHEN** se pulsa la última línea de Git de una fila de varias líneas
- **THEN** se activa la misma entrada que al pulsar su título o la celda correspondiente del mapa
- **AND** las cabeceras y los separadores no añaden pasos al navegar con las flechas ni entradas al mapa.

### Requirement: Editar el Markdown del documento abierto

Trama debe (SHALL) mostrar los documentos directamente en el editor multilínea de GPUI sin botón Editar. La edición manual debe estar disponible para archivos locales editables de cambios activos y especificaciones vigentes, con controles de teclado y ratón en el idioma de la interfaz.

#### Scenario: Edición de un requisito de un cambio activo
- **WHEN** se abre el segundo de dos documentos de requisitos en GPUI
- **THEN** el editor recibe el foco y muestra el Markdown de ese segundo documento con sus marcadores, líneas en blanco y sangría originales
- **AND** escribir «m», pulsar Intro y pegar otra línea modifica únicamente el borrador, sin iniciar un agente, abrir otra aplicación ni escribir en disco.

#### Scenario: Edición manual y modificación asistida
- **WHEN** se consulta una especificación vigente local con permisos de escritura
- **THEN** el editor permite corregir directamente su archivo y muestra qué archivo se va a editar
- **AND** «Modificar» o M desde la previsualización conserva el flujo del agente para proponer un cambio con las diferencias.

#### Scenario: Documentos protegidos y ausencia de archivo
- **WHEN** se consulta un cambio archivado, un documento de HEAD sin copia local o un archivo sin permiso de escritura
- **THEN** se conserva la previsualización del contenido disponible sin habilitar la edición ni restaurar archivos
- **AND** si todavía no hay documento, el mensaje de espera tampoco se puede editar.

#### Scenario: Interfaz en inglés
- **WHEN** se abre un documento editable con la interfaz en inglés y se accede al editor
- **THEN** se ofrecen «Save» y «Cancel» y se conserva el idioma original del documento.

### Requirement: Guardar o descartar la edición manual

Trama debe (SHALL) escribir solo al elegir «Guardar» y únicamente en el archivo abierto en su copia de trabajo. Tras guardar o cancelar, debe volver al editor integrado del mismo documento y conservar la selección. Los cambios pendientes deben quedar protegidos frente a salidas involuntarias.

#### Scenario: Guardar en la copia seleccionada
- **WHEN** existen dos copias de la misma propuesta y se cambia `# Reservas` por `# Butacas` en la copia de la rama del cambio y se pulsa «Guardar»
- **THEN** la vista muestra el título «Butacas» y al reabrir el editor aparece `# Butacas`
- **AND** solo cambia esa línea en el archivo de la rama y la copia del proyecto original queda intacta.

#### Scenario: Cancelar una corrección
- **WHEN** se modifica una lista y se pulsa «Cancelar» y se confirma el descarte
- **THEN** se vuelve a ver la lista guardada sin haber escrito en el archivo.

#### Scenario: Salida accidental con cambios pendientes
- **WHEN** se intenta cambiar de documento, cerrar la pestaña o salir de Trama con cambios sin guardar
- **THEN** se puede seguir editando con el borrador intacto y la salida no descarta ni guarda cambios sin una decisión explícita.

### Requirement: Proteger la edición ante cambios externos y errores

Trama debe (SHALL) conservar el borrador durante los refrescos y evitar sobrescribir un documento que haya cambiado o desaparecido desde que comenzó la edición. Si no puede guardar, debe explicar el motivo y mantener el texto disponible para copiarlo o reintentar.

#### Scenario: Escritura de otro proceso
- **WHEN** un agente cambia el archivo durante la edición, se refresca el catálogo y se pulsa «Guardar»
- **THEN** se avisa del conflicto, se conserva el borrador en el editor y se mantiene intacta la versión del agente
- **AND** al descartar el borrador se previsualiza la versión del agente.

#### Scenario: Error de escritura o pérdida del destino
- **WHEN** se pulsa «Guardar» después de perder el permiso de escritura o de que se retire el archivo
- **THEN** se informa del fallo en el idioma activo y se conserva el borrador sin truncar, recrear ni sustituir el archivo por otro.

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

### Requirement: Priorizar coincidencias por nombre

Trama debe (SHALL) mostrar primero las entradas cuyo nombre visible coincida y después las que coincidan solo por contenido. Cada entrada debe aparecer una sola vez y conservar su orden relativo dentro de su grupo según la lista sin búsqueda del filtro activo.

#### Scenario: Prioridad y desempate con varias coincidencias
- **WHEN** la lista inicial contiene en orden `cobros`, `pago-movil`, `pedidos` y `validar-pago`, y se busca «pago»
- **AND** el texto aparece en varios documentos de `cobros` y `pago-movil`, en el contenido de `pedidos` y solo en el nombre de `validar-pago`
- **THEN** la lista muestra exactamente `pago-movil`, `validar-pago`, `cobros` y `pedidos`, en ese orden.

### Requirement: Navegar por los resultados de la búsqueda

Trama debe (SHALL) mantener la selección, el lector y el mapa de actividad asociados a los resultados visibles y permitir recuperar la lista completa del filtro activo desde el buscador.

#### Scenario: Selección que deja de coincidir
- **WHEN** una consulta excluye la entrada seleccionada y deja dos resultados
- **THEN** se selecciona el primero y el lector muestra su documento disponible
- **AND** al pulsar la segunda celda del mapa se selecciona y se abre el segundo resultado de la lista.

#### Scenario: Ningún resultado
- **WHEN** la consulta no coincide con ninguna entrada de una lista con datos
- **THEN** se indica que no hay coincidencias, el campo sigue editable y no quedan filas, celdas ni documentos de la selección anterior visibles.

#### Scenario: Recuperación de la lista
- **WHEN** se borra la consulta o se dejan únicamente espacios
- **THEN** vuelven todas las entradas del filtro activo en su orden original y el mapa vuelve a corresponder a esa lista.

### Requirement: Paginar las especificaciones del filtro activo

Trama debe (SHALL) dividir el resultado ordenado de Todas, Cambios o Vigentes en páginas consecutivas de 100 especificaciones, salvo la última, que puede contener menos. La lista debe mostrar una sola página a la vez y conservar el orden del filtro sin omisiones ni duplicados.

#### Scenario: Recorrido de tres páginas
- **WHEN** se abre un filtro con 201 entradas y se avanza dos veces con «Siguiente»
- **THEN** la lista contiene sucesivamente las posiciones 1 a 100, 101 a 200 y solo la 201
- **AND** cada avance selecciona la primera especificación de la nueva página y la deja visible.

#### Scenario: Regreso a la página anterior
- **WHEN** se activa «Anterior» al comienzo de la segunda página
- **THEN** se recuperan las primeras 100 especificaciones con la número 100 seleccionada y visible.

#### Scenario: Cambio de filtro
- **WHEN** desde la segunda página de Todas se elige Vigentes con 101 coincidencias
- **THEN** se muestran las primeras 100 vigentes en su orden habitual y queda seleccionada la primera.

#### Scenario: Selección que cambia de posición
- **WHEN** al actualizar el catálogo la especificación seleccionada pasa de la posición 100 a la 101
- **THEN** la lista muestra la segunda página con esa misma especificación seleccionada y conserva el documento abierto si sigue disponible.

#### Scenario: Desaparición de la última página
- **WHEN** se elimina la única entrada de la segunda página de un filtro con 101 resultados y se actualiza la lista
- **THEN** se muestra la primera página con las 100 entradas restantes y una selección válida, sin controles de paginación.

### Requirement: Revelar la paginación al final del primer bloque

Trama debe (SHALL) ocultar toda indicación de paginación en la primera página hasta llegar a la especificación 100. Solo debe ofrecer «Siguiente» después de la última entrada si quedan resultados y «Anterior» al principio si hay una página previa. Ambos controles deben poder activarse por teclado y ratón.

#### Scenario: Hasta cien coincidencias
- **WHEN** el filtro contiene 0, 1, 99 o 100 entradas y se recorre la lista hasta el final
- **THEN** se conserva el estado vacío o se muestran todas las coincidencias sin controles, contadores ni ayudas de paginación.

#### Scenario: Antes de alcanzar la entrada cien
- **WHEN** hay 101 resultados y la entrada 100 aún queda por debajo del área visible de la primera página
- **THEN** no se ve ningún botón, número de página, aviso ni atajo de paginación y el foco no pasa por controles de página antes de esa entrada.

#### Scenario: Primera entrada adicional
- **WHEN** se llega al final de la primera página con 101 resultados
- **THEN** «Siguiente» aparece inmediatamente después de la especificación 100
- **AND** desplazarse hasta ese control mantiene la primera página y activarlo muestra la entrada 101 con «Anterior» y sin «Siguiente».

#### Scenario: Última página completa
- **WHEN** se llega al final de la segunda página con exactamente 200 resultados
- **THEN** la entrada 200 cierra la lista sin ofrecer una tercera página.

### Requirement: Ordenar el filtro Todas por trabajo pendiente

En «Todas», Trama debe (SHALL) mostrar primero las entradas en estado «Pendiente», después las entradas en estado «Hecha» cuyo trabajo esté sin integrar en la base seleccionada y pendiente de subir a GitHub, y finalmente las demás. Debe conservar cada entrada una sola vez y mantener el orden relativo previo dentro de cada grupo.

#### Scenario: Catálogo mixto
- **WHEN** el orden previo es A en curso, B pendiente, C en revisión, D pendiente, E vigente, F hecha e integrada y G hecha con trabajo sin integrar y sin subir a GitHub
- **THEN** «Todas» muestra B, D, G, A, C, E, F en ese orden.

#### Scenario: Trabajo local por publicar
- **WHEN** tres cambios hechos están fuera de la base y tienen respectivamente una rama aún sin publicar en GitHub, commits locales por subir y archivos publicables modificados tras la última subida
- **THEN** los tres aparecen en el segundo grupo, en su orden relativo anterior.

#### Scenario: Solo falta una de las dos operaciones
- **WHEN** una rama hecha está sincronizada con GitHub pero fuera de la base y otra ya se integró en la base aunque su rama nunca se publicó en GitHub
- **THEN** ambas quedan en el grupo general.
- **AND** una rama que solo está atrasada respecto a GitHub tampoco recibe prioridad por subida.

#### Scenario: La base elegida difiere de main
- **WHEN** la base es `develop` y una especificación hecha tiene una revisión sin subir a GitHub que ya está en `main` pero falta en `develop`
- **THEN** la especificación aparece en el segundo grupo y conserva la indicación de integración en `main`.
- **WHEN** se elige `main` como base y se actualiza la lista
- **THEN** la misma especificación pasa al grupo general aunque después llegue una comprobación anterior de `develop`.

#### Scenario: Información de Git insuficiente
- **WHEN** un cambio hecho carece de rama propia, no tiene destino GitHub o no se puede comprobar la integración o la subida pendiente
- **THEN** permanece visible en el grupo general y las entradas pendientes siguen primero.

#### Scenario: Actualización con la lista enfocada
- **WHEN** se confirma que el trabajo de la especificación seleccionada del segundo grupo se ha subido a GitHub y sigue fuera de la base
- **THEN** pasa al grupo general y el resaltado, el documento abierto y la celda seleccionada del mapa siguen correspondiendo a la misma especificación.

#### Scenario: Filtros específicos
- **WHEN** se cambia de «Todas» a «Cambios» o «Vigentes»
- **THEN** cada filtro conserva su contenido y orden anteriores sin aplicar las prioridades de «Todas».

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

### Requirement: Mantener la lectura al actualizar los resultados

Trama debe (SHALL) actualizar la lista y el mapa en el mismo orden al cambiar la subpestaña o recibir nuevos estados, sin abrir otro documento ni iniciar operaciones de publicación. Debe conservar el cursor en la misma entrada si permanece visible y situarlo en la primera coincidencia si desaparece y quedan resultados.

#### Scenario: Fin del último turno activo
- **WHEN** termina la actividad del único cambio de Trabajando mientras se lee su diseño
- **THEN** la subpestaña sigue activa, se indica que no hay coincidencias y quedan vacíos la tabla y el mapa, sin selección navegable
- **AND** el diseño sigue abierto y al volver a Todos su fila recupera la marca de documento abierto.

#### Scenario: Cambio del conjunto visible
- **WHEN** el filtro contiene A, B y C en ese orden, el cursor está en B y B deja de cumplir el criterio
- **THEN** la lista y el mapa muestran A y C en ese orden, el cursor queda en A y activar la segunda celda abre C.

### Requirement: Ofrecer el cierre del cambio abierto

Trama debe (SHALL) mostrar el botón «Marcar como completada» en el detalle de cada cambio activo editable si y solo si su plan contiene al menos una tarea y todas están marcadas según el recuento de Progreso. Debe actualizar su visibilidad al cambiar de entrada o refrescar el plan.

#### Scenario: Cambio sincronizado desde fuera
- **WHEN** se abre desde «Cambios» o «Todas» un cambio importado con 3/3 tareas, sin rama propia ni sesión de agente
- **THEN** se muestra el botón y el cambio permanece «En revisión» hasta que se archive.

#### Scenario: Última tarea y reapertura
- **WHEN** un cambio local pasa de 2/3 a 3/3 y después vuelve a 2/3
- **THEN** el botón está inicialmente oculto, aparece al completar la última tarea y desaparece al reabrirla.

#### Scenario: Ninguna tarea verificable
- **WHEN** falta el plan, resulta ilegible, está vacío o solo contiene casillas dentro de bloques de código
- **THEN** el botón permanece oculto.

#### Scenario: Entrada ajena al cierre
- **WHEN** se pasa de un cambio completo a un borrador, una capacidad vigente, un cambio archivado o una vista de solo lectura
- **THEN** el botón deja de mostrarse aunque la nueva entrada tenga tareas marcadas.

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

### Requirement: Abrir un documento concreto por su identidad

Trama debe (SHALL) permitir a un agente autorizado enumerar y abrir en el lector un documento por proyecto, copia u origen, entrada y ruta relativa de catálogo. Debe devolver la identidad del documento visible sin depender del título traducido, el filtro ni el orden de las flechas.

#### Scenario: Entradas homónimas y requisitos anidados
- **WHEN** hay una capacidad vigente, un cambio activo y un archivo con el mismo título y se pide `specs/sala/butacas/spec.md` del cambio activo desde Vigentes
- **THEN** se identifica la entrada activa de la copia solicitada, se ajusta el filtro para mostrarla y el lector muestra los requisitos de sala/butacas
- **AND** se confirma la ruta y la entrada exactas sin alterar la selección de las demás pestañas.

#### Scenario: Diseño durante el desarrollo
- **WHEN** se pide `design.md` desde una conversación asociada a un cambio con propuesta, diseño y tareas
- **THEN** el panel central muestra directamente el diseño y la conversación sigue disponible en el mismo proceso.

#### Scenario: Lectura desde HEAD
- **WHEN** se abre un documento enumerado en un catálogo disponible únicamente en HEAD
- **THEN** el lector muestra la versión del origen solicitado sin crear una copia de trabajo ni habilitar la edición.

#### Scenario: Referencia inválida o fuera de la raíz
- **WHEN** el documento desaparece tras enumerarlo, no pertenece a la entrada o su ruta o enlace sale de la raíz autorizada
- **THEN** la solicitud falla sin mostrar contenido ajeno, abrir el primer documento como sustituto ni cambiar la selección previa.

### Requirement: Confirmar el borrado de la entrada abierta

Trama debe (SHALL) ofrecer «Borrar» por teclado y ratón en el detalle de borradores, cambios activos, propuestas archivadas y especificaciones vigentes locales con permisos de escritura. Antes de borrar debe identificar el tipo, nombre, copia de trabajo y ruta, explicar el alcance y solicitar confirmación explícita en el idioma de la interfaz.

#### Scenario: Confirmación desde un documento de la propuesta
- **WHEN** se lee el diseño de un cambio activo y se pulsa «Borrar» con el cursor de la lista sobre otra fila
- **THEN** el diálogo identifica el cambio abierto y advierte que se eliminará toda su carpeta, incluidos los archivos sin seguimiento, sin opción de deshacer en Trama
- **AND** «Cancelar» tiene el foco inicial y todavía no se ha eliminado nada.

#### Scenario: Cancelación en inglés
- **WHEN** se activa «Delete» con Intro sobre una especificación vigente y se pulsa Esc o se elige «Cancel»
- **THEN** se cierra el diálogo en inglés y se mantienen los archivos, la selección y el documento abierto.

#### Scenario: Entradas protegidas
- **WHEN** se abre una entrada de solo lectura de HEAD o un destino sin permisos de escritura
- **THEN** el borrado no está habilitado y no se restauran archivos.

### Requirement: Borrar un borrador local

Trama debe (SHALL) permitir quitar del catálogo local un borrador sin sesión desde «Cambios» → «Todos», con confirmación explícita y sin eliminar archivos y retirando la rama administrada verificada si es seguro.

#### Scenario: Confirmar el borrado de un borrador
- **WHEN** se abre un borrador sin sesión y se confirma «Borrar»
- **THEN** desaparece el registro local y no vuelve al reiniciar Trama
- **AND** se conservan la copia de trabajo, los archivos y el historial de sesiones. Se retira la rama identificada en el aviso.

#### Scenario: Conservar el borrador o la propuesta
- **WHEN** se cancela el diálogo, hay una sesión asociada abierta o aparece una propuesta en la copia antes de confirmar
- **THEN** Trama conserva el registro y sus archivos.

#### Scenario: Varias propuestas posibles
- **WHEN** la clave identifica una rama integrada y varias carpetas podrían corresponder al borrador
- **THEN** el aviso explica que se retirarán el registro y la rama, conservando todas las carpetas
- **AND** si cambia la lista antes de confirmar se cancela el borrado.

### Requirement: Limitar la eliminación al destino confirmado

Trama debe (SHALL) borrar solo la carpeta activa o archivada o el archivo `spec.md` confirmado. Debe conservar el desarrollo, historial, sesiones y copias. Debe retirar la rama administrada y la remota identificadas en el aviso. Si la ruta está en main, debe advertir de la publicación y exigir confirmación de la subida. Debe bloquear el borrado si hay desarrollo sin integrar o no puede validar la asociación.

#### Scenario: Descartar un cambio con tareas incompletas
- **WHEN** se confirma el borrado de `openspec/changes/reservas` con 1/3 tareas
- **THEN** desaparece la carpeta con los metadatos, propuesta, diseño, tareas, deltas y demás archivos
- **AND** se conservan la capacidad vigente, el cambio archivado homónimo y el cambio de otra copia.

#### Scenario: Retirar una capacidad con descendientes
- **WHEN** el diálogo indica que solo se eliminará `openspec/specs/ventas/spec.md` y se confirma
- **THEN** desaparece ese archivo y se conservan `ventas/notas.md`, `ventas/pagos/spec.md` y las propuestas que contienen deltas de ventas.

#### Scenario: Retirar un archivo histórico
- **WHEN** dos carpetas de archivo tienen el mismo nombre de cambio y distinta fecha
- **THEN** solo se elimina la carpeta fechada confirmada.

#### Scenario: Publicación en main
- **WHEN** se pulsa «Borrar y subir a main» tras revisar la ruta, la rama y el remoto
- **THEN** el commit publicado contiene únicamente la eliminación documental y el código se conserva
- **AND** si el remoto rechaza el envío atómico se conservan los documentos y la rama local.

#### Scenario: Desarrollo exclusivo
- **WHEN** la rama contiene commits de desarrollo fuera de main o modificaciones locales en archivos versionados
- **THEN** Trama explica el bloqueo y conserva los archivos y las referencias.

### Requirement: Proteger el destino y el trabajo en curso

Trama debe (SHALL) verificar al confirmar que el destino sigue siendo el mismo, editable, seguro y sin modificaciones desde el aviso. Debe impedir el borrado si la entrada tiene una edición sin guardar, un agente trabajando o un cierre en curso, e indicar la causa del bloqueo.

#### Scenario: Cambio externo durante el diálogo
- **WHEN** antes de confirmar se modifica un delta, aparece otro archivo en la propuesta, desaparece el destino o se pierde el permiso de escritura
- **THEN** se cancela la operación sin borrar ni recrear archivos y se avisa de que hay que revisar de nuevo el destino.

#### Scenario: Ruta insegura
- **WHEN** un enlace simbólico sustituye una carpeta de la ruta o el archivo vigente antes de confirmar
- **THEN** se rechaza la operación sin seguir el enlace ni eliminarlo.

#### Scenario: Actividad en otra pestaña
- **WHEN** otra pestaña tiene un borrador sin guardar, un turno de agente activo o un archivado en curso sobre la misma entrada de la misma copia
- **THEN** Trama impide borrar esa entrada y conserva el borrador o la operación en curso.

### Requirement: Reflejar el resultado del borrado en el catálogo

Trama debe (SHALL) actualizar el catálogo, el mapa y el lector tras el intento sin reiniciar, conservando el filtro, la subpestaña y la búsqueda. Solo debe anunciar el éxito cuando haya eliminado el destino completo.

#### Scenario: Último resultado de una búsqueda
- **WHEN** se elimina la única coincidencia de una búsqueda en Vigentes
- **THEN** se muestra el estado sin coincidencias, sin celdas ni documento residual
- **AND** al limpiar la búsqueda y al reabrir el proyecto la entrada eliminada sigue ausente.

#### Scenario: Quedan otras entradas
- **WHEN** se borra la única fila de la segunda página de 101 resultados
- **THEN** se vuelve a la primera página con 100 filas, el mapa correspondiente y una selección válida cuyo documento sustituye al eliminado.

#### Scenario: Fallo del sistema de archivos
- **WHEN** el sistema devuelve un error durante el borrado
- **THEN** Trama identifica la ruta afectada y el motivo en el idioma activo, vuelve a leer el estado real y no anuncia éxito.

### Requirement: Alternar entre la lista y el árbol Git

Si se conserva el modo heredado con árbol Git, Trama debe (SHALL) en ese modo abrir cada proyecto nuevo en la lista y ofrecer en el propio panel un botón accesible por teclado y ratón que indique la vista de destino. Al alternar debe sustituir una vista por la otra en el mismo espacio y conservar el contexto de lectura por pestaña.

GPUI debe (SHALL) conservar la lista sin ofrecer el árbol Git. Los escenarios de árbol siguientes solo describen el modo heredado opcional.

#### Scenario: Ida y vuelta desde la segunda página
- **WHEN** se pulsa «Árbol Git» en la segunda página de Cambios con una búsqueda activa, un diseño abierto y el cursor en otra fila
- **THEN** el árbol sustituye a la lista, sus filtros, búsqueda y paginación, el mapa de la lista queda inactivo y el diseño sigue abierto
- **AND** al activar «Especificaciones» con Intro se recuperan filtro, consulta, página, desplazamiento, cursor, mapa y documento si los datos siguen iguales.

#### Scenario: Actualización mientras se consulta el árbol
- **WHEN** desaparece la única coincidencia de la segunda página durante la consulta del árbol y se vuelve a la lista
- **THEN** se aplica la búsqueda al catálogo actualizado y se muestra la primera página con una selección válida y el mapa correspondiente.

#### Scenario: Dos proyectos abiertos
- **WHEN** se deja el primero en el árbol, se abre otro proyecto y se vuelve al primero
- **THEN** el segundo empieza en su lista y el primero recupera su árbol sin mezclar ramas ni documentos.

#### Scenario: Panel compacto
- **WHEN** se alternan las vistas en un panel de 22 columnas en español y en inglés
- **THEN** el botón muestra «Árbol Git» o «Especificaciones» y «Git tree» o «Specifications» respectivamente, sin solapar los controles
- **AND** se pueden leer nombres largos y estados traducidos mediante desplazamiento vertical sin depender del color.

### Requirement: Representar ramas y especificaciones en el historial

Si se conserva el modo heredado con árbol Git, Trama debe (SHALL) en ese modo dibujar un árbol de solo lectura con la base seleccionada, las ramas locales y sus conexiones de historial verificables. Debe identificar las especificaciones asociadas de todo el proyecto con independencia del filtro, la búsqueda y la página de la lista.

GPUI debe (SHALL) conservar la lista sin ofrecer el árbol Git. Los escenarios de árbol siguientes solo describen el modo heredado opcional.

#### Scenario: Bifurcación y fusión
- **WHEN** de un mismo commit parten dos ramas de cambios y solo una vuelve a la base mediante un commit de fusión
- **THEN** se ve el origen común, la conexión de regreso de la rama fusionada y la línea abierta de la otra
- **AND** cada rama muestra su nombre y el cambio correspondiente, aunque se llegara desde una búsqueda sin resultados.

#### Scenario: Asociaciones ausentes
- **WHEN** hay una rama local sin vínculo, un cambio archivado con rama y una capacidad vigente homónima sin rama
- **THEN** se identifica la primera como «Sin especificación», se vincula la rama del cambio solo al archivado y se muestra la vigente en «Sin rama propia».

#### Scenario: Consulta sin efectos sobre Git
- **WHEN** se abre, recorre y cierra el árbol con archivos locales modificados
- **THEN** permanecen iguales la rama activa, las referencias, el índice, los archivos y los directorios de trabajo.

#### Scenario: Seguir una rama visualmente
- **WHEN** se consulta una fusión con commits en dos ramas
- **THEN** se pueden seguir las líneas de ambas ramas desde el nodo de fusión hasta el origen común sin buscar referencias numéricas
- **AND** las ramas que apuntan a la misma revisión comparten nodo y conservan sus nombres y estados.

#### Scenario: Ampliar el historial
- **WHEN** se amplía el gráfico en una terminal de 120 columnas
- **THEN** se leen los carriles, el asunto de cada commit visible, su autor, fecha y hash abreviado en columnas alineadas
- **AND** al reducirlo se recupera el documento abierto sin modificar el repositorio.

### Requirement: Distinguir la integración en la base del árbol

Si se conserva el modo heredado con árbol Git, Trama debe (SHALL) en ese modo identificar la base elegida y mostrar para cada rama comparada «Integrada», «Sin integrar» o «Sin verificar» según la evidencia disponible sobre su trabajo actual. Debe renovar la comparación al abrir el árbol, al actualizar el catálogo o al cambiar la base.

GPUI debe (SHALL) conservar la lista sin ofrecer el árbol Git. Los escenarios de árbol siguientes solo describen el modo heredado opcional.

#### Scenario: Publicación y tareas independientes de la integración
- **WHEN** una rama limpia apunta a un antepasado de la base y otra publicada tiene un commit posterior a la bifurcación que sigue fuera de la base
- **THEN** la primera aparece «Integrada» y la segunda «Sin integrar» aunque ambas especificaciones estén hechas.

#### Scenario: Integración con cambio de hash
- **WHEN** la base contiene el commit de fusión confirmado para la revisión exacta de una rama limpia tras un squash
- **THEN** aparece «Integrada» aunque el hash original quede fuera del historial de la base
- **AND** si se añade trabajo local pendiente, al refrescar aparece «Sin integrar».

#### Scenario: Cambio de base con respuesta tardía
- **WHEN** una revisión está en main y fuera de develop y se cambia la base de main a develop mientras sigue en curso la consulta anterior
- **THEN** el árbol identifica develop y muestra «Sin integrar» incluso después de llegar la respuesta de main
- **AND** la lista conserva su indicación de integración en main.

#### Scenario: Historial incompleto
- **WHEN** faltan objetos necesarios para comparar una rama
- **THEN** aparece «Sin verificar» sin inventar conexiones y las demás ramas comprobables conservan sus estados.

#### Scenario: Proyecto sin historial disponible
- **WHEN** se abre el árbol en una carpeta sin Git, en un repositorio sin commits o cuando falla la lectura del repositorio
- **THEN** se explica la situación en el idioma activo y se puede volver a la lista con el mismo botón.

### Requirement: Dibujar las ramas junto a las filas del escritorio

Solo en el escritorio GPUI, Trama debe (SHALL) dibujar en el margen izquierdo de la lista un gráfico de solo lectura con la base seleccionada y las ramas propias de las entradas visibles. Debe representar las derivaciones verificables entre ellas y distinguir las entradas sin rama. El dibujo pertenece a cada fila y carece de controles propios.

#### Scenario: Dos ramas de una base común
- **WHEN** dos cambios visibles parten de develop, acumulan varios commits y existe otra rama sin especificación
- **THEN** se ven dos bifurcaciones de un mismo tronco alineadas con sus filas, sin nodos de commits, filas de base ni trazos de la rama ajena.

#### Scenario: Especificación recién creada sin rama
- **WHEN** se crea una especificación sin asociarle una rama y se refresca el catálogo
- **THEN** sigue visible una sola vez en Todas y en cada filtro que le corresponda, en su posición habitual, con una marca aislada y con las mismas acciones disponibles
- **AND** si después se le asocia una rama, el gráfico sustituye la marca por el ramal sin duplicar la entrada.

#### Scenario: Entrada externa sin rama
- **WHEN** una vigente creada fuera de Trama comparte título con una propuesta archivada que tiene rama propia
- **THEN** ambas conservan su lugar en Todas y únicamente la propuesta tiene un ramal
- **AND** la vigente muestra una marca aislada también al elegir Vigentes.

#### Scenario: Hija antes que su origen
- **WHEN** B procede de la rama de A y la lista muestra B, C y A en ese orden
- **THEN** un trazo secundario conecta B con A sin atribuir C a esa derivación y se conserva la secuencia B, C, A
- **AND** al filtrar A se indica que el origen de B queda fuera de vista sin añadir A ni simular una salida directa desde la base.

### Requirement: Mostrar la integración de cada rama en el margen

El gráfico de GPUI debe (SHALL) distinguir por forma una rama abierta con trabajo sin integrar en la base seleccionada, una integrada y una cuya integración no se puede verificar. El estado de las tareas, la publicación y la presencia de una solicitud de integración son independientes de esta comparación.

#### Scenario: Trabajo hecho con distinto resultado de integración
- **WHEN** dos propuestas hechas tienen ramas que parten de main y solo la primera está integrada en esa base, aunque ambas estén publicadas
- **THEN** el primer ramal vuelve al tronco y el segundo queda abierto, distinguibles incluso sin color.

#### Scenario: Base distinta del destino de la solicitud
- **WHEN** una rama integrada en main tiene trabajo fuera de develop y se elige develop mientras queda una consulta de main en curso
- **THEN** el gráfico muestra la rama abierta tras verificar develop y conserva ese resultado al llegar la respuesta anterior sin modificar los indicadores de publicación de la fila.

#### Scenario: Información incompleta
- **WHEN** una rama asociada carece de historial suficiente y otra entrada carece de rama
- **THEN** la primera muestra una marca de estado desconocido distinta de la marca sin rama y de ambos estados verificados, sin sugerir una fusión.

### Requirement: Respetar la secuencia y la interacción del catálogo al dibujar

Trama debe (SHALL) ajustar el gráfico de GPUI a las filas que entrega el catálogo después de ordenar, filtrar, buscar y paginar. Debe conservar contenido, selección, navegación, documento y correspondencia con el mapa de actividad según las reglas vigentes.

#### Scenario: Orden de trabajo distinto del historial
- **WHEN** Todas entrega dos pendientes B y D, una hecha G sin integrar y pendiente de subir, y las demás A, C, E y F, con fechas de commits en sentido inverso
- **THEN** la lista y el mapa mantienen B, D, G, A, C, E, F una sola vez y cada marca corresponde a su entrada.

#### Scenario: Búsqueda y paginación
- **WHEN** una búsqueda devuelve 101 entradas con coincidencias por nombre antes que por contenido y se pasa a la segunda página
- **THEN** solo se dibuja la entrada 101 en esa página y al volver se recuperan las mismas 100 primeras en su orden
- **AND** al cambiar a una subpestaña de Cambios o a Pendientes solo se dibujan las filas del nuevo resultado en su orden habitual.

#### Scenario: Panel estrecho y selección
- **WHEN** se estrecha el panel con un título largo y se pulsa el margen de esa fila
- **THEN** el dibujo permanece alineado sin tapar título ni estado y se obtiene la misma selección y lectura que al pulsar el título
- **AND** el teclado recorre la fila en una sola parada y un refresco exclusivo del gráfico conserva el documento abierto.
