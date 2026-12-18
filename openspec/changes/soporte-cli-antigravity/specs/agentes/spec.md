# Selección y ejecución de agentes

## MODIFIED Requirements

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

## ADDED Requirements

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
