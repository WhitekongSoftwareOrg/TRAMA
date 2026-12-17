# Diseño de la programación local

## Context

`panel/workspace.py` mantiene las pestañas de proyecto, Inicio y sesiones libres. `panel/app.py` coordina los atajos y la interfaz Textual. `panel/agents.py` identifica el servidor tmux por directorio de datos y guarda las asociaciones en SQLite. El lanzador `trama` conserva el directorio de origen en `TRAMA_START_DIR` antes de cambiar a la instalación. Actualmente `panel/__main__.py` prepara la terminal gráfica y abre el panel.

El cambio activo de Tailscale amplía «Adaptar las barras al espacio» y limita el canal remoto a la conexión. El delta de este cambio solo amplía «Cambiar de pestaña». Ninguna operación de Jobs pasará por Conexiones.

## Goals / Non-Goals

- Compartir validación, almacenamiento y cálculo de vencimientos entre todos los puntos de entrada, incluso con varias instancias de Trama.
- Separar la conversación de alta del proceso que ejecutará cada encargo. Una conversación puede cerrarse sin que dependa de ella el calendario.
- Mantener la ejecución en la cuenta local. Quedan fuera un servicio de arranque del sistema, calendarios de tipo cron y la modificación del flujo de propuestas de OpenSpec.

## Decisions

### Una pestaña global y una conversación independiente

Reservar un acceso compacto en la tira de pestañas y el atajo Alt+J. Reutilizar la navegación de Workspace con un tipo de pestaña explícito para Jobs. Asociarla a una ruta crearía duplicados entre proyectos y confundiría el listado global con el catálogo de especificaciones. Conservar el filtro al cambiar de contexto y actualizar las filas por identificador al volver y periódicamente mientras sean visibles.

«Programar tarea» abrirá una conversación interactiva independiente en tmux desde la propia pestaña. Usar el agente de F9 y el idioma activo sin pasar por el selector de Ctrl+N ni por el formulario de propuestas. Como directorio inicial se propone la raíz del proyecto de origen si existe o la carpeta de Trama desde Inicio o una sesión libre. El agente debe aclarar el destino de ejecución si no se deduce del encargo. Nunca inferirlo de otra pestaña abierta.

El mensaje inicial en español podría ser el siguiente.

> Vas a ayudar a programar una tarea en Trama. Espera a que la persona te diga qué quiere programar. Averigua el encargo, dónde debe ejecutarse y cuándo, incluida la zona horaria. Para una repetición, concreta la primera fecha y el intervalo. Pregunta solo por lo que falte. Usa una vía de programación de Trama y comunica el identificador y el próximo inicio que devuelva. No ejecutes el encargo ahora.

### Una operación de alta local

Proponer `trama jobs create` con entrada JSON por stdin, una herramienta `schedule_job` en `trama mcp` por stdio y una skill que invoque una de esas dos vías una sola vez. Distribuir la skill con el clon y la instalación, con instrucciones para que el agente la encuentre sin sobrescribir preferencias. En la conversación integrada proporcionar la ruta del lanzador aunque no esté en PATH. Despachar ambos subcomandos antes de abrir la terminal y reservar stdout para las respuestas o el protocolo, incluidos los primeros arranques del lanzador.

| Dato | Regla compartida |
| --- | --- |
| Nombre e instrucciones | Texto no vacío. La skill podrá derivar el nombre del encargo. |
| Destino y agente | Ruta local absoluta accesible y herramienta admitida con ejecución no interactiva. Usar el agente configurado si se omite y guardar la elección resuelta. |
| Modalidad e inicio | Única o periódica, con primer instante futuro en formato ISO 8601 con desplazamiento explícito o UTC. |
| Intervalo | Segundos enteros positivos solo para la modalidad periódica. |
| Respuesta | Identificador estable, modalidad y próxima fecha, o error que identifique el campo o problema operativo. |

La capa común validará antes de guardar. La CLI distinguirá éxito y error por código de salida y MCP por el resultado de la herramienta. La skill comunicará la respuesta real. Una simulación basada únicamente en redactar el encargo no permitiría comprobar el alta.

### Persistencia y ejecución sin la interfaz

Añadir a `trama.db` tablas de tareas e intentos. Guardar la definición, el próximo vencimiento en UTC y, por intento, el vencimiento previsto, el inicio, el fin, la referencia al proceso y el resultado o diagnóstico. Mostrar las fechas en la zona local con su desplazamiento. Un intervalo mide tiempo transcurrido, incluso al cambiar de horario de verano.

Se propone un planificador por directorio de datos, en una sesión tmux separada de las conversaciones. Asegurar su disponibilidad al registrar trabajos y al arrancar Trama con tareas pendientes. Un temporizador de Textual se detendría con F10 y un servicio de sistema añadiría configuración externa. Si no puede arrancar al dar de alta, devolver un error sin confirmar la programación. Al salir del panel, el proceso local podrá seguir trabajando mientras sigan vivos la sesión del sistema y tmux.

1. Seleccionar vencimientos pendientes con un reloj sustituible en pruebas. Para cada periódica atrasada elegir el último turno vencido de la serie original y calcular el siguiente sumando el intervalo. Si hay un intento activo, omitir los turnos que cubra.
2. En una transacción corta, reservar el intento con clave única de tarea y vencimiento, impedir dos intentos activos del mismo Job y avanzar la fecha o vaciarla si es única. Lanzar el proceso fuera de la transacción.
3. Ejecutar mediante un adaptador no interactivo del cliente guardado, con argumentos separados y el directorio validado de nuevo. Mantener los permisos ordinarios del cliente. Los permisos totales de F9 solo corresponden a procesos interactivos compatibles. Registrar el resultado al terminar y exponerlo por separado de la próxima fecha.
4. Al recuperar el planificador, reconciliar intentos activos con sus procesos y resultados persistidos. Si se desconoce el resultado de un intento ya reservado y el proceso desapareció, indicar fallo por interrupción sin repetirlo automáticamente.

## Risks / Trade-offs

- **Caída entre reserva y arranque** → La reserva evita repetir efectos externos, pero puede quedar un intento sin ejecutar. El diagnóstico debe distinguir una interrupción de un éxito.
- **Equipo apagado o sesión finalizada** → No se garantiza ejecución durante la desconexión. Explicar en la ayuda la recuperación al volver a arrancar y la omisión de turnos acumulados.
- **El agente necesita interacción** → Rechazar al registrar un ejecutor sin modo desatendido compatible. Si requiere aprobación durante la ejecución, informar del fallo sin conceder permisos ni cambiar de agente.
- **Datos sensibles** → Mantener las instrucciones en el almacén local y mostrar solo el nombre y un diagnóstico acotado en el listado. Evitar credenciales en mensajes de error.

## Migration Plan

Crear las tablas e índices de forma idempotente al abrir el almacén, sin modificar filas previas. Comprobar la actualización con una base temporal que ya contenga proyectos y sesiones. Para revertir, detener el planificador de esa instalación tras finalizar los intentos activos y volver a la versión anterior conservando las tablas adicionales. Las tareas quedarán inactivas hasta volver a una versión compatible.
