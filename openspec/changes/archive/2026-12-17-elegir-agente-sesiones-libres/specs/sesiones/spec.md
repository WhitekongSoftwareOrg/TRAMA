## MODIFIED Requirements

### Requirement: Aislar las conversaciones libres

Al pulsar «＋ Sesión libre» o Ctrl+N, Trama debe (SHALL) permitir elegir un agente instalado y, si hay proyecto activo, elegir en cada apertura entre la raíz del proyecto y la de la instalación de Trama. Sin proyecto activo, la carpeta será la de la instalación. Al confirmar, Trama debe iniciar el agente elegido en esa carpeta, en una pestaña nueva e independiente y sin asociar la conversación a una especificación.

#### Scenario: Dos conversaciones independientes
- **WHEN** se crean dos sesiones libres y se alterna entre ellas
- **THEN** las terminales son independientes y conservan sus procesos.

#### Scenario: Elección desde la barra superior o el teclado
- **WHEN** la persona pulsa el botón superior «＋ Sesión libre» o Ctrl+N en una pestaña de proyecto
- **THEN** Trama muestra «Proyecto actual» y «Carpeta de Trama» con sus respectivas rutas y permite elegir con ratón o teclado
- **AND** muestra el agente preseleccionado y permite cambiarlo con ratón o teclado antes de confirmar la carpeta
- **AND** espera la elección sin abrir pestañas ni iniciar procesos, aunque se haya elegido un destino anteriormente.

#### Scenario: Proyecto con una especificación en otra copia de trabajo
- **WHEN** la persona consulta una especificación con un worktree propio y elige «Proyecto actual»
- **THEN** se activa una única pestaña nueva de sesión libre y el agente arranca en la raíz del proyecto de la pestaña de origen, fuera del worktree de la especificación
- **AND** al volver a la pestaña de origen se conserva la especificación seleccionada.

#### Scenario: Carpeta común desde distintos proyectos
- **WHEN** la persona elige «Carpeta de Trama» desde dos proyectos diferentes
- **THEN** ambas sesiones libres arrancan en la misma raíz de la instalación de Trama
- **AND** la apertura mantiene intacta la lista de proyectos registrados.

#### Scenario: Cancelación
- **WHEN** la persona pulsa Esc en el selector
- **THEN** vuelve a la pestaña y selección de origen sin crear ninguna pestaña, proceso ni registro de sesión.

#### Scenario: Inicio o pestaña libre
- **WHEN** la persona pulsa «＋ Sesión libre» o Ctrl+N desde Inicio o desde una sesión libre, aunque haya proyectos en otras pestañas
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

## ADDED Requirements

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
