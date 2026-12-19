# Selección y ejecución de agentes

## Purpose

Usar las CLI disponibles para cada fase sin perder el contexto de la especificación.

## Requirements

### Requirement: Detectar herramientas

Trama debe (SHALL) identificar en el PATH los ejecutables de Codex, Claude Code, Pi, OpenCode y Google Antigravity CLI (`agy`). La detección no debe instalar clientes ni iniciar sesión.

#### Scenario: Instalación parcial de las CLI
- **WHEN** solo se encuentran dos de las herramientas compatibles
- **THEN** los ajustes permiten seleccionar las instaladas.

#### Scenario: Detección del cliente correcto
- **WHEN** el PATH contiene `agy` como único cliente compatible
- **THEN** los ajustes y el selector de sesiones libres ofrecen únicamente Google Antigravity
- **AND** si se retira `agy`, la presencia de Gemini CLI o de la aplicación gráfica de Antigravity no hace que Google Antigravity se ofrezca en los selectores.

### Requirement: Elegir el arnés predeterminado por uso en F9

Trama debe (SHALL) permitir elegir y guardar en F9 cuatro arneses predeterminados independientes para sesiones libres, creación y modificación de especificaciones, desarrollo y asistencia con conflictos de Git. Las preferencias son locales y comunes a todos los proyectos.

#### Scenario: Selección en ambos idiomas
- **WHEN** se abre F9 en español o inglés con Codex, Claude Code, Pi, OpenCode y Google Antigravity instalados
- **THEN** se distinguen los cuatro usos en el idioma elegido y cada selector permite elegir cualquiera de los cinco arneses, incluso si ya está elegido para otro uso.

#### Scenario: Guardar y cambiar solo un uso
- **WHEN** se guarda Pi para sesiones libres, Claude Code para planificación, Codex para desarrollo y OpenCode para conflictos, se reinicia Trama y se abre otro proyecto
- **THEN** F9 muestra las cuatro elecciones guardadas
- **AND** si se cambia únicamente el arnés de sesiones libres a Codex y se guarda, los otros tres usos y los permisos conservan sus valores.

#### Scenario: Descartar ajustes
- **WHEN** se cambian varias elecciones y se pulsa Cancelar o Escape
- **THEN** la siguiente apertura de F9 y las siguientes sesiones usan los valores guardados antes de editar.

#### Scenario: Actualización desde un único agente
- **WHEN** Trama carga ajustes anteriores con Pi como agente único y Pi sigue instalado
- **THEN** los cuatro usos tienen Pi seleccionado incluso antes de guardar por primera vez
- **AND** cambiar uno de ellos deja Pi en los otros tres.

#### Scenario: Primera apertura o herramienta no disponible al cargar
- **WHEN** no hay preferencias previas o una elección guardada es desconocida o ya no está instalada al arrancar Trama
- **THEN** cada uso sin elección válida toma la primera herramienta instalada en el orden Codex, Claude Code, Pi, OpenCode y Google Antigravity
- **AND** cada selector ofrece solo las herramientas instaladas y conserva cualquier elección válida de su uso.

#### Scenario: Ninguna herramienta instalada
- **WHEN** se abre F9 sin ninguna CLI compatible en el PATH
- **THEN** los cuatro selectores indican que no hay herramientas instaladas y quedan desactivados sin impedir editar los demás ajustes
- **AND** se pueden consultar documentos y comprobar conflictos con Git sin un agente.

#### Scenario: Preferencia para Google Antigravity
- **WHEN** se guarda Google Antigravity solo para planificación y se reinicia Trama en otro proyecto con `agy` todavía disponible
- **THEN** F9 conserva Google Antigravity para N y M y las demás preferencias no cambian.

### Requirement: Aplicar preferencias

Trama debe (SHALL) usar en cada sesión nueva la herramienta elegida para su uso y aplicar la preferencia de permisos guardada al arrancar un proceso interactivo de agente.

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

#### Scenario: Apertura de sesiones libres por ambos accesos
- **WHEN** se elige Pi para sesiones libres y otro agente para planificación y se abre una sesión con «＋ Sesión libre» desde un proyecto y otra con Ctrl+N desde Inicio
- **THEN** ambas pestañas identifican y ejecutan Pi, la primera en la carpeta elegida y la segunda en la raíz de la instalación de Trama.

#### Scenario: Crear y modificar con el mismo arnés de planificación
- **WHEN** se configura Claude Code para planificación y Codex para desarrollo y se inician conversaciones nuevas con N y M
- **THEN** el formulario de N muestra «Enviar a Claude Code» en español o su equivalente en inglés
- **AND** ambas conversaciones usan Claude Code con las instrucciones de planificación que corresponden a crear o modificar.

#### Scenario: Desarrollo con un arnés distinto al de la propuesta
- **WHEN** se pulsa D en un cambio listo planificado con Claude Code, sin desarrollo activo y con Codex elegido para desarrollo
- **THEN** se abre una única sesión de desarrollo con Codex en la copia de trabajo del cambio y se identifica como tal en el historial
- **AND** si se elige otro agente para desarrollo y se vuelve a pulsar D mientras sigue activa, se recupera la misma sesión de Codex.

#### Scenario: Asistencia tras comprobar conflictos de Git
- **WHEN** se configura OpenCode para conflictos y otro agente para desarrollo y se pulsa «Comprobar conflictos» en una solicitud abierta con conflictos
- **THEN** Git muestra el resultado sin iniciar un agente y ofrece «Abrir con OpenCode» en español o su equivalente en inglés
- **AND** solo al elegir esa acción se abre OpenCode en la copia de trabajo de la propuesta con el contexto de la comparación y la instrucción de esperar antes de modificar o publicar.

#### Scenario: Pérdida del ejecutable durante la sesión de Trama
- **WHEN** la herramienta seleccionada deja de estar disponible después de cargar los ajustes y se intenta iniciar una conversación nueva para ese uso
- **THEN** Trama identifica la herramienta ausente y comunica el error sin iniciar otro cliente ni registrar una sesión nueva.

### Requirement: Iniciar el desarrollo

Trama debe (SHALL) lanzar directamente el primer desarrollo de la especificación seleccionada.

#### Scenario: Ejecución con un solo paso
- **WHEN** se pulsa D en un cambio editable con sus requisitos previos satisfechos y sin desarrollo anterior
- **THEN** la CLI recibe las instrucciones de implementación, pruebas, validación y archivado para ese cambio.

### Requirement: Retomar una ejecución

Trama debe (SHALL) mostrar una única acción de desarrollo por cambio. Tras el primer inicio correcto, «Desarrollar» pasa a «Retomar» aunque aún no haya tareas marcadas. El botón y D deben recuperar la sesión principal activa o intentar reanudar la última conversación de desarrollo del cambio.

#### Scenario: Regreso a un desarrollo activo
- **WHEN** se vuelve a un cambio que se está desarrollando
- **THEN** se recupera la misma terminal en lugar de iniciar otra ejecución.

#### Scenario: Otro agente en la misma rama
- **WHEN** se solicita expresamente un agente adicional en el escritorio
- **THEN** se abre una sesión independiente en otra pestaña interna de esa especificación y la primera sigue accesible.
- **AND** se usa el agente de desarrollo de F9 sin pedir una segunda selección.

#### Scenario: Evitar el inicio de desarrollos duplicados
- **WHEN** una ejecución de desarrollo sigue activa
- **THEN** Retomar y D regresan a la misma terminal sin duplicarla.

#### Scenario: Conversación guardada tras salir de Trama
- **WHEN** la sesión ha terminado y se vuelve al cambio tras reiniciar Trama y cambiar el agente de F9
- **THEN** Retomar abre la última conversación principal con su agente original y en la misma copia de trabajo, sin repetir las instrucciones iniciales
- **AND** se excluyen la planificación, los agentes adicionales y las sesiones de otros cambios o proyectos.

#### Scenario: Conversación no recuperable
- **WHEN** falta el identificador, la conversación o el agente original
- **THEN** Trama explica el problema y ofrece «Iniciar nuevo desarrollo»
- **AND** solo al elegir esa opción envía de nuevo las instrucciones con el agente configurado en F9.

#### Scenario: Primer inicio desde el ejecutable de escritorio
- **WHEN** se pulsa Desarrollar o + Agente en un cambio sin asociación previa y la CLI incluida está disponible fuera del PATH
- **THEN** el agente se abre en su pestaña en la copia asignada y las siguientes sesiones del cambio usan la misma copia
- **AND** si falla la preparación de herramientas se explica el error sin crear una copia de trabajo para ese intento.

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
- **WHEN** se inicia o reanuda con permisos totales una versión de Codex, Claude Code, OpenCode, Pi o Google Antigravity que admite ese modo para la operación elegida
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

Trama debe (SHALL) proporcionar a Codex, Claude Code, Pi, OpenCode y Google Antigravity en sesiones interactivas compatibles acceso a la CLI de su instalación y a una skill de uso en el idioma seleccionado. La ayuda de la CLI debe permitir seguir el mismo flujo cuando el cliente no cargue skills de forma nativa.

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
- **WHEN** se sale de Trama, se recupera una conversación que sigue viva en el servidor de sesiones y se renueva su vínculo
- **THEN** el enlace anterior deja de funcionar y el mismo proceso puede dirigirse a la nueva instancia con el alcance autorizado sin cambiar sus permisos de cliente.

#### Scenario: Reanudación con proceso nuevo
- **WHEN** se recupera una conversación de planificación con otro proceso después de cambiar el agente predeterminado
- **THEN** se usa el cliente original, se conserva la restricción de planificación y se ofrece el acceso correspondiente al contexto verificado
- **AND** si no se puede acreditar la asociación se bloquea el control hasta resolverla localmente.

#### Scenario: Revisión inicial y shell
- **WHEN** se inicia una revisión con R o una terminal con F5 desde un proyecto que tiene un agente vinculado
- **THEN** ninguno de esos procesos hereda la autorización del agente y la revisión conserva el modo de solo lectura.

### Requirement: Abrir Google Antigravity en modo interactivo

Al elegir Google Antigravity, Trama debe (SHALL) iniciar `agy` de forma interactiva en el directorio correspondiente, con el mensaje inicial solo cuando el flujo lo requiera. Trama no debe autenticar al usuario, confirmar avisos del cliente ni cambiar su configuración persistente.

#### Scenario: Sesión libre con selección explícita
- **WHEN** F9 indica otro cliente y se confirma Google Antigravity en el selector de sesiones libres
- **THEN** se abre una única terminal interactiva de Google Antigravity en la carpeta elegida, sin enviar un primer mensaje
- **AND** la próxima sesión libre lo preselecciona si sigue disponible, sin cambiar F9 ni la sesión ya abierta.

#### Scenario: Flujos de una especificación o de Git
- **WHEN** Google Antigravity está configurado para el uso correspondiente y se inicia N, M, D o la asistencia explícita tras comprobar conflictos
- **THEN** se abre una terminal interactiva en la copia de trabajo que corresponda y se entrega una sola vez el mensaje de esa fase, en el idioma activo y con sus restricciones
- **AND** un mensaje multilínea conserva su contenido y las rutas de adjuntos apuntan a las copias locales, sin que estos elementos se interpreten como órdenes de shell.

#### Scenario: Incidencias y conversación para programar
- **WHEN** Google Antigravity está configurado en F9 para el uso que toman «Resolver incidencia» y «Programar tarea» y la persona activa cada flujo
- **THEN** al confirmar la incidencia se abre `agy` en la raíz del proyecto con el informe y la instrucción de esperar antes de intervenir
- **AND** «Programar tarea» abre `agy` en el destino de la conversación con el encargo de recabar datos y esperar, sin crear ni ejecutar por sí sola una tarea.

#### Scenario: Autenticación pendiente o permisos habituales
- **WHEN** se inicia `agy` sin permisos totales y su CLI solicita autenticación, confianza o una aprobación
- **THEN** la solicitud nativa se mantiene visible para la persona y Trama no la contesta, no fuerza acceso adicional ni inicia otro cliente.
