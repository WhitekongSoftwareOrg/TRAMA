# Design

## Context

`Activity.alert` emite los avisos internos y solicita los del escritorio. `unread` conserva como máximo un detalle por sesión y pierde esa entrada al enfocar la conversación. `draw_alerts` reconstruye los pendientes de preguntas sin responder y muestra el primero en `#tab-line`. El sondeo de actividad confirma los finales de turno y el seguimiento de archivados identifica cada cierre por separado.

## Goals / Non-Goals

**Goals**

- Dar a cada aviso una identidad estable para poder elegirlo aunque cambien el foco, el filtro o el orden de las filas.
- Distinguir la consulta de un resultado de la atención a una pregunta y preservar los atajos de Trama.

**Non-Goals**

- Recuperar avisos de ejecuciones anteriores, importar mensajes de chat o incluir avisos genéricos de la interfaz.
- Cambiar la detección de actividad, lanzar agentes desde el visor, alterar F3 o exigir servicios de escritorio.

## Decisions

### Registrar una vez cada emisión

Crear una colección en memoria por instancia de Trama. Añadir una entrada al emitir cada aviso de agente tras las comprobaciones actuales de visibilidad y transición, antes de distribuirlo a los distintos canales. Usar una secuencia creciente como identidad y orden de recepción, con hora local para presentación. Guardar tipo, herramienta, sesión, ruta del proyecto, clave de rama o cambio y datos de presentación mínimos. Al detectar un archivado sin terminal viva, recuperar esos datos del registro local de la ejecución.

Reconstruir el historial desde `unread` perdería los turnos anteriores. Mantener `pending_alerts` como fuente del contador y de F11 permite seguir dando prioridad a las preguntas. Abrir la lista, filtrar o cerrar un mensaje emergente conserva los pendientes. Enfocar la conversación sigue aplicando las reglas actuales. Leer la especificación deja disponible el salto a la terminal con F11 mientras siga pendiente. Volver a señalar una pregunta sin respuesta actualiza el contador sin emitir otra fila.

### Separar la campana de la barra de pestañas

Reservar espacio en el extremo derecho de `#footer` para un botón enfocable con nombre accesible, campana y contador de sesiones pendientes. El modo compacto abreviará los textos auxiliares. Se conservan los indicadores de cada pestaña. Reutilizar la posición del botón anterior seguiría restando ancho a los nombres de las pestañas.

Seguir el patrón de `SessionHistory` para el diálogo de Textual con búsqueda, lista desplazable, flechas, Intro y Esc. La campana se activa con clic o con Intro cuando tiene el foco. El visor usa la normalización de `panel/recent.py` para buscar cada palabra en los campos traducidos y visibles. Al cambiar los resultados, conservar la selección por identidad si sigue presente. Al cancelar, restaurar el foco sin enviar las teclas al proceso de tmux.

### Resolver el destino al activar el aviso

Usar la asociación del proyecto, la sesión y la clave en `Store.session_spec`, `branch_item` y el catálogo, actualizándola si al crear la propuesta aún no se conocía el cambio. Verificar el origen antes de cambiar de pestaña. Evitar deducirlo del título o de la posición en la lista, que pueden coincidir entre proyectos. Resolver los cambios archivados en su propia copia de trabajo.

| Origen de la acción | Con sesión y especificación | Solo sesión | Solo especificación |
| --- | --- | --- | --- |
| Fila del visor | Enfocar la terminal exacta con el cambio seleccionado | Retomar la terminal viva | Mostrar el documento |
| Aviso emergente o acción de escritorio | Mostrar el documento y conservar la terminal | Retomar la terminal viva | Mostrar el documento |

Reutilizar `open_project`, `resume_live` y las pestañas libres existentes. Para leer, seleccionar la clave validada con `resume=False` y dar acceso a la terminal de origen desde Retomar. La selección automática de un agente preferido podría abrir otra conversación del mismo cambio. Si faltan ambos destinos, informar sin cambiar de contexto. F11 mantiene su ruta directa a los pendientes desde la pantalla principal.

### Asociar cada notificación a su propio aviso

Mantener la presentación actual de los avisos de agente en Textual, incluido el plazo de seis segundos, con un control de clic vinculado a la identidad del aviso. Las demás notificaciones de la aplicación conservan su manejo actual. Un clic sobre un aviso nunca debe propagarse a la terminal subyacente.

Cuando el escritorio admita acciones, gestionar la activación de la notificación de forma asíncrona y entregar al hilo de interfaz únicamente la identidad local asociada. Si hay un diálogo que impide cambiar de contexto, conservar la acción hasta que se cierre. Mantener el envío simple con `notify-send` cuando falte soporte. Separar la espera de la acción del trabajo de envío para que no retrase otras notificaciones ni el sonido. Al salir, descartar las acciones pendientes.

## Risks / Trade-offs

- **Sesiones largas** → Conservar solo metadatos de avisos y actualizar la lista cuando cambien los datos o la búsqueda. El consumo crece con las emisiones hasta cerrar Trama.
- **Notificaciones tardías o duplicadas** → Verificar la identidad y disponibilidad al activar. No registrar filas desde el redibujado, el sonido ni la respuesta del escritorio.
- **Datos privados** → Usar los mismos detalles públicos del aviso actual, sin capturas, transcripciones ni rutas completas en el escritorio. Mantener las rutas de resolución dentro de Trama.

## Migration Plan

El historial empieza vacío al iniciar Trama y se descarta al cerrar. La reversión recupera el botón anterior y el envío simple sin migrar datos ni afectar a las sesiones existentes.
