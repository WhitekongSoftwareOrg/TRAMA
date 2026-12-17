# Control de Trama por agentes locales

## Purpose

Permitir que los agentes descubran y utilicen las acciones de una instancia de Trama, al momento o a una hora programada, y comprueben el resultado en el destino autorizado.

## ADDED Requirements

### Requirement: Consultar el contexto local desde la CLI

Trama debe (SHALL) ofrecer `trama agent` desde el clon y la instalación para consultar la instancia, sesión, fase, ámbito y destinos autorizados sin abrir otra interfaz ni alterar la selección.

#### Scenario: Dos instancias con proyectos homónimos
- **WHEN** un agente vinculado a B solicita su contexto mientras A y B tienen proyectos del mismo nombre
- **THEN** obtiene el identificador de B y los identificadores de su sesión, pestaña, proyecto, copia y selección cuando existan
- **AND** puede distinguir los datos ausentes de los destinos disponibles sin recibir datos de A.

#### Scenario: Sin instancia disponible
- **WHEN** se pide el contexto después de cerrar la instancia vinculada
- **THEN** la CLI devuelve un error identificable y no crea otra ventana ni intenta controlar otra instancia.

### Requirement: Descubrir todas las acciones de usuario

Trama debe (SHALL) ofrecer un catálogo consultable con un identificador estable por acción de usuario, descripción, destinos y valores válidos, argumentos obligatorios y opcionales, efecto, disponibilidad, motivo de bloqueo, necesidad de revisión y posibilidad de programación.

#### Scenario: Comparación con la interfaz completa
- **WHEN** se comparan los efectos de todos los atajos, botones, menús, formularios y gestos de las distintas vistas con el catálogo
- **THEN** cada efecto tiene una acción invocable o un paso documentado de esa acción, incluidas las opciones sin atajo
- **AND** las entradas equivalentes como P y Crear pull request comparten la misma operación.

#### Scenario: Cambio de idioma y contexto
- **WHEN** se consulta el catálogo en español y en inglés desde Inicio y después desde un proyecto editable
- **THEN** se conservan los identificadores y esquemas, las explicaciones aparecen en el idioma seleccionado y las acciones que requieren proyecto indican cuándo se pueden usar.

### Requirement: Ejecutar con los mismos efectos que la interfaz

Trama debe (SHALL) permitir solicitar cada acción del catálogo con sus parámetros y destino, aplicar las mismas reglas que en la interacción manual y comprobar el efecto en la instancia correspondiente. Los pasos reservados a una persona deben permanecer bajo su control.

#### Scenario: Operación de proyecto fuera de los accesos principales
- **WHEN** un agente autorizado pide mostrar las diferencias sin commit de un archivo de la rama elegida
- **THEN** se muestra el mismo parche que al seleccionar ese archivo y alcance en F8, sin modificar el índice.

#### Scenario: Acción sin atajo propio
- **WHEN** un agente elige Todos en Servicios y después solicita el ancho permitido de ese panel en una ventana amplia
- **THEN** se aplican el filtro y la anchura con los mismos límites que al pulsar el botón y arrastrar el separador
- **AND** la consulta posterior refleja ambos valores.

#### Scenario: Cambio de foco durante la petición
- **WHEN** se pide una acción para la pestaña A y antes de ejecutarla se activa B
- **THEN** el efecto se produce en A si el destino sigue siendo válido o se informa de que ya no está disponible
- **AND** nunca se aplica la acción a B por estar enfocada.

#### Scenario: Destino ambiguo o petición inválida
- **WHEN** faltan datos para distinguir el destino, la acción es desconocida o los parámetros incumplen su esquema
- **THEN** se identifica el error y el dato que se debe corregir sin ejecutar parcialmente la acción ni seleccionar un destino alternativo.

### Requirement: Comunicar resultados verificables

Trama debe (SHALL) emitir para cada petición de control una única respuesta JSON versionada con identificador de petición, estado, destino cuando se conozca y resultado o error con código estable. Debe distinguir la admisión del resultado final y permitir consultar las operaciones en curso.

#### Scenario: Operación asíncrona
- **WHEN** se inicia una clonación autorizada que sigue en curso al responder
- **THEN** la CLI devuelve un identificador y estado pendiente con salida cero
- **AND** consultar ese identificador permite distinguir el registro efectivo del proyecto de un fallo posterior sin iniciar otra clonación.

#### Scenario: Rechazo de la petición
- **WHEN** se presenta una versión incompatible o una acción no disponible en el contexto
- **THEN** la salida es distinta de cero y el JSON contiene un código de error y un diagnóstico localizado sin mezclar texto de la interfaz.

### Requirement: Limitar el control a la autorización local

Trama debe (SHALL) verificar instancia, sesión, fase, destino y permisos en cada consulta y ejecución, incluidas las diferidas. Debe permitir revocar el acceso localmente, impedir la ejecución arbitraria fuera del catálogo y excluir secretos y datos ajenos de respuestas, historial y trazas de control.

#### Scenario: Intento desde otro origen
- **WHEN** un cliente remoto conectado, un proceso local sin autorización o una sesión con un enlace revocado solicita consultar o ejecutar acciones
- **THEN** no obtiene información del proyecto ni produce efectos en Trama
- **AND** ni el identificador de instancia ni un código de conexión permiten autorizar la petición.

#### Scenario: Planificación con permisos totales del cliente
- **WHEN** una sesión de planificación intenta iniciar desarrollo, publicar, cambiar de copia o usar una terminal o tarea diferida para provocar esos efectos
- **THEN** se rechaza la petición sin iniciar procesos, modificar archivos ni crear tareas programadas.

#### Scenario: Datos privados
- **WHEN** se solicita el panel de conexiones con un código vigente o se consulta una operación denegada sobre otra sesión
- **THEN** la respuesta, el registro de operaciones y los diagnósticos omiten el código, las credenciales, los adjuntos y el contenido privado ajeno.

### Requirement: Conservar las decisiones humanas

Trama debe (SHALL) someter a revisión local las confirmaciones de la aplicación y las solicitudes del agente que amplíen acceso, cambien permisos, envíen entrada a terminales, terminen procesos o causen efectos externos. Debe mostrar origen, destino y efecto, y admitir únicamente la decisión de la persona sobre esa petición.

#### Scenario: Revisión de una subida
- **WHEN** un agente habilitado solicita subir una rama y después intenta confirmar su propia revisión
- **THEN** la operación queda pendiente de la persona, que puede revisar archivos y remoto, sin commit ni envío
- **AND** si la persona cancela se informa de la cancelación y si cambian los archivos antes de confirmar se interrumpe el envío para una nueva revisión.

#### Scenario: Aprobación limitada
- **WHEN** la persona autoriza cerrar una sesión libre concreta a petición del agente
- **THEN** se termina únicamente esa sesión y la decisión no autoriza cerrar una segunda ni responder a avisos del cliente.

### Requirement: Programar una acción puntual

Trama debe (SHALL) permitir crear, listar, consultar y cancelar tareas locales para una acción programable con destino, argumentos, clave de idempotencia e instante futuro con desfase horario explícito. Debe informar del identificador, estado, vencimiento y necesidad de mantener abierta la instancia vinculada.

#### Scenario: Alta y reintento
- **WHEN** se solicita dos veces con la misma clave y datos abrir Progreso de un cambio a las 17:00 con desfase +02:00 en una fecha futura
- **THEN** se obtiene el mismo identificador y la lista del ámbito muestra una sola tarea para las 15:00 UTC
- **AND** reutilizar la clave para otro destino o instante se rechaza y las casillas de OpenSpec permanecen intactas.

#### Scenario: Entrada no programable
- **WHEN** se pide una hora pasada, una fecha sin zona, una acción prohibida, una tarea recursiva o una operación que exigiría almacenar secretos
- **THEN** se rechaza la solicitud con la causa y no se añade ninguna tarea.

#### Scenario: Cancelación antes del vencimiento
- **WHEN** se cancela una tarea pendiente y después llega la hora prevista
- **THEN** la consulta indica que fue cancelada y no se realiza la acción.

### Requirement: Despachar una sola vez al vencer

Trama debe (SHALL) despachar cada tarea como máximo una vez, en el primer ciclo disponible a partir del instante previsto, revalidando su autorización y destino. Debe conservar un resultado consultable, sin trasladar la tarea a otro proyecto o instancia ni repetir operaciones de resultado incierto.

#### Scenario: Vencimiento con dos instancias abiertas
- **WHEN** el reloj alcanza el vencimiento de una tarea de A, la instancia B comparte sus datos locales y se producen varias comprobaciones seguidas
- **THEN** antes del vencimiento no hay efecto, solo A ejecuta una vez la acción y la tarea muestra el resultado correspondiente.

#### Scenario: Destino eliminado o autorización revocada
- **WHEN** antes de vencer se elimina la copia de destino o se revoca el acceso del agente
- **THEN** la tarea queda fallida por destino ausente o cancelada por revocación, con el motivo consultable y sin efecto en otra copia.

#### Scenario: Revisión al vencer
- **WHEN** vence una acción que requiere decisión humana
- **THEN** se indica que espera revisión y el efecto permanece pendiente hasta que la persona decida sobre los datos vigentes.

#### Scenario: Salida e interrupción
- **WHEN** la instancia se cierra con tareas pendientes o se interrumpe tras iniciar una operación sin registrar su resultado
- **THEN** al volver a vincularse se pueden consultar las pendientes como canceladas por cierre y la interrumpida como resultado desconocido
- **AND** ninguna se ejecuta automáticamente al abrir de nuevo Trama.
