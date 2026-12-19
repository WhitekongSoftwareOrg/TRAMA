## ADDED Requirements

### Requirement: Recordar novedades sin revisar por especificación

Trama debe (SHALL) mantener durante la ejecución una marca por especificación con avisos pendientes de pregunta, fin de turno o archivado recibidos en segundo plano desde la última apertura. Debe identificar el proyecto, la copia de trabajo y la entrada exacta, con independencia del título o la posición en la lista.

#### Scenario: Dos resultados y una consulta de la campana
- **WHEN** mientras se edita A terminan dos turnos de B, caducan los emergentes y se consulta la campana sin activar ningún aviso
- **THEN** B conserva una única marca y el historial muestra los dos resultados
- **AND** A mantiene el foco y el borrador intacto.

#### Scenario: Orígenes sin correspondencia
- **WHEN** llegan avisos de una sesión libre y de una sesión sin asociación inequívoca y se guarda una edición manual sin aviso
- **THEN** ambos avisos siguen disponibles en la campana y ninguna fila adquiere una marca por esos hechos.

#### Scenario: Archivado con entrada homónima
- **WHEN** se notifica el archivado de B y en Todas aparecen ese archivo, un archivo anterior y una capacidad vigente con el mismo nombre
- **THEN** solo el archivo correspondiente al aviso muestra la marca.

### Requirement: Reconocer la revisión al acceder al destino

Trama debe (SHALL) retirar la marca al abrir explícitamente la especificación o acceder con éxito a su conversación asociada desde un aviso. La revisión abarca las novedades de esa entrada recibidas hasta iniciar la apertura. Debe conservar el historial y las reglas de atención de las preguntas.

#### Scenario: Apertura directa y nueva llegada
- **WHEN** se abre B desde la lista tras dos resultados y más tarde llega un tercer resultado de B en segundo plano
- **THEN** la marca desaparece al abrir B y reaparece al llegar el tercer resultado
- **AND** un refresco sin novedades entre ambos hechos no la reactiva.

#### Scenario: Apertura desde el emergente
- **WHEN** dos copias tienen una propuesta homónima pendiente y se pulsa la notificación emergente de la segunda
- **THEN** se muestra su documento y solo se retira la marca de la segunda copia.

#### Scenario: Pregunta elegida en el visor
- **WHEN** se activa con Intro una pregunta de B en la campana mientras C tiene un resultado sin revisar
- **THEN** se enfoca la conversación de B y desaparece su marca, mientras C sigue marcada
- **AND** al salir sin responder la campana vuelve a contar la pregunta y F11 mantiene su prioridad sin duplicar el aviso.

#### Scenario: Navegación cancelada o fallida
- **WHEN** se cancela la salida de un borrador o falla la apertura del destino de un aviso
- **THEN** se conserva el contexto anterior y la marca sigue disponible cuando la fila vuelve a ser accesible.
