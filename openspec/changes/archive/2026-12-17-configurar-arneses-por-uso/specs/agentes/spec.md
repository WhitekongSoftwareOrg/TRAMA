# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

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
