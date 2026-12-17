# tareas-programadas Specification

## Purpose

Permitir que una persona o un agente deje un encargo para más tarde, una sola vez o a intervalos regulares, y pueda consultar su estado en Trama.

## Requirements

### Requirement: Iniciar una conversación para programar

Al activar «Programar tarea» desde «Tareas programadas», Trama debe (SHALL) abrir automáticamente el agente configurado en F9 con instrucciones iniciales en el idioma activo para esperar el encargo y obtener los datos necesarios antes de programarlo.

#### Scenario: Apertura sin descripción previa
- **WHEN** la persona pulsa «Programar tarea» con Codex disponible y seleccionado
- **THEN** se abre y enfoca una conversación nueva con Codex sin exigir un formulario previo
- **AND** el primer mensaje indica que debe ayudar a programar una tarea, esperar a que la persona explique qué quiere hacer y preguntar por los datos que falten, sin ejecutar el encargo.

#### Scenario: Otro agente y otro idioma
- **WHEN** la persona activa «Schedule task» con la interfaz en inglés y Claude Code seleccionado e instalado
- **THEN** se abre Claude Code con las mismas indicaciones en inglés y los permisos interactivos configurados
- **AND** la selección de agente para sesiones libres permanece intacta.

#### Scenario: Conversación incompleta
- **WHEN** la persona indica «Revisa las pruebas» sin concretar cuándo y abandona la conversación antes de responder a la pregunta del agente
- **THEN** no aparece ningún Job nuevo ni se inicia la revisión.

#### Scenario: Encargo completo
- **WHEN** la persona concreta en la conversación el encargo, su destino y el momento de ejecución única o la primera ejecución y el intervalo periódico
- **THEN** el agente registra la tarea, comunica su identificador y próxima ejecución y la tarea queda disponible en la pestaña aunque termine la conversación.

#### Scenario: Agente inaccesible
- **WHEN** el agente configurado no puede iniciarse
- **THEN** Trama identifica el problema en el idioma activo y conserva la lista sin crear una tarea ni sustituir al agente en silencio.

### Requirement: Registrar tareas desde herramientas de agente

Trama debe (SHALL) admitir la programación única y periódica mediante una skill, MCP local y CLI. Cada vía debe validar el encargo, el destino, el agente ejecutor y el calendario con las mismas reglas, devolver el identificador y el próximo vencimiento y dejar la tarea en el mismo listado local.

#### Scenario: Alta desde una skill
- **WHEN** un agente sigue la skill de Trama con un encargo válido para una sola ejecución
- **THEN** obtiene la confirmación del registro y la pestaña muestra exactamente una fila con ese identificador.

#### Scenario: Alta desde MCP
- **WHEN** un agente invoca la herramienta MCP con el primer vencimiento y un intervalo de 30 minutos
- **THEN** recibe el identificador y el primer vencimiento y la tarea figura como periódica cada 30 minutos.

#### Scenario: Alta desde la CLI
- **WHEN** un agente solicita una tarea válida desde la CLI sin el panel abierto
- **THEN** recibe una respuesta procesable con éxito sin que se abra la interfaz y la tarea se conserva al abrir Trama.

#### Scenario: Solicitud inválida
- **WHEN** por cualquiera de las tres vías falta el encargo, el destino es inaccesible, el agente no está disponible, el primer instante no es futuro o es ambiguo, o el intervalo periódico falta o no es positivo
- **THEN** la respuesta identifica el dato que se debe corregir y no se guarda ni ejecuta una tarea parcial.

### Requirement: Ejecutar una tarea única

Trama debe (SHALL) iniciar el encargo una sola vez al llegar el instante acordado, en el directorio y con el agente registrados, y conservar su resultado sin asignarle otro vencimiento.

#### Scenario: Un vencimiento con dos instancias
- **WHEN** dos instancias comparten una tarea única para las 10:00 UTC y el reloj pasa de las 09:59 a las 10:00
- **THEN** no hay arranques antes de las 10:00 y se produce un único inicio en el destino guardado aunque se haya cambiado de proyecto
- **AND** mientras se ejecuta figura «En ejecución» y al terminar correctamente figura «Completada» sin próxima fecha.

#### Scenario: Fallo al ejecutar
- **WHEN** al vencer la tarea su directorio ya no existe o el agente devuelve un error
- **THEN** figura «Fallida» con el motivo, sin usar otra carpeta ni repetir el intento al reabrir Trama.

### Requirement: Ejecutar una tarea periódica

Trama debe (SHALL) calcular los vencimientos desde el primer instante y el intervalo fijo configurados. Debe conservar la próxima fecha tras un éxito o fallo y evitar ejecuciones simultáneas de la misma tarea.

#### Scenario: Intervalo independiente de la duración
- **WHEN** una tarea de las 10:00 UTC cada 15 minutos termina a las 10:03 y su segundo intento falla a las 10:16
- **THEN** los dos primeros inicios se producen a las 10:00 y 10:15 y se muestra el fallo junto a la próxima ejecución de las 10:30
- **AND** el intento de las 10:30 se inicia aunque el anterior haya fallado.

#### Scenario: Ejecución larga
- **WHEN** el intento de las 10:00 de una tarea cada 15 minutos sigue activo a las 10:15 y termina a las 10:18
- **THEN** se omite el turno de las 10:15 y el próximo inicio corresponde a las 10:30.

### Requirement: Conservar la programación local

Trama debe (SHALL) conservar los Jobs y sus resultados al cambiar de pestaña o reiniciar la aplicación. La ejecución debe continuar al cerrar la interfaz mientras siga activo el planificador local.

#### Scenario: Interfaz cerrada
- **WHEN** se sale de Trama antes de un vencimiento y el planificador local permanece activo
- **THEN** la tarea se inicia a su hora y al volver se puede consultar el mismo Job sin repetir el intento.

#### Scenario: Recuperación tras una interrupción del planificador
- **WHEN** el planificador vuelve a estar disponible a las 10:37 UTC tras estar detenido desde las 09:59 con una tarea única a las 10:00 y otra cada 15 minutos desde las 10:00
- **THEN** inicia una vez la tarea única pendiente y recupera solo el último turno vencido de la periódica
- **AND** si esta termina antes de las 10:45, mantiene las 10:45 como próxima ejecución.

### Requirement: Listar y consultar el estado de las tareas

La pestaña debe (SHALL) ofrecer «Programar tarea» y mostrar una fila por Job local con identificador, nombre, destino, modalidad, intervalo si procede, próxima ejecución con zona horaria y estado. Debe distinguir la programación pendiente del resultado del último intento.

#### Scenario: Primera visita
- **WHEN** aún no hay tareas registradas
- **THEN** se indica que no hay tareas programadas y se puede activar «Programar tarea».

#### Scenario: Seguimiento sin reiniciar
- **WHEN** con la pestaña abierta se registra una tarea desde otra herramienta y llega su vencimiento
- **THEN** su fila aparece como «Programada», pasa a «En ejecución» y refleja el resultado al terminar sin reabrir Trama
- **AND** una periódica vuelve a «Programada» con su siguiente fecha y el último resultado, mientras una única conserva su estado final.

#### Scenario: Consulta en inglés
- **WHEN** se cambia el idioma a inglés con una tarea fallida y otra pendiente
- **THEN** la pestaña, las acciones, la búsqueda y los estados aparecen en inglés sin alterar nombres, horarios ni identificadores.

### Requirement: Buscar tareas

La pestaña debe (SHALL) filtrar la lista por coincidencia parcial del nombre o identificador sin distinguir mayúsculas y minúsculas, manteniendo accesible el estado de cada resultado.

#### Scenario: Filtrar y limpiar
- **WHEN** existen «Revisar pruebas» y «Generar informe» y se busca «PRUE»
- **THEN** solo aparece «Revisar pruebas» con su estado
- **AND** al borrar la búsqueda vuelven a aparecer ambas tareas.

#### Scenario: Búsqueda sin coincidencias
- **WHEN** ninguna tarea coincide con el texto introducido
- **THEN** se indica que no hay resultados y se puede cambiar el filtro o programar una tarea sin perder las existentes.
