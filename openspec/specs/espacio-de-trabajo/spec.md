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

Trama debe (SHALL) ofrecer controles equivalentes por teclado y ratón.

#### Scenario: Reapertura de la misma ruta
- **WHEN** la persona pulsa Ctrl+T y selecciona un proyecto ya abierto
- **THEN** se activa la pestaña existente del proyecto.

### Requirement: Ajustar el ancho

Trama debe (SHALL) permitir cambiar la anchura de los paneles con sus separadores.

#### Scenario: Arrastre del separador
- **WHEN** se arrastra una línea entre columnas
- **THEN** las columnas se ajustan conservando un espacio mínimo para el contenido central.

### Requirement: Adaptar las barras al espacio

Trama debe (SHALL) dar acceso a las barras ocultas en ventanas estrechas.

#### Scenario: Explorador en una sola columna
- **WHEN** la vista principal carece de espacio para el explorador y se pulsa F7
- **THEN** el explorador ocupa la vista y Esc permite volver.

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
