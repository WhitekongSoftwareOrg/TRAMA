# Historial unificado

## Purpose

Encontrar conversaciones anteriores y recuperar su contexto aunque la estructura del proyecto haya cambiado.

## Requirements

### Requirement: Mostrar sesiones recientes

Trama debe (SHALL) combinar los agentes abiertos y los registros locales disponibles, incluidos los de Google Antigravity CLI cuando se puedan identificar de forma fiable.

#### Scenario: Coincidencia exacta de identificador
- **WHEN** una conversación abierta tiene el mismo identificador que una guardada
- **THEN** la pantalla de inicio muestra una sola entrada y da prioridad a la terminal activa.

#### Scenario: Conversaciones de Google Antigravity
- **WHEN** hay registros locales compatibles de Google Antigravity con identificador y directorio verificables, además de entradas de otros clientes
- **THEN** Inicio muestra las entradas recientes en el orden habitual y F3 permite filtrar por Google Antigravity y buscar también las anteriores al límite de Inicio
- **AND** una coincidencia por cliente e identificador exacto se muestra una sola vez, aunque exista una terminal activa; dos conversaciones distintas del mismo directorio no se fusionan.

#### Scenario: Fuente local no disponible
- **WHEN** los metadatos de Google Antigravity faltan, están dañados o tienen un formato no compatible
- **THEN** se omiten las entradas que no se puedan verificar sin bloquear Inicio ni F3 ni afectar a las terminales vivas o al historial de otros clientes.

### Requirement: Buscar fuera de los recientes

Trama debe (SHALL) permitir consultar con F3 el historial local sin el límite del inicio.

#### Scenario: Búsqueda de una conversación antigua
- **WHEN** se combinan palabras del título y el proyecto sin tildes o con otras mayúsculas
- **THEN** aparecen las coincidencias aunque sean anteriores a las sesiones recientes.

### Requirement: Recuperar el contexto

Trama debe (SHALL) abrir la sesión en su proyecto y especificación cuando se conserva la asociación.

#### Scenario: Reanudación tras el archivado
- **WHEN** la conversación guardada corresponde a una rama con su propuesta archivada
- **THEN** se recuperan el proyecto, el cambio y la terminal correspondientes.

#### Scenario: Recuperación de Google Antigravity desde F3
- **WHEN** se selecciona una conversación de Google Antigravity en F3 después de elegir otro cliente en F9
- **THEN** si la terminal sigue viva se enfoca el mismo proceso; si terminó y se conoce el identificador nativo exacto, se intenta reanudar ese hilo con `agy` en el directorio correspondiente y con los permisos interactivos vigentes
- **AND** no se inicia una conversación nueva ni se usa la última conversación del directorio como sustituto.

### Requirement: Resolver asociaciones perdidas

Trama debe (SHALL) usar una pestaña libre cuando la especificación ya no está disponible.

#### Scenario: Directorio original eliminado
- **WHEN** el directorio de origen también ha desaparecido
- **THEN** se intenta reanudar la conversación desde la raíz de Trama.

#### Scenario: Hilo de Google Antigravity no recuperable
- **WHEN** la terminal ya terminó y el hilo exacto de Google Antigravity no es recuperable porque falta un identificador verificable, falta `agy` o el cliente rechaza la recuperación en el directorio correspondiente
- **THEN** Trama muestra el motivo del fallo o mantiene visible el diagnóstico del cliente y no sustituye el hilo ni concede control local basado en una asociación no verificada.

### Requirement: Buscar sesiones desde el panel de escritorio

Trama debe (SHALL) mostrar bajo los proyectos de Inicio de escritorio las sesiones recientes y un campo independiente que filtre el historial local completo con los criterios de texto de F3. Debe permitir reanudar la fila elegida con las mismas reglas de recuperación que F3.

#### Scenario: Encontrar una sesión anterior a los recientes
- **WHEN** hay seis conversaciones más nuevas que «Revisión» del proyecto Lumbre y se escribe «revision LUMBRE» en el buscador inferior
- **THEN** la conversación antigua aparece en el panel sin abrir otro diálogo y sin cambiar la consulta ni la selección de carpetas
- **AND** al activarla con Intro o con el ratón se recupera esa conversación y, si sigue viva, se enfoca su terminal sin duplicarla.

#### Scenario: Limpiar una consulta sin coincidencias
- **WHEN** se introduce una consulta sin resultados y se pulsa Intro en el campo de sesiones
- **THEN** se indica que no hay coincidencias y no se abre ningún proyecto ni sesión
- **AND** al borrar la consulta vuelve la lista de recientes en su orden original.

#### Scenario: Consultar el historial aparte
- **WHEN** se abre F3 desde el buscador inferior, se cambia el filtro de cliente y se cierra sin elegir sesión
- **THEN** el foco vuelve al buscador de Inicio con su consulta y resultados anteriores.
