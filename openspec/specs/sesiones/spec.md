# Persistencia, sesiones libres y terminal

## Purpose

Mantener procesos independientes incluso al cambiar de vista o cerrar Trama.

## Requirements

### Requirement: Mantener procesos en segundo plano

Trama debe (SHALL) ejecutar las sesiones en tmux y guardar sus asociaciones en SQLite.

#### Scenario: Reapertura tras salir del panel
- **WHEN** se sale con F10 y se vuelve a iniciar Trama con el servidor tmux vivo
- **THEN** las sesiones activas se pueden recuperar.

### Requirement: Aislar las conversaciones libres

Trama debe (SHALL) abrir una pestaña nueva en la raíz de la instalación por cada Ctrl+N.

#### Scenario: Dos conversaciones independientes
- **WHEN** se crean dos sesiones libres y se alterna entre ellas
- **THEN** las terminales son independientes y conservan sus procesos.

### Requirement: Abrir la shell del proyecto

Trama debe (SHALL) iniciar o recuperar una terminal de comandos por proyecto con F5 o el botón Terminal y mostrarla en el modo guardado. Al recuperar una shell desde F3 debe (SHALL) aplicar el mismo modo en el proyecto correspondiente.

#### Scenario: Shell con una rama seleccionada
- **WHEN** hay una especificación en un worktree y se abre la shell
- **THEN** el directorio inicial corresponde a la raíz del proyecto.

#### Scenario: Apertura en la vista central
- **WHEN** se abre la terminal con «Vista central» mediante F5 o el botón Terminal
- **THEN** la shell ocupa el lugar del contenido central en la pestaña del proyecto, recibe el foco y el panel inferior permanece oculto.

#### Scenario: Apertura desde abajo
- **WHEN** se consulta un documento o una conversación y se abre la terminal con «Panel inferior» mediante F5 o el botón Terminal
- **THEN** la terminal se despliega desde el borde inferior hacia arriba en la misma pestaña y recibe el foco
- **AND** la parte superior sigue mostrando el documento o la conversación y permite interactuar con ellos.

#### Scenario: Recuperación desde Sesiones
- **WHEN** se elige con F3 la shell activa de otro proyecto
- **THEN** se activa el proyecto de esa shell y se enfoca la sesión elegida en el modo guardado sin iniciar otra.

#### Scenario: Reutilización al cambiar de modo
- **WHEN** se cambia de directorio en la shell, se vuelve al documento y se abre la terminal en el otro modo
- **THEN** se recuperan el mismo proceso y directorio y solo hay una vista de esa shell.

### Requirement: Transmitir entradas válidas

Trama debe (SHALL) reenviar a la terminal el texto y las combinaciones de teclas compatibles.

#### Scenario: Modificador sin otra tecla
- **WHEN** la terminal exterior informa de una tecla Shift aislada
- **THEN** el nombre de la tecla no se escribe en la conversación.

### Requirement: Compartir texto entre Trama y el escritorio

Trama debe (SHALL) copiar y pegar texto mediante el portapapeles del sistema cuando estén disponibles las herramientas de Wayland o X11.

#### Scenario: Selección en el documento
- **WHEN** la persona selecciona un fragmento de una especificación con el ratón y pulsa Ctrl+C
- **THEN** se copia solo el texto seleccionado.

#### Scenario: Texto enviado a la terminal
- **WHEN** se pulsa Ctrl+V con la terminal del agente enfocada
- **THEN** el texto se pega en la sesión de tmux correspondiente sin añadir una pulsación de Intro.

#### Scenario: Interrumpir una orden
- **WHEN** se pulsa Ctrl+C sin texto seleccionado en una terminal
- **THEN** el proceso de la sesión recibe la combinación de interrupción.

#### Scenario: Copia de un documento completo
- **WHEN** se pulsa Copiar en la barra del documento
- **THEN** el portapapeles recibe el Markdown de ese documento.

### Requirement: Manejar el panel inferior de la terminal

Trama debe (SHALL) permitir ocultar el panel inferior sin terminar la shell y dirigir la entrada únicamente a la vista enfocada.

#### Scenario: Ocultar y reanudar
- **WHEN** se pulsa F5 con la shell inferior enfocada o se pulsa el control Ocultar del panel
- **THEN** el contenido superior recupera el espacio y el foco, conserva la selección y la posición de lectura y la shell continúa ejecutándose
- **AND** al volver a pulsar F5 se muestra la misma shell con la salida producida mientras estuvo oculta.

#### Scenario: Dos terminales visibles
- **WHEN** hay una conversación arriba y una shell abajo y se alterna el foco entre ambas
- **THEN** solo la terminal enfocada recibe el texto escrito, el pegado y Ctrl+C sin selección
- **AND** al pulsar F5 desde la conversación se enfoca la shell ya visible.

#### Scenario: Cambio de proyecto
- **WHEN** se pasa del proyecto A con su panel abierto al proyecto B y se abre su terminal
- **THEN** solo se muestra la shell de B y al recuperar la de A se conserva su proceso independiente.

#### Scenario: Redimensionar con el panel abierto
- **WHEN** se reduce la ventana de 128 × 32 a 80 × 24 columnas y filas
- **THEN** siguen visibles parte del contenido superior, la línea de entrada de la shell y el control para ocultar el panel.

#### Scenario: Terminar la shell
- **WHEN** la shell del panel inferior termina con `exit`
- **THEN** se retira el panel y el contenido superior recupera el foco
- **AND** la siguiente apertura inicia una shell nueva en la raíz del proyecto.
