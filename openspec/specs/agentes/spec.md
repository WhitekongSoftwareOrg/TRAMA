# Selección y ejecución de agentes

## Purpose

Usar las CLI disponibles para cada fase sin perder el contexto de la especificación.

## Requirements

### Requirement: Detectar herramientas

Trama debe (SHALL) identificar los ejecutables de Codex, Claude Code, Pi y OpenCode en el PATH.

#### Scenario: Instalación parcial de las CLI
- **WHEN** solo se encuentran dos de las cuatro herramientas
- **THEN** los ajustes permiten seleccionar las instaladas.

### Requirement: Aplicar preferencias

Trama debe (SHALL) usar la herramienta elegida en las sesiones nuevas y aplicar la preferencia de permisos guardada al arrancar un proceso interactivo de agente.

#### Scenario: Cambio de agente predeterminado
- **WHEN** se selecciona otro agente durante una conversación
- **THEN** la conversación existente mantiene su ejecutable original.

#### Scenario: Sesiones libres consecutivas
- **WHEN** se guardan los permisos totales y se abren dos sesiones con Ctrl+N usando un cliente compatible
- **THEN** cada proceso recibe al arrancar la solicitud nativa de acceso completo sin aprobaciones ordinarias, sin que Trama vuelva a pedir la elección.

#### Scenario: Propuesta nueva o modificación
- **WHEN** se inicia una conversación para crear o modificar una propuesta con permisos totales activados y un cliente compatible
- **THEN** Trama solicita el modo completo y mantiene la copia de trabajo, los adjuntos y las instrucciones de limitarse a planificar.

#### Scenario: Desarrollo con permisos totales
- **WHEN** se pulsa D en un cambio listo para desarrollar sin ejecución activa y con la opción activada
- **THEN** el cliente compatible recibe en un solo arranque la solicitud de acceso completo y las instrucciones de desarrollo para ese cambio.

#### Scenario: Reanudación con un proceso nuevo
- **WHEN** se recupera del historial una conversación sin terminal viva después de cambiar el agente predeterminado y los permisos
- **THEN** Trama aplica la preferencia de permisos actual al cliente original y conserva la referencia de la conversación y su directorio si sigue disponible.

#### Scenario: Regreso a una sesión viva
- **WHEN** se activa o desactiva la opción y se vuelve a una conversación que sigue activa
- **THEN** Trama recupera el mismo proceso sin reiniciarlo ni cambiar sus permisos.

### Requirement: Iniciar el desarrollo

Trama debe (SHALL) lanzar directamente el desarrollo de la especificación seleccionada.

#### Scenario: Ejecución con un solo paso
- **WHEN** se pulsa D en un cambio editable con sus requisitos previos satisfechos
- **THEN** la CLI recibe las instrucciones de implementación, pruebas, validación y archivado para ese cambio.

### Requirement: Retomar una ejecución

Trama debe (SHALL) reutilizar la sesión de desarrollo asociada que sigue activa.

#### Scenario: Regreso a un desarrollo activo
- **WHEN** se vuelve a un cambio que se está desarrollando
- **THEN** se recupera la misma terminal en lugar de iniciar otra ejecución.

### Requirement: Configurar los permisos predeterminados en F9

Trama debe (SHALL) permitir guardar y desactivar en F9 una preferencia local de permisos totales común a todos los proyectos y agentes compatibles.

#### Scenario: Primera apertura o actualización
- **WHEN** se abre Trama sin ajustes, con ajustes antiguos o con un valor de permisos inválido
- **THEN** la opción aparece desactivada y los agentes conservan su arranque habitual.

#### Scenario: Alcance visible antes de guardar
- **WHEN** se consulta la opción junto al selector de agente en español o inglés
- **THEN** se indica en el idioma elegido que afecta a todos los proyectos y que el agente podría ejecutar comandos y modificar archivos fuera del proyecto sin confirmación.

#### Scenario: Persistencia entre proyectos y clientes
- **WHEN** se activa la opción, se guarda, se reinicia Trama y se elige otro agente compatible en otro proyecto
- **THEN** F9 muestra la opción activada y el siguiente arranque solicita permisos totales también para ese agente.

#### Scenario: Cancelación del cambio
- **WHEN** se cambia la opción y se cierra el formulario con Cancelar o Escape
- **THEN** tanto el siguiente arranque como la reapertura de F9 conservan el valor guardado previamente.

#### Scenario: Desactivación guardada
- **WHEN** se desactiva la opción y se guarda
- **THEN** en los siguientes inicios y reanudaciones con proceso nuevo Codex vuelve a usar `workspace-write` y los demás clientes usan sus permisos habituales sin autorizaciones adicionales de Trama.

### Requirement: Respetar los límites del cliente y del tipo de sesión

Trama debe (SHALL) limitar la solicitud de permisos totales al proceso interactivo compatible, respetando las políticas del cliente y sin modificar la configuración de los proyectos ni la configuración global de las herramientas.

#### Scenario: Cliente compatible
- **WHEN** se inicia o reanuda con permisos totales una versión de Codex, Claude Code, OpenCode o Pi que admite ese modo para la operación elegida
- **THEN** se usa el mecanismo nativo correspondiente sin combinarlo con restricciones de arranque contradictorias ni transmitir opciones a otros procesos independientes.

#### Scenario: Modo no disponible
- **WHEN** la opción está activada y no hay un mecanismo de acceso completo verificable para el cliente, la versión o la operación solicitada
- **THEN** Trama avisa en el idioma elegido de qué cliente conservará sus permisos habituales y lo abre con esos permisos sin indicar que se concedió acceso completo.

#### Scenario: Rechazo del cliente
- **WHEN** el cliente rechaza el modo solicitado al arrancar
- **THEN** el diagnóstico queda visible y Trama no confirma avisos por el usuario ni lanza un segundo proceso automáticamente.

#### Scenario: Revisión inicial y terminal del proyecto
- **WHEN** se han guardado permisos totales y se inicia la revisión con R o la terminal con F5
- **THEN** la revisión de Codex mantiene el modo de solo lectura y la shell se abre sin opciones ni variables de permisos del agente.

### Requirement: Facilitar el uso de Trama al agente interactivo

Trama debe (SHALL) proporcionar a Codex, Claude Code, Pi y OpenCode en sesiones interactivas compatibles acceso a la CLI de su instalación y a una skill de uso en el idioma seleccionado. La ayuda de la CLI debe permitir seguir el mismo flujo cuando el cliente no cargue skills de forma nativa.

#### Scenario: Primer uso desde una copia aislada
- **WHEN** se abre una sesión de creación, modificación, desarrollo o resolución de conflictos desde una copia que no contiene el ejecutable de Trama
- **THEN** el agente puede localizar el comando y la guía para consultar contexto, descubrir acciones y destinos, actuar, programar y comprobar resultados
- **AND** se conservan el encargo de la fase, la copia, los adjuntos, las skills existentes y la configuración del cliente y del proyecto.

#### Scenario: Sesión libre sin proyecto
- **WHEN** se inicia una sesión libre desde Inicio con un cliente sin soporte nativo de skills
- **THEN** el agente puede consultar la ayuda y las acciones globales sin que se le envíe una tarea inicial ni se le asigne un proyecto ficticio.

#### Scenario: Cliente con restricciones
- **WHEN** el cliente impide ejecutar la CLI o acceder al canal local
- **THEN** se mantiene la conversación con sus permisos y se explica la limitación sin solicitar automáticamente más privilegios ni usar un canal remoto.

### Requirement: Conservar el alcance al recuperar agentes

Trama debe (SHALL) vincular el control al origen y fase de cada sesión interactiva incluso al recuperarla. Debe invalidar autorizaciones al cerrar la instancia y permitir renovar el vínculo desde la interfaz local tras verificar la asociación.

#### Scenario: Regreso a una terminal viva
- **WHEN** se sale de Trama, se recupera una conversación que sigue viva en tmux y se renueva su vínculo
- **THEN** el enlace anterior deja de funcionar y el mismo proceso puede dirigirse a la nueva instancia con el alcance autorizado sin cambiar sus permisos de cliente.

#### Scenario: Reanudación con proceso nuevo
- **WHEN** se recupera una conversación de planificación con otro proceso después de cambiar el agente predeterminado
- **THEN** se usa el cliente original, se conserva la restricción de planificación y se ofrece el acceso correspondiente al contexto verificado
- **AND** si no se puede acreditar la asociación se bloquea el control hasta resolverla localmente.

#### Scenario: Revisión inicial y shell
- **WHEN** se inicia una revisión con R o una terminal con F5 desde un proyecto que tiene un agente vinculado
- **THEN** ninguno de esos procesos hereda la autorización del agente y la revisión conserva el modo de solo lectura.
