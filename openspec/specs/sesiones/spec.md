# Persistencia, sesiones libres y terminal

## Purpose

Mantener procesos independientes incluso al cambiar de vista o cerrar Trama.

## Requirements

### Requirement: Mantener procesos en segundo plano

Trama debe (SHALL) ejecutar las sesiones en su servidor persistente de sesiones PTY y guardar sus asociaciones en SQLite.

#### Scenario: Reapertura tras salir del panel
- **WHEN** se sale con F10 y se vuelve a iniciar Trama con el servidor de sesiones vivo
- **THEN** las sesiones activas se pueden recuperar.

### Requirement: Aislar las conversaciones libres

Al pulsar «＋ Sesión libre» o Ctrl+N, Trama debe (SHALL) permitir elegir un agente instalado y, si hay proyecto activo, elegir en cada apertura entre la raíz del proyecto y la de la instalación de Trama. Sin proyecto activo, la carpeta será la de la instalación. Al confirmar, Trama debe iniciar el agente elegido en esa carpeta, en una pestaña nueva e independiente y sin asociar la conversación a una especificación.

#### Scenario: Dos conversaciones independientes
- **WHEN** se crean dos sesiones libres y se alterna entre ellas
- **THEN** las terminales son independientes y conservan sus procesos.

#### Scenario: Elección desde la barra superior o el teclado
- **WHEN** la persona pulsa el botón del proyecto «＋ Sesión libre» o Ctrl+N en una pestaña de proyecto
- **THEN** Trama muestra «Proyecto actual» y «Carpeta de Trama» con sus respectivas rutas y permite elegir con ratón o teclado
- **AND** muestra el agente preseleccionado y permite cambiarlo con ratón o teclado antes de confirmar la carpeta
- **AND** espera la elección sin abrir pestañas ni iniciar procesos, aunque se haya elegido un destino anteriormente.

#### Scenario: Proyecto con una especificación en otra copia de trabajo
- **WHEN** la persona consulta una especificación con un worktree propio y elige «Proyecto actual»
- **THEN** se activa una única pestaña nueva de sesión libre, interna al proyecto en GPUI, y el agente arranca en la raíz del proyecto de la pestaña de origen, fuera del worktree de la especificación
- **AND** al volver a la pestaña de origen se conserva la especificación seleccionada.

#### Scenario: Carpeta común desde distintos proyectos
- **WHEN** la persona elige «Carpeta de Trama» desde dos proyectos diferentes
- **THEN** ambas sesiones libres arrancan en la misma raíz de la instalación de Trama
- **AND** la apertura mantiene intacta la lista de proyectos registrados.

#### Scenario: Cancelación
- **WHEN** la persona pulsa Esc en el selector
- **THEN** vuelve a la pestaña y selección de origen sin crear ninguna pestaña, proceso ni registro de sesión.

#### Scenario: Nueva sesión desde una sesión libre del proyecto
- **WHEN** la persona pulsa «＋ Sesión libre» o Ctrl+N con una sesión libre del proyecto activa
- **THEN** Trama vuelve a ofrecer «Proyecto actual» y «Carpeta de Trama» sin cambiar de pestaña
- **AND** al elegir «Proyecto actual» abre una sesión independiente en la raíz del mismo proyecto y mantiene la anterior abierta.

#### Scenario: Inicio o sesión libre global
- **WHEN** la persona pulsa «＋ Sesión libre» o Ctrl+N desde Inicio o desde una sesión libre global, aunque haya proyectos en otras pestañas
- **THEN** Trama muestra la raíz de la instalación de Trama como destino fijo, sin ofrecer un selector de carpetas, y permite elegir el agente con ratón o teclado
- **AND** solo al confirmar se abre una nueva sesión libre con ese agente en la ruta mostrada.

#### Scenario: Destino inaccesible
- **WHEN** la carpeta elegida ha dejado de estar disponible al confirmar
- **THEN** Trama muestra un error de apertura, conserva la pestaña de origen y no inicia la sesión en otra carpeta.

#### Scenario: Selector en inglés
- **WHEN** la interfaz está en inglés y se solicita una sesión libre desde un proyecto
- **THEN** el selector muestra «Current project» y «Trama folder» con las mismas rutas que en español
- **AND** el control «Agent» ofrece las mismas herramientas que «Agente» y las instrucciones y errores de apertura aparecen en inglés.

#### Scenario: Selección entre los agentes instalados
- **WHEN** solo se detectan Claude Code y Pi y la persona solicita una sesión libre
- **THEN** puede elegir cualquiera de los dos y no puede seleccionar Codex ni OpenCode
- **AND** cambiar de agente sin confirmar no crea pestañas, procesos ni registros de sesión.

#### Scenario: Ejecución del agente elegido
- **WHEN** F9 indica Codex y la persona elige Pi y confirma «Carpeta de Trama»
- **THEN** se inicia únicamente Pi en la ruta indicada con la política de permisos vigente
- **AND** la pestaña y el registro de la sesión identifican a Pi como agente de esa conversación.

#### Scenario: Ningún agente instalado
- **WHEN** se solicita una sesión libre y no se detecta ningún agente compatible
- **THEN** Trama informa en el idioma activo de que no hay agentes disponibles y mantiene la vista de origen sin crear pestañas, procesos ni registros de sesión.

#### Scenario: Agente retirado antes de confirmar
- **WHEN** el ejecutable seleccionado deja de estar disponible entre la elección y la confirmación
- **THEN** Trama identifica el agente que no pudo abrir, conserva la vista de origen y no crea una pestaña ni un registro de sesión ni ejecuta otro agente.

#### Scenario: Selector compacto de sesión libre
- **WHEN** se inicia la elección de una sesión libre desde GPUI
- **THEN** aparece un diálogo pequeño centrado sobre la vista atenuada con los agentes y destinos disponibles y se puede cancelar sin abandonar la vista.

#### Scenario: Distinguir el destino de las pestañas libres
- **WHEN** se abre una sesión libre de proyecto y otra en la carpeta de Trama
- **THEN** en GPUI la primera es accesible en todas las especificaciones del proyecto y la segunda en la barra global
- **AND** al recuperar sesiones se conserva su alcance y cerrar una no afecta a la otra.

### Requirement: Recordar el agente de las sesiones libres

Trama debe (SHALL) preseleccionar el agente general de F9 mientras no haya una elección propia para sesiones libres. Después de cada apertura correcta de una sesión libre nueva, debe recordar localmente el agente confirmado por la persona, incluso si aceptó la preselección. Esta preferencia debe mantenerse entre proyectos y reinicios, de forma independiente del agente de F9.

#### Scenario: Primera apertura con ajustes nuevos o anteriores
- **WHEN** no hay preferencia de sesiones libres y el agente de F9 está disponible
- **THEN** el selector lo muestra preseleccionado, sea Codex u otro agente
- **AND** la persona puede aceptarlo o elegir otro antes de abrir la sesión.

#### Scenario: Una elección para sesiones libres y otra para especificaciones
- **WHEN** con Codex configurado en F9 se abre una sesión libre con Pi, se reinicia Trama y se solicita otra desde otro proyecto
- **THEN** Pi aparece preseleccionado y se puede elegir entre la raíz del nuevo proyecto y la carpeta de Trama
- **AND** F9 conserva Codex y las nuevas conversaciones para proponer, modificar o desarrollar especificaciones siguen usando Codex.

#### Scenario: Cambio del agente general
- **WHEN** se ha recordado Pi para sesiones libres y se guarda Claude Code en F9
- **THEN** el selector de la siguiente sesión libre mantiene Pi preseleccionado si está disponible.

#### Scenario: Sustitución de la última elección
- **WHEN** se abre una sesión libre con Pi y después otra con OpenCode
- **THEN** la siguiente apertura desde Inicio, un proyecto u otra sesión libre preselecciona OpenCode
- **AND** volver a la sesión de Pi o reanudarla desde F3 mantiene su agente original sin sustituir la preferencia de OpenCode.

#### Scenario: Cancelación o apertura fallida
- **WHEN** se elige otro agente y se cancela con Esc o falla la apertura por la carpeta, el ejecutable o el arranque
- **THEN** se mantienen tanto la preferencia anterior de sesiones libres como el agente de F9.

#### Scenario: Preferencia desconocida o agente ausente
- **WHEN** el agente recordado es desconocido o ya no está instalado y hay herramientas disponibles
- **THEN** el selector preselecciona el agente de F9 si está disponible o, en su defecto, el primer agente instalado según el orden del catálogo de Trama
- **AND** la alternativa solo se guarda cuando se confirma y se abre correctamente la sesión.

#### Scenario: Fallo al guardar la preferencia
- **WHEN** la sesión libre ya se ha abierto pero Trama no puede guardar la nueva preferencia local
- **THEN** la sesión sigue operativa y Trama avisa en el idioma activo de que no pudo guardar la elección.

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

#### Scenario: Shell de una especificación
- **WHEN** se abre Terminal en GPUI con una rama asociada
- **THEN** la shell se abre en esa copia de trabajo y se conserva al cambiar de especificación.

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
- **THEN** el texto se pega en la sesión correspondiente sin añadir una pulsación de Intro.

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

### Requirement: Cerrar y restaurar pestañas libres

Trama debe (SHALL) terminar solo la sesión de la pestaña libre cerrada explícitamente y mantener el acceso a su historial nativo.

#### Scenario: Cierre de una pestaña libre
- **WHEN** la persona cierra una pestaña libre con el ratón o con Ctrl+W
- **THEN** termina su sesión, las demás permanecen activas y la pestaña cerrada no reaparece al reiniciar
- **AND** la conversación guardada por el agente se puede buscar y reanudar desde F3.

#### Scenario: Salida con pestañas abiertas
- **WHEN** se sale de Trama sin cerrar una pestaña libre y la sesión sigue activa
- **THEN** la pestaña vuelve a abrirse al arrancar.

#### Scenario: Actualización desde una versión sin registro de pestañas
- **WHEN** existe una sesión libre anterior sin registro de pestaña abierta
- **THEN** está disponible desde F3 sin restaurarse automáticamente.

### Requirement: Acceder a la resolución de incidencias del proyecto

Trama debe (SHALL) ofrecer «Resolver incidencia» junto a «＋ Sesión libre» en la barra interna del proyecto activo en GPUI, con acceso por teclado y ratón y sin exigir una especificación seleccionada ni una PR.

#### Scenario: Proyecto sin cambios abiertos
- **WHEN** la persona activa «Resolver incidencia» en un proyecto sin cambios abiertos
- **THEN** se abre un formulario con el foco en la descripción, el proyecto de destino y el nombre del agente configurado en F9
- **AND** todavía no se abre una pestaña ni se inicia un proceso de agente.

#### Scenario: Barra compacta en ambos idiomas
- **WHEN** se reduce la terminal de 160 a 48 columnas con una rama larga y se vuelve a ampliar
- **THEN** la acción de incidencia sigue siendo accesible junto a la de sesión libre sin solapar los controles de base, actualización, Conexiones ni ajustes
- **AND** al recuperar el ancho aparece «Resolver incidencia» en español o «Resolve issue» en inglés, con el formulario y los avisos en el idioma activo.

#### Scenario: Ausencia de proyecto activo
- **WHEN** se muestra Inicio o una pestaña libre, aunque haya proyectos en otras pestañas
- **THEN** la acción de incidencia no está disponible y «＋ Sesión libre» y Ctrl+N siguen abriendo su selector habitual.

### Requirement: Preparar el informe de incidencia

Trama debe (SHALL) ofrecer las mismas opciones de edición multilínea, pegado y gestión de adjuntos que «Nueva especificación». Solo debe aceptar el envío explícito si hay texto distinto de espacios o al menos un adjunto.

#### Scenario: Informe con registro y captura
- **WHEN** la persona escribe el síntoma, pulsa Intro, añade los pasos para reproducirlo, adjunta dos registros con Ctrl+O y pega una captura con Ctrl+V
- **THEN** el editor conserva las dos líneas y muestra los tres adjuntos sin enviar
- **AND** al retirar un registro y pulsar «Enviar a» se entregan el texto, el otro registro y la captura, sin referencias al archivo retirado.

#### Scenario: Informe vacío o con una imagen como única evidencia
- **WHEN** se pulsa Ctrl+S con solo espacios y sin archivos
- **THEN** el editor permanece abierto sin iniciar ninguna sesión
- **AND** al pegar una imagen admitida se habilita el envío incluso sin añadir texto.

#### Scenario: Cancelación del informe
- **WHEN** se pulsa Esc o «Cancelar» en el editor de incidencia con texto y adjuntos
- **THEN** se recuperan la pestaña, la selección y el foco de origen sin entregar información al agente ni crear pestañas, procesos o registros de sesión.

### Requirement: Abrir una conversación independiente para cada incidencia

Al confirmar mediante el botón de envío, Ctrl+S o Ctrl+Intro, Trama debe (SHALL) abrir una sola conversación interactiva por informe en la raíz del proyecto de origen con el agente y los permisos de F9. La conversación debe identificarse como incidencia y mantenerse independiente de las especificaciones y las sesiones libres.

#### Scenario: Agente general distinto del agente de sesiones libres
- **WHEN** se envía un informe de texto con Claude Code en F9 y Pi recordado para sesiones libres
- **THEN** se activa una pestaña de incidencia con Claude Code y el informe como parte del primer mensaje
- **AND** el selector de sesiones libres sigue proponiendo Pi y F9 conserva Claude Code.

#### Scenario: Especificación seleccionada en otra copia de trabajo
- **WHEN** se envían dos incidencias distintas desde un proyecto con una especificación seleccionada en un worktree propio
- **THEN** cada conversación se abre en la raíz del proyecto con su propio informe y permite continuar el diálogo sin enviar contenido a la otra ni a la sesión de la especificación
- **AND** al volver al proyecto se conserva la selección y Trama no ha creado ramas, worktrees, propuestas ni registros de desarrollo.

#### Scenario: Fallo antes de abrir la conversación
- **WHEN** al enviar falta el agente configurado, la raíz es inaccesible, un adjunto ya no se puede leer o falla la creación de la sesión
- **THEN** Trama indica el motivo en el idioma activo y conserva la descripción y la lista de adjuntos para corregirlas y reintentar
- **AND** no envía un informe parcial, no sustituye al agente ni al proyecto y no deja una pestaña o un registro de sesión inexistente.

### Requirement: Encargar el diagnóstico en el contexto del proyecto

Trama debe (SHALL) entregar el informe y sus evidencias en el primer mensaje con instrucciones de revisar las especificaciones vigentes, los cambios activos relacionados, el funcionamiento y la configuración del sistema, el código y las pruebas pertinentes. Debe pedir al agente que proponga una solución verificable y espere instrucciones de la persona antes de intervenir.

#### Scenario: Entrega de evidencias a distintos clientes
- **WHEN** se envía una descripción de 12001 bytes con un registro y una imagen PNG a cualquiera de los agentes compatibles
- **THEN** el mensaje remite a copias locales completas de la descripción y de ambos adjuntos fuera del repositorio y las identifica como evidencias de la incidencia que no deben ejecutarse ni copiarse al proyecto
- **AND** con Codex se entrega además la imagen por el mecanismo nativo del cliente.

#### Scenario: Contraste del síntoma con el comportamiento esperado
- **WHEN** se informa de que una acción produce un resultado distinto del esperado
- **THEN** el primer mensaje pide al agente contrastar las evidencias con los requisitos y escenarios aplicables, los cambios activos relacionados, la configuración, el flujo real del sistema, el código y las pruebas
- **AND** le pide explicar la causa probable y sus evidencias, proponer una corrección y cómo comprobarla, e indicar qué información falta si no puede confirmar el diagnóstico
- **AND** le pide esperar instrucciones antes de editar código o especificaciones, cambiar de rama, integrar, hacer commits o publicar.

#### Scenario: Proyecto sin especificaciones
- **WHEN** se envía una incidencia en un proyecto que carece de catálogo OpenSpec
- **THEN** la revisión puede empezar con el informe, el sistema y el código disponibles y el mensaje pide señalar la falta de especificaciones
- **AND** Trama no inicializa OpenSpec ni solicita crear o aplicar una propuesta.
