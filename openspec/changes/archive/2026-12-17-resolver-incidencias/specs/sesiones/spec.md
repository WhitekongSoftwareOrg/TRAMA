# Sesiones de resolución de incidencias

## ADDED Requirements

### Requirement: Acceder a la resolución de incidencias del proyecto

Trama debe (SHALL) ofrecer «Resolver incidencia» junto a «＋ Sesión libre» en la barra superior del proyecto activo, con acceso por teclado y ratón y sin exigir una especificación seleccionada ni una PR.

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
