## MODIFIED Requirements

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

### Requirement: Acceder a la resolución de incidencias del proyecto

Trama debe (SHALL) ofrecer «Resolver incidencia» junto a «＋ Sesión libre» en la barra interna del proyecto activo en GPUI o en la barra superior en terminal, con acceso por teclado y ratón y sin exigir una especificación seleccionada ni una PR.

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
