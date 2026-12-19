# Pestañas y distribución

## Purpose

Cambiar de contexto manteniendo la posición de lectura y los procesos de cada proyecto.

## Requirements

### Requirement: Conservar la selección

Trama debe (SHALL) recordar por pestaña el proyecto, el documento y el filtro seleccionados.

#### Scenario: Volver a una lectura interrumpida
- **WHEN** se vuelve a una pestaña después de abrir otro proyecto
- **THEN** el panel recupera su selección anterior.

### Requirement: Cambiar de pestaña

Trama debe (SHALL) ofrecer controles equivalentes por teclado y ratón. En la barra superior, el catálogo, Archivos, Servicios y Diferencias, cada pestaña debe (SHALL) tener un contorno propio de tres filas y, si está habilitada, permitir la selección en toda su superficie salvo en el cierre de la barra superior. La opción activa de cada grupo debe (SHALL) distinguirse por su forma incluso sin color.

#### Scenario: Reapertura de la misma ruta
- **WHEN** la persona pulsa Ctrl+T y selecciona un proyecto ya abierto
- **THEN** se activa la pestaña existente del proyecto.

#### Scenario: Distinguir la selección y el foco en cada grupo
- **WHEN** se pasa el puntero o el foco de teclado a otra pestaña habilitada sin activarla
- **THEN** cada pestaña conserva las esquinas superiores redondeadas, los laterales propios y la etiqueta en la fila central
- **AND** solo la activa de cada grupo conserva la base abierta hacia su contenido y el acento de selección, mientras las demás muestran una línea inferior
- **AND** al activar la opción enfocada con el teclado se obtiene la misma vista que al pulsarla con el ratón.

#### Scenario: Seleccionar una vista dentro de un panel
- **WHEN** se pulsa con el botón izquierdo la parte superior, el centro, la base, los laterales o el relleno de una pestaña habilitada del catálogo, Archivos, Servicios o Diferencias
- **THEN** se aplica la opción pulsada y, al mostrar el grupo, su marca de selección coincide con la vista elegida
- **AND** las pestañas internas carecen de cierre propio y la pulsación no abre ni cierra proyectos ni ejecuta los controles vecinos.

#### Scenario: Ajustar las pestañas al espacio disponible
- **WHEN** se pasa de 148 × 38 a 80 × 24 y se vuelve al tamaño inicial en español o en inglés, abriendo cada panel mediante su acceso habitual
- **THEN** las opciones de cada grupo interno siguen visibles en una sola banda de tres filas, con etiquetas completas o abreviadas que permiten distinguirlas
- **AND** las zonas de clic coinciden con sus contornos sin cubrir la lista, el árbol, el parche ni las acciones adyacentes.

#### Scenario: Reconocer la pestaña activa
- **WHEN** se muestran dos proyectos contiguos y se cambia del primero al segundo
- **THEN** ambos conservan esquinas superiores redondeadas, laterales separados y el nombre en la fila central
- **AND** solo el segundo tiene la base abierta hacia el contenido y el resaltado de selección del tema
- **AND** el primero muestra una línea que cierra su base.

#### Scenario: Seleccionar un proyecto en toda la altura
- **WHEN** se pulsa con el botón izquierdo el borde superior, el nombre, el indicador, el relleno fuera del cierre, un lateral o la base de una pestaña inactiva
- **THEN** se activa únicamente esa pestaña y se muestra su contenido sin cambiar el número ni el orden de las pestañas.

#### Scenario: Evitar el cierre al apuntar por encima o por debajo
- **WHEN** se hace clic izquierdo en la fila superior o inferior en la misma columna que la × de otra pestaña
- **THEN** se selecciona esa pestaña y todas permanecen abiertas.

#### Scenario: Cerrar una pestaña concreta de la barra superior
- **WHEN** se hace clic izquierdo en la × o en uno de sus dos espacios inmediatos de la fila central, o clic con el botón central sobre la pestaña
- **THEN** se cierra únicamente la pestaña pulsada, aunque estuviera inactiva.

#### Scenario: Pulsar fuera de las pestañas
- **WHEN** se hace clic en el espacio libre de la barra fuera de las pestañas y de los botones
- **THEN** se conservan la selección y todas las pestañas abiertas.

#### Scenario: Navegar con poco ancho y un aviso pendiente
- **WHEN** con seis proyectos de nombres largos y un aviso pendiente se reduce la terminal a 80 columnas por 24 filas y se recorre la barra con las flechas, la rueda o Ctrl+Re Pág y Ctrl+Av Pág
- **THEN** la pestaña activa permanece visible con sus tres filas, su indicador, su nombre abreviado cuando haga falta y su cierre
- **AND** las pestañas se mantienen en una única banda sin solaparse con las flechas, el botón ＋, el aviso ni el contenido del proyecto
- **AND** después de volver a ampliar la terminal, cada clic sigue actuando sobre la pestaña o el control que se ve bajo el puntero.

### Requirement: Acceder a las tareas programadas

Trama debe (SHALL) ofrecer controles equivalentes por teclado y ratón. Desde Inicio, cualquier proyecto o una sesión libre debe poder abrirse o recuperarse una única pestaña global «Tareas programadas», incluso sin proyecto activo y en ventanas estrechas.

#### Scenario: Acceso permanente a las tareas
- **WHEN** se abre «Tareas programadas» con el ratón desde Inicio y se vuelve a solicitar con el teclado desde un proyecto y desde una sesión libre
- **THEN** se activa la misma pestaña con su filtro de búsqueda, su listado actualizado y la acción «Programar tarea»
- **AND** al regresar al proyecto se conserva su selección y al regresar a la sesión se recupera el mismo proceso.

#### Scenario: Acceso en una terminal estrecha
- **WHEN** se reduce la terminal a 48 columnas con varias pestañas abiertas
- **THEN** el acceso a «Tareas programadas» sigue disponible por teclado y ratón sin solapar los demás controles
- **AND** se puede volver al contexto anterior sin cerrar la conversación activa.

### Requirement: Ajustar el ancho

Trama debe (SHALL) permitir cambiar la anchura de los paneles con sus separadores.

#### Scenario: Arrastre del separador
- **WHEN** se arrastra una línea entre columnas
- **THEN** las columnas se ajustan conservando un espacio mínimo para el contenido central.

### Requirement: Adaptar las barras al espacio

Trama debe (SHALL) dar acceso a las barras ocultas en ventanas estrechas. La barra superior debe ofrecer Conexiones desde el inicio, los proyectos y las sesiones libres, con un control compacto cuando falte espacio.

#### Scenario: Explorador en una sola columna
- **WHEN** la vista principal carece de espacio para el explorador y se pulsa F7
- **THEN** el explorador ocupa la vista y Esc permite volver.

#### Scenario: Acceso global a las conexiones
- **WHEN** se activa Conexiones con el teclado o el ratón desde la barra superior
- **THEN** se abre el panel de conexiones de la instancia en el idioma seleccionado, español o inglés
- **AND** Esc devuelve el foco a la vista anterior sin cambiar la pestaña ni la selección.

#### Scenario: Barra superior estrecha con una base Git
- **WHEN** se reduce de 110 a 48 columnas la terminal con un proyecto editable y un nombre de rama largo
- **THEN** se puede seguir abriendo Conexiones desde la barra superior sin solapar los controles de base, actualización o ajustes.

### Requirement: Identificar los accesos del menú inferior

Trama debe (SHALL) presentar cada acción disponible del menú inferior en una sola fila, con un icono propio, la tecla de función destacada y el nombre localizado cuando haya espacio. Cada conjunto forma un único botón que conserva su acción y su posición relativa.

#### Scenario: Cinco accesos durante una conversación
- **WHEN** se muestra una conversación vinculada a una especificación en español en una terminal de 120 columnas
- **THEN** aparecen en orden «F2 Leer especificación», «F3 Sesiones», «F4 Progreso», «F7 Archivos» y «F12 Servicios», cada uno con un icono distinto a la izquierda
- **AND** los cinco usan la misma separación entre icono, tecla y nombre, con al menos una celda libre entre botones y sin invadir la ayuda de la derecha.

#### Scenario: Cambio de vista e idioma
- **WHEN** se vuelve al documento con F2 y se cambia la interfaz a inglés a 120 columnas
- **THEN** «F2 Especificaciones» pasa a «F2 Specifications» y los demás nombres son «Sessions», «Progress», «Files» y «Services»
- **AND** cada acción conserva su icono y su atajo, sin duplicarlos al refrescar la vista.

#### Scenario: Barra compacta y recuperación del ancho
- **WHEN** se reduce la conversación de 120 a 80 y a 60 columnas y se vuelve a 120 en cualquiera de los dos idiomas
- **THEN** los cinco iconos y atajos permanecen completos, separados y pulsables en una fila, aunque se abrevien u omitan nombres para que quepan
- **AND** al recuperar el ancho se restauran los nombres completos y la ayuda contextual.

#### Scenario: Foco y paneles abiertos
- **WHEN** se enfoca un botón o se pasa el puntero sobre él con Archivos o Servicios abierto
- **THEN** el botón recibe un realce visible acorde con el tema y el panel abierto conserva su indicación de selección incluso al mover el foco o el puntero a otro botón
- **AND** al cerrar el panel desaparece su indicación de selección.

#### Scenario: Activación desde el icono
- **WHEN** se pulsa el icono, la tecla dibujada o el nombre de cualquiera de los cinco botones desde la misma vista de proyecto
- **THEN** cada pulsación ejecuta una sola vez la misma acción que la tecla de función correspondiente.

#### Scenario: Inicio sin proyecto
- **WHEN** se muestra Inicio sin proyecto activo a 120 columnas
- **THEN** de los cinco accesos solo aparece «F3 Sesiones» con su icono y se conservan la ayuda y el crédito de Inicio.

### Requirement: Consultar, abrir y cerrar secciones por destino

Trama debe (SHALL) permitir a los agentes autorizados enumerar las secciones de la instancia y de cada pestaña accesible, consultar su visibilidad y pedir explícitamente abrirlas o cerrarlas. Debe devolver el estado efectivo, mantenerlo al repetir una petición satisfecha y respetar los controles de cierre de cada sección.

#### Scenario: Peticiones repetidas en una ventana amplia
- **WHEN** se solicita abrir Archivos dos veces en una pestaña de proyecto a 140 columnas y después cerrarlo dos veces
- **THEN** ambas aperturas devuelven visible y ambos cierres devuelven oculto, sin duplicar el panel ni cambiar el estado de otra pestaña.

#### Scenario: Sección en vista estrecha
- **WHEN** a 60 columnas se abre Servicios desde un documento y se pide cerrar Servicios
- **THEN** se puede consultar la sección mientras ocupa la vista y al cerrarla se recuperan el documento y su posición de lectura.

#### Scenario: Ocultar la terminal inferior
- **WHEN** el agente solicita cerrar la sección de terminal inferior y después volver a abrirla en el mismo proyecto
- **THEN** se oculta la vista y se recupera el mismo proceso con su directorio y contenido, sin cerrar la sesión.

#### Scenario: Diálogo con datos pendientes
- **WHEN** se intenta cerrar Ajustes con una edición pendiente sin indicar una decisión válida o abrir una sección incompatible con ese diálogo
- **THEN** Trama informa del impedimento y mantiene el diálogo, los valores y el foco sin guardar ni descartar cambios.

#### Scenario: Acceso desde Inicio
- **WHEN** se abre y se cierra Sesiones desde Inicio y después se solicita Progreso sin proyecto
- **THEN** el diálogo se abre y devuelve el foco a Inicio al cerrarse, y Progreso informa de que requiere un proyecto sin activar otra pestaña.

### Requirement: Abrir Trama en el navegador desde la barra superior

Trama debe (SHALL) mostrar en el extremo superior derecho de la terminal un icono pequeño y enfocable que indique la disponibilidad de la vista web local. Al activarlo con un clic o con el teclado debe abrir la instancia actual en el navegador predeterminado del equipo.

#### Scenario: Identificar el acceso y consultar el puerto
- **WHEN** la vista local está lista y se pasa el puntero por el icono o se le da foco desde Inicio, un proyecto o una sesión libre
- **THEN** la ayuda muestra «Abrir en el navegador» o «Open in browser» según el idioma y la dirección efectiva `http://localhost:<puerto>/`
- **AND** el icono ocupa una sola posición de la barra y se distingue de Conexiones sin mostrar la dirección de forma permanente.

#### Scenario: Abrir con un solo clic
- **WHEN** se pulsa una vez el icono activo
- **THEN** se solicita una sola apertura en el navegador predeterminado y se ve directamente la instancia del puerto anunciado sin diálogos de configuración ni confirmación adicional
- **AND** al activarlo de nuevo con el teclado se utiliza el mismo puerto sin cambiar la pestaña ni la selección de Trama.

#### Scenario: Barra estrecha con una rama larga
- **WHEN** se reduce la terminal de 110 a 48 columnas y se vuelve a 110 con una rama larga en un proyecto editable
- **THEN** el icono permanece visible y pulsable a la derecha, sin solapar ni dejar fuera de la barra los controles de base, actualización, Conexiones o Ajustes.

#### Scenario: Navegador predeterminado no disponible
- **WHEN** falla la apertura del navegador
- **THEN** Trama conserva la vista de trabajo, explica el fallo en el idioma activo y muestra la dirección local para abrirla manualmente.

#### Scenario: Acceso web no disponible
- **WHEN** la instancia aún no puede servir la vista local
- **THEN** el icono se distingue como inactivo y su activación no lanza el navegador.
