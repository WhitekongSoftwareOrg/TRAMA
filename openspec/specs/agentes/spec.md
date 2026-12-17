# Selección y ejecución de agentes

## Purpose

Usar las CLI disponibles para cada fase sin perder el contexto de la especificación.

## Requirements

### Requirement: Detectar herramientas

Trama debe (SHALL) identificar los ejecutables de Codex, Claude Code, Pi y OpenCode en el PATH.

#### Scenario: Instalación parcial de las CLI
- **WHEN** solo se encuentran dos de las cuatro herramientas
- **THEN** los ajustes permiten seleccionar las instaladas.

### Requirement: Elegir el arnés predeterminado por uso en F9

Trama debe (SHALL) permitir elegir y guardar en F9 cuatro arneses predeterminados independientes para sesiones libres, creación y modificación de especificaciones, desarrollo y asistencia con conflictos de Git. Las preferencias son locales y comunes a todos los proyectos.

#### Scenario: Selección en ambos idiomas
- **WHEN** se abre F9 en español o inglés con Codex, Claude Code, Pi y OpenCode instalados
- **THEN** se distinguen los cuatro usos en el idioma elegido y cada selector permite elegir cualquiera de los cuatro arneses, incluso si ya está elegido para otro uso.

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
- **THEN** cada uso sin elección válida toma la primera herramienta instalada en el orden Codex, Claude Code, Pi y OpenCode
- **AND** cada selector ofrece solo las herramientas instaladas y conserva cualquier elección válida de su uso.

#### Scenario: Ninguna herramienta instalada
- **WHEN** se abre F9 sin ninguna CLI compatible en el PATH
- **THEN** los cuatro selectores indican que no hay herramientas instaladas y quedan desactivados sin impedir editar los demás ajustes
- **AND** se pueden consultar documentos y comprobar conflictos con Git sin un agente.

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
