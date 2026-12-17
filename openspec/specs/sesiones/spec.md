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

Trama debe (SHALL) iniciar o recuperar una terminal de comandos por proyecto con F5.

#### Scenario: Shell con una rama seleccionada
- **WHEN** hay una especificación en un worktree y se abre la shell
- **THEN** el directorio inicial corresponde a la raíz del proyecto.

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

### Requirement: Cerrar y restaurar pestañas libres

Trama debe (SHALL) terminar solo la sesión de tmux de la pestaña libre cerrada explícitamente y mantener el acceso a su historial nativo.

#### Scenario: Cierre de una pestaña libre
- **WHEN** la persona cierra una pestaña libre con el ratón o con Ctrl+W
- **THEN** termina su sesión, las demás permanecen activas y la pestaña cerrada no reaparece al reiniciar
- **AND** la conversación guardada por el agente se puede buscar y reanudar desde F3.

#### Scenario: Salida con pestañas abiertas
- **WHEN** se sale de Trama sin cerrar una pestaña libre y la sesión de tmux sigue activa
- **THEN** la pestaña vuelve a abrirse al arrancar.

#### Scenario: Actualización desde una versión sin registro de pestañas
- **WHEN** existe una sesión libre anterior sin registro de pestaña abierta
- **THEN** está disponible desde F3 sin restaurarse automáticamente.
