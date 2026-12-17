# Actividad y avisos entre sesiones

## Purpose

Saber qué agente espera una decisión aunque el usuario esté en otra pestaña.

## Requirements

### Requirement: Señalar trabajo en curso

Trama debe (SHALL) animar el indicador de la lista y de Retomar durante la actividad detectada.

#### Scenario: Actividad en una terminal oculta
- **WHEN** un agente muestra una señal reconocida de procesamiento
- **THEN** la especificación correspondiente aparece trabajando.

### Requirement: Avisar de preguntas

Trama debe (SHALL) detectar peticiones de respuesta y aprobación en las terminales ocultas.

#### Scenario: Petición de aprobación
- **WHEN** aparece una pregunta reconocida en otra sesión
- **THEN** se muestra el aviso azul y se solicita una notificación y un sonido si están disponibles.

### Requirement: Priorizar la atención

Trama debe (SHALL) abrir con F11 la sesión que requiere una decisión antes que un resultado pendiente.

#### Scenario: Dos avisos simultáneos
- **WHEN** hay un resultado y una pregunta en sesiones diferentes
- **THEN** la conversación con la pregunta recibe el foco y el otro aviso se conserva.

### Requirement: Diferenciar el fin del turno

Trama debe (SHALL) confirmar la inactividad tras dos lecturas consecutivas sin trabajo.

#### Scenario: Redibujado transitorio
- **WHEN** desaparece la señal de trabajo durante un solo refresco
- **THEN** se mantiene el indicador hasta confirmar la transición.

### Requirement: Notificar el archivado

Trama debe (SHALL) vigilar el archivo del cambio asociado sin confundirlo con archivos anteriores.

#### Scenario: Detección repetida del mismo archivo
- **WHEN** el cambio se mueve al archivo y desaparece de los activos
- **THEN** se registra su finalización una vez aunque se repita la comprobación.

### Requirement: Acceder a los avisos desde una campana

Trama debe (SHALL) sustituir el botón de aviso con texto y atajo F11 de la barra de pestañas por una campana en el pie de la pantalla. La campana debe seguir accesible sin pendientes e indicar cuántas sesiones requieren atención, destacando en azul las preguntas.

#### Scenario: Acceso desde una ventana estrecha
- **WHEN** hay una pregunta y un resultado pendientes en dos sesiones y la ventana mide 70 columnas por 24 filas
- **THEN** la campana muestra dos pendientes y la señal azul tanto en Inicio como en el proyecto y en una sesión libre
- **AND** la barra de pestañas conserva sus controles e indicadores de estado sin mostrar el antiguo botón de F11.

#### Scenario: Primera consulta sin avisos
- **WHEN** la persona hace clic en la campana antes del primer aviso
- **THEN** se abre el visor con un mensaje de historial vacío y Esc devuelve el foco a la vista anterior.

#### Scenario: Consultar sin atender
- **WHEN** la persona abre la campana con el teclado, recorre la lista y sale con Esc sin elegir un aviso
- **THEN** conserva la pestaña, la selección y los pendientes anteriores
- **AND** al pulsar F11 se abre directamente la sesión prioritaria aunque el último aviso recibido corresponda a otra sesión.

### Requirement: Consultar todos los avisos de agentes en orden temporal

Trama debe (SHALL) conservar en el visor cada aviso emitido durante la ejecución actual, incluidas las preguntas, los finales de turno de planificación o desarrollo y los archivados. Debe mostrar primero el más reciente, con fecha y hora, tipo, agente y proyecto y cambio asociados o identificador de sesión libre, sin exponer texto de la conversación.

#### Scenario: Varios turnos de una misma sesión
- **WHEN** se consultan dos finales de turno distintos de un agente, caducan los mensajes emergentes y se vuelve a abrir la campana sin pendientes
- **THEN** el visor conserva ambos resultados en orden inverso de emisión, incluso si coinciden sus horas visibles
- **AND** los refrescos del mismo estado no añaden filas.

#### Scenario: Orden independiente de la prioridad de atención
- **WHEN** llega una pregunta de una sesión libre y después termina el desarrollo de otro proyecto
- **THEN** el visor muestra el desarrollo encima de la pregunta y F11 desde la vista principal sigue dando prioridad a la pregunta.

#### Scenario: Pregunta todavía sin resolver
- **WHEN** se entra en una sesión con una pregunta y se sale de ella sin responder
- **THEN** la campana vuelve a contar la sesión como pendiente y el visor conserva una sola fila para esa pregunta.

### Requirement: Buscar y recorrer los avisos

Trama debe (SHALL) filtrar al escribir sobre todos los avisos del visor por tipo o mensaje visible, agente, proyecto, especificación e identificador de sesión libre. Todas las palabras de la consulta deben coincidir entre esos campos, sin distinguir mayúsculas ni tildes y manteniendo el orden temporal.

#### Scenario: Búsqueda combinada y limpieza
- **WHEN** la persona busca «LUMBRE sesion» entre avisos de varios proyectos con un cambio llamado «sesión» en Lumbre
- **THEN** solo aparecen los avisos que contienen ambos términos, aunque estén en campos diferentes
- **AND** al borrar la consulta vuelve la lista completa, incluidos los avisos ya atendidos.

#### Scenario: Consulta sin coincidencias
- **WHEN** ningún aviso coincide con la consulta
- **THEN** el visor indica que no hay resultados, permite editar la búsqueda e Intro no cambia de sesión.

#### Scenario: Llegada de un aviso durante la navegación
- **WHEN** la persona ha resaltado un resultado con las flechas y llega otro aviso que coincide con la búsqueda
- **THEN** el nuevo aviso aparece al principio sin alterar la consulta ni el aviso resaltado
- **AND** se puede recorrer con el teclado o el ratón toda la lista aunque exceda el alto disponible.

### Requirement: Abrir el destino elegido en el visor

Trama debe (SHALL) cerrar el visor al activar una fila válida con clic o Intro y enfocar la terminal de origen con su proyecto y especificación seleccionados cuando estén asociados. La selección explícita prevalece sobre la prioridad de F11 y debe reutilizar las pestañas y sesiones existentes.

#### Scenario: Resultado elegido mientras hay una pregunta en otro proyecto
- **WHEN** dos proyectos tienen un cambio con el mismo título y se pulsa la fila de un resultado del segundo mientras el primero espera respuesta
- **THEN** se enfoca la terminal del segundo en su propia pestaña, F2 permite leer su cambio y la pregunta del primero sigue pendiente.

#### Scenario: Apertura de una sesión libre
- **WHEN** se pulsa Intro sobre el aviso de una sesión libre activa
- **THEN** se enfoca esa conversación sin asociarla a la especificación seleccionada anteriormente.

#### Scenario: Sesión cerrada tras el archivado
- **WHEN** se selecciona el aviso de una sesión que ya terminó y cuyo cambio se ha archivado
- **THEN** se abre la lectura del cambio archivado correspondiente en su proyecto sin iniciar otro agente.

#### Scenario: Destino desaparecido
- **WHEN** se activa un aviso desde el visor o el mensaje emergente y ya no se puede localizar ni la sesión ni la especificación
- **THEN** Trama informa de que el destino no está disponible, mantiene el contexto de trabajo y conserva el aviso para consulta.

### Requirement: Abrir la especificación desde la notificación emergente

Trama debe (SHALL) conservar el aspecto, el contenido y la duración habituales del aviso emergente de agente y permitir abrir con un clic su especificación en modo lectura, sin pasar por el visor. Si solo existe la terminal de origen, debe enfocarla. La misma acción debe estar disponible en las notificaciones de escritorio que admitan activación mientras Trama esté abierta.

#### Scenario: Fin de la creación de una propuesta
- **WHEN** se pulsa el aviso emergente al terminar la creación de una especificación desde otra pestaña
- **THEN** se abre la propuesta recién creada en el proyecto y la copia de trabajo correctos, aunque al iniciar la sesión aún careciera de nombre.

#### Scenario: Fin de turno durante el desarrollo
- **WHEN** coinciden dos notificaciones y se pulsa la de un desarrollo con la terminal todavía activa
- **THEN** se muestra el documento de ese cambio, Retomar permite regresar a su terminal y el otro aviso permanece disponible
- **AND** la navegación no envía texto ni aprobaciones al agente.

#### Scenario: Activación desde el escritorio
- **WHEN** se activa una notificación en un escritorio compatible con Trama abierta
- **THEN** se abre el mismo destino que al pulsar el aviso interno correspondiente, aunque haya llegado otro después.

#### Scenario: Aviso sin interacción
- **WHEN** el aviso caduca o el escritorio carece de soporte para acciones
- **THEN** se mantiene el foco actual y el aviso sigue disponible en la campana
- **AND** se mantienen las notificaciones y sonidos habituales cuando estén disponibles.
