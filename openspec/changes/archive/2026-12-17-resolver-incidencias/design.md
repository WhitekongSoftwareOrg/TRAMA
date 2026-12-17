# Diseño de la revisión de incidencias

## Context

En `panel/app.py`, la apertura de una sesión libre permite elegir carpeta y agente. El modo `free` arranca sin mensaje inicial y actualiza la preferencia de sesiones libres. La resolución de conflictos (`resolve`) necesita una PR y usa la copia de trabajo de la propuesta. Ninguno de esos dos recorridos admite directamente un informe del proyecto con adjuntos.

El cambio activo `conexiones-remotas-tailscale` amplía «Adaptar las barras al espacio» en `espacio-de-trabajo`. El delta de este cambio añade requisitos a `sesiones` y deja intacto ese requisito compartido.

## Goals / Non-Goals

- **Objetivos.** Compartir el editor y la preparación de evidencias, conservar el proyecto de origen y entregar un único mensaje de diagnóstico a cualquier cliente compatible.
- **Fuera de alcance.** Importar tickets externos, mantener estados de incidencias, cambiar las preferencias de agentes o iniciar automáticamente una propuesta, una corrección o una publicación.

## Decisions

### 1. Fijar el proyecto y mostrar el agente antes del envío

Situar el botón inmediatamente después de `#free` en la barra superior. Permitir activarlo con foco e Intro o con el ratón. En anchos reducidos, abreviar la etiqueta y conservar el nombre completo en la ayuda. Ajustar los umbrales de compactación con base Git y sin ella, manteniendo el acceso a Conexiones.

Tomar la raíz de la pestaña de proyecto al abrir el editor. Mostrar esa ruta y el agente general de F9, como en la revisión de conflictos. El selector de sesión libre permitiría enviar el informe a la instalación de Trama o usar accidentalmente el último cliente libre. Por ese motivo se omite ese selector y se desactiva la acción cuando falta un proyecto activo.

### 2. Compartir la edición, separar los envíos

Parametrizar el formulario `NewSpec` de `panel/widgets.py` para conservar los controles, el borrador y la validación en ambos usos. Cambiar título, ayuda, ejemplo y destino de envío según el contexto. Al igual que en el formulario actual, una captura por sí sola puede documentar el fallo. Duplicar el editor obligaría a mantener dos tratamientos del portapapeles.

Usar `prepare_inputs` en `panel/attachments.py` con una variante del texto de referencia para incidencias. Mantener el tratamiento actual de rutas, imágenes y descripciones largas. Evitar que la nota de los adjuntos solicite preparar una especificación. Conservar los originales del borrador hasta confirmar el arranque, bloquear envíos simultáneos y recuperar el editor si falla la preparación o el inicio. Validar la ruta, el ejecutable y tmux antes de entregar el informe.

### 3. Separar la sesión de incidencia de las ramas y propuestas

Introducir un modo independiente `issue` en `panel/agents.py` con proyecto, agente y clave de especificación vacía. Reutilizar la apertura de pestañas independientes en `panel/workspace.py` y distinguir la incidencia en su título. Compartir la gestión de cierre y recuperación de pestañas, manteniendo la escritura de la preferencia de agente libre exclusivamente en el flujo de Ctrl+N. Excluir estas sesiones de la asociación automática con cambios nuevos y de la atribución de actividad a otra pestaña.

La ruta de lanzamiento de especificaciones prepara un worktree y puede reutilizar conversaciones existentes. El envío de incidencias iniciará directamente una conversación nueva en la raíz fijada, con la política de permisos de F9. Registrar la sesión tras el arranque y evitar registros huérfanos si falla la apertura. El campo de modo existente en SQLite permite distinguirla sin migrar registros anteriores.

### 4. Pedir una revisión que pueda comprobarse

Construir en `panel/specs.py` un mensaje inicial propio en español o inglés. Separar las instrucciones del informe y tratar los archivos como evidencias. Pedir al agente que consulte en el proyecto las especificaciones vigentes y los cambios activos relacionados, siga el flujo afectado a través de la configuración, el código y las pruebas, y explique la diferencia entre el comportamiento observado y el esperado. Si faltan datos, pedir que identifique la limitación. Solicitar una causa probable, una corrección y pasos de verificación, con espera explícita antes de intervenir.

Así se evita incluir todo el repositorio en la línea de comandos. Usar los mecanismos existentes de cada cliente para transmitir el mensaje y las imágenes. Verificar el mensaje entregado y sus referencias con clientes simulados, sin depender de una respuesta concreta de un modelo.

## Risks / Trade-offs

- **El agente puede tener permisos de escritura** → Indicar en el editor que se solicitará primero un diagnóstico. La espera es una instrucción al agente, no una garantía de aislamiento del proceso. Conservar la política vigente de permisos.
- **La copia de una especificación puede diferir del proyecto** → Mostrar la ruta de destino antes del envío y comprobarla de nuevo al confirmar. Evitar cualquier cambio silencioso de carpeta.
- **Una referencia puede desaparecer o estar dañada** → Interrumpir la preparación completa, indicar el archivo afectado y permitir retirarlo o sustituirlo sin perder el informe.
- **Falta de espacio en la barra** → Probar ambos idiomas con una base larga y actualización pendiente a los anchos usados por las pruebas de Conexiones, incluida la recuperación del ancho inicial.
