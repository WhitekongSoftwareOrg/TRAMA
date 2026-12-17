# Spec Delta

## MODIFIED Requirements

### Requirement: Aislar las conversaciones libres

Al pulsar «＋ Sesión libre» o Ctrl+N, Trama debe (SHALL) permitir elegir entre la raíz del proyecto activo y la raíz de la instalación de Trama para cada sesión libre. Sin proyecto activo, debe usar directamente la instalación. Cada apertura correcta debe iniciar el agente configurado en la carpeta elegida o predeterminada, en una pestaña nueva e independiente y sin asociar la conversación a una especificación.

#### Scenario: Dos conversaciones independientes
- **WHEN** se crean dos sesiones libres y se alterna entre ellas
- **THEN** las terminales son independientes y conservan sus procesos.

#### Scenario: Elección desde la barra superior o el teclado
- **WHEN** la persona pulsa el botón superior «＋ Sesión libre» o Ctrl+N en una pestaña de proyecto
- **THEN** Trama muestra «Proyecto actual» y «Carpeta de Trama» con sus respectivas rutas y permite elegir con ratón o teclado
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
- **THEN** se abre una nueva sesión libre en la raíz de la instalación de Trama sin mostrar el selector.

#### Scenario: Destino inaccesible
- **WHEN** la carpeta elegida ha dejado de estar disponible al confirmar
- **THEN** Trama muestra un error de apertura, conserva la pestaña de origen y no inicia la sesión en otra carpeta.

#### Scenario: Selector en inglés
- **WHEN** la interfaz está en inglés y se solicita una sesión libre desde un proyecto
- **THEN** el selector muestra «Current project» y «Trama folder» con las mismas rutas que en español.
