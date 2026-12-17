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
