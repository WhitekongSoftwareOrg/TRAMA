# Diseño del control local de Trama

## Context

El lanzador `trama` pasa los argumentos a `panel/__main__.py`, que prepara la terminal y arranca Textual. La instancia viva conoce las pestañas, las vistas y los diálogos. SQLite conserva asociaciones entre proyectos, copias y sesiones, pero no refleja toda la interfaz. Los procesos de tmux pueden sobrevivir a F10.

Las operaciones se reparten entre `Trama.BINDINGS`, botones, menús, controles de los paneles y diálogos. Por ejemplo, F7 alterna Archivos según el ancho, `select` puede volver al agente y F9 permite previsualizar y cancelar. El progreso se calcula leyendo Markdown. No hay un planificador de acciones. El cambio activo de Tailscale limita su canal al ciclo de conexión y rechaza órdenes.

## Goals / Non-Goals

- Permitir que un agente identifique el destino, solicite una operación de Trama y verifique qué ocurrió incluso si cambia el foco.
- Compartir las reglas de negocio entre personas y agentes. Dejar las decisiones reservadas a la persona en la interfaz local.
- El alcance cubre los efectos que ofrece Trama. Quedan fuera las funciones internas de programas externos, el control remoto, la ejecución con Trama cerrada y las recurrencias. El primer contrato permite tantas tareas puntuales como se necesiten.

## Decisions

### CLI local con una skill distribuida junto al programa

| Alternativa | Evaluación para Trama |
| --- | --- |
| Skill por sí sola | Puede explicar un flujo, pero carece de acceso al estado de Textual. Simular pulsaciones depende del idioma, el ancho y el foco. |
| Servidor MCP como entrada principal | Ofrecería herramientas con esquemas a clientes MCP. Requeriría integrar el arranque y la configuración de cada cliente y seguiría necesitando comunicar con la instancia viva. |
| CLI con JSON y skill de Trama | Los agentes con ejecución local pueden usar el mismo comando, incluso sin carga nativa de skills. Permite probar el contrato desde un proceso independiente y distribuirlo con el lanzador existente. |

Elegir la tercera opción. Un adaptador MCP posterior podría consumir los mismos esquemas y controles. No forma parte de este cambio. Separar `agent` antes de abrir fuentes, detectar gráficos o crear `Trama`. Mantener los recorridos actuales sin argumentos y con `--desktop`. Instalar la guía con el programa y exponerla también mediante `trama agent help`. Dar al proceso la ruta del ejecutable de su propia instalación y de la guía, incluso desde una copia aislada. Conservar los mensajes de OpenSpec y las sesiones libres sin enviarles un encargo ficticio.

### Contrato propuesto para la primera versión

| Invocación | Resultado |
| --- | --- |
| `trama agent context` | Instancia, sesión, fase, alcance, pestaña, proyecto, copia y selección autorizados, con identificadores reutilizables. |
| `trama agent actions` | Identificadores, esquemas, efectos, disponibilidad, motivos, confirmación y posibilidad de programar. Incluye las consultas de documentos, secciones, temas y demás destinos. |
| `trama agent run <acción>` | Lee un objeto JSON de la entrada estándar con destino y parámetros. Devuelve el efecto comprobado o una referencia consultable si continúa. |
| `trama agent status <id>` | Estado y resultado de una operación o de una revisión humana. |
| `trama agent schedule create` | Lee la misma petición, con acción, instante futuro con desfase horario y clave de idempotencia. Devuelve la tarea y su vencimiento. |
| `trama agent schedule list`, `show <id>`, `cancel <id>` | Permiten localizar, inspeccionar y cancelar tareas del ámbito autorizado. |

Ejemplo con identificadores ficticios obtenidos mediante consultas previas. Para `run document.open`, la entrada sería `{"tab":"t1","entry":"changes/reservar-butacas","document":"design.md"}`. Para `schedule create` sería `{"key":"progreso-17","at":"2030-05-04T17:00:00+02:00","action":"section.open","args":{"tab":"t1","section":"progress","entry":"changes/reservar-butacas"}}`.

Usar un objeto por respuesta en la salida estándar con `version`, `id`, `status`, destino y datos o error con código estable y diagnóstico localizado. Distinguir `succeeded`, `pending`, `awaiting_user`, `cancelled` y `failed`. Salida 0 para una consulta válida o una operación admitida y distinta de cero para rechazo o fallo inmediato. La skill exigirá consultar el estado antes de anunciar que algo terminó. Aislar mensajes del lanzador en la salida de diagnóstico. Rechazar versiones incompatibles y campos imprevistos antes de actuar.

### Destino y autorización por sesión

Usar un socket Unix por ejecución en un directorio privado del usuario, con propietario y permisos verificados. Validar la identidad local del proceso y una autorización efímera vinculada a instancia, sesión, fase y alcance. No basta conocer una ruta, el directorio actual o el identificador de tmux. No abrir puertos ni admitir solicitudes desde `Connections`.

En `Tmux.start` y `resume`, asociar solo los procesos interactivos con una referencia opaca a su enlace local. Separar el secreto de argumentos, prompts, trazas, historial, SQLite y entorno global de tmux. Usar material efímero en el directorio privado y verificar la pertenencia del cliente al proceso autorizado. Liberarlo al revocar, finalizar la sesión o salir de Trama. Para una terminal superviviente, renovar el enlace desde la interfaz tras verificar la asociación y la fase, sin reiniciar el proceso. Si faltan datos sobre su origen, solicitar vinculación local y mantener el acceso bloqueado hasta resolverla.

Derivar el alcance de la asociación que conserva Trama. Las sesiones de planificación y desarrollo mantienen proyecto, copia y restricciones Git. Las libres pueden pedir otras operaciones de la aplicación con destino explícito y revisión local para ampliar el ámbito. Pedir confirmación local también al exponer datos de otra sesión, enviar entrada a una terminal, cambiar permisos, terminar procesos o producir efectos externos. La decisión corresponde a la persona aunque el cliente se haya iniciado con permisos totales. No conceder acceso adicional a R ni a F5. Si el cliente bloquea el canal, explicar la limitación sin cambiar su configuración.

### Un registro compartido de acciones

Registrar cada operación de usuario con identificador estable, esquema de destino y argumentos, requisitos, nivel de confirmación, política de programación, controlador y comprobación del resultado. Conectar teclas y controles a los mismos controladores que el despachador local. Procesar las peticiones en el bucle de Textual, revalidando el destino justo antes del efecto. Los trabajos largos devolverán un identificador y continuarán de forma asíncrona.

Mantener en pruebas un inventario independiente de accesos y resultados esperados por vista. Incluir atajos, clics, menús contextuales, formularios, selección, filtros y arrastres. Varias entradas pueden representar el mismo efecto. Cubrir proyectos y clonación, pestañas, lectura, planificación, adjuntos, revisión, desarrollo, progreso, sesiones, historial, avisos, terminal, portapapeles, Git, archivos, servicios, apariencia, conexiones y salida. Un control nuevo sin correspondencia hará fallar la comparación. Las confirmaciones humanas se modelan como pasos protegidos de su operación. No exponer un método genérico de pulsaciones, invocación por nombre de función o ejecución de comandos.

- Resolver documentos con `Spec.key`, el origen de la entrada y la ruta relativa obtenida de `Spec.documents()`. Comprobar la raíz y los enlaces antes de abrir. Usar `select(..., resume=False)` y seleccionar el documento tras resolver el filtro. Mantener la lectura de HEAD. Para archivos ordinarios, reutilizar la apertura del explorador en la raíz autorizada.
- Consultar el estado efectivo de la sección y aplicar solo la transición necesaria. Distinguir panel, vista ampliada y diálogo. Cerrar una vista de terminal conserva su proceso. Los diálogos con cambios pendientes conservan su propio flujo de decisión.
- Consultar `PALETTES` y actualizar únicamente el tema sobre las preferencias actuales con el flujo de guardado de F9. Bloquear la operación si hay una edición incompatible en curso.
- En operaciones protegidas, vincular la revisión a los parámetros exactos y al destino. Una petición desde el propio canal nunca equivale a la aprobación humana. Aplicar las comprobaciones vigentes al confirmar, incluidas las de Git.

### Tareas puntuales por instancia

Usar el bucle de la aplicación y una tabla adicional en `Store`. Guardar identificador, propietario y ámbito, acción con parámetros permitidos, clave de idempotencia, vencimiento UTC, estado y resultado mínimo. Rechazar secretos, acciones que programen otras tareas y entradas que no puedan conservarse de forma segura. Un servicio permanente o cron perdería el contexto de la pestaña y las revisiones locales.

El primer ciclo a partir del vencimiento reclamará la fila pendiente mediante una transición condicional en SQLite. Aplicar la misma condición al cancelar. Solo la instancia propietaria podrá despachar. Revalidar permisos, estado y destino mediante el mismo registro utilizado en la ejecución inmediata. Una operación protegida quedará a la espera de la persona. Distinguir el lanzamiento de un desarrollo de la finalización de sus tareas OpenSpec.

Al salir o revocar, cancelar lo pendiente de esa autorización y conservar el motivo. Tras una caída, identificar propietarios desaparecidos sin afectar a otras instancias vivas. Registrar pendientes huérfanas como canceladas y operaciones interrumpidas tras la reclamación como resultado desconocido. Evitar el reenvío automático cuando el efecto pudo producirse. Permitir consultar esos resultados tras una nueva vinculación autorizada.

## Risks / Trade-offs

- **Contexto obsoleto o cambio de foco** → Usar identificadores de instancia y destino, validar de nuevo y devolver un error si desaparecen. Nunca elegir otra pestaña por proximidad.
- **Efectos indirectos a través de formularios, terminal o tareas** → Comprobar la operación final, su fase y sus parámetros en todos los accesos. Mantener fuera del canal códigos de conexión, credenciales y contenido privado ajeno.
- **Agentes con acceso amplio al sistema de archivos** → El enlace protege el contrato de Trama. No pretende aislar procesos que ya controlan la cuenta del usuario. Mantener el aislamiento del cliente y documentar ese límite.
- **Cierre antes del vencimiento** → Mostrar al crear la tarea qué instancia debe permanecer abierta y permitir consultar la causa de cancelación. No ejecutar tardíamente en otra instancia.

## Migration Plan

Añadir la tabla de forma idempotente sin tocar asociaciones previas. Distribuir la CLI y la skill tanto en el clon como mediante `scripts/install.sh`. Verificar sesiones antiguas, arranque normal y arranque de escritorio antes de habilitar el canal en procesos nuevos. Para revertir, cerrar la instancia, invalidar los enlaces y restaurar la versión anterior del programa. La tabla adicional podrá quedar inactiva sin borrar preferencias, proyectos, conversaciones ni copias de trabajo.
