# Diseño de la actualización de Trama

## Context

`pyproject.toml` declara `0.1.0`. El README identifica el repositorio oficial y describe la actualización manual desde un clon. `scripts/install.sh` reconoce la copia de usuario por `~/.local/opt/trama/.trama-install`, escribe directamente en esa carpeta y registra el comando y la entrada de escritorio. El lanzador `trama` prepara dependencias y `panel/__main__.py` ejecuta la interfaz.

La barra de `panel/app.py` ya tiene una acción para actualizar la base Git y otra para Conexiones. El cambio activo `conexiones-remotas-tailscale` modifica «Adaptar las barras al espacio». El delta de este cambio añade una acción independiente y deja intacto ese requisito.

## Goals / Non-Goals

**Goals**

- Separar la consulta de metadatos de la instalación, con una sola decisión de actualización por instancia.
- Poder preparar y probar una entrega sin modificar el programa en ejecución, y recuperar la anterior si la nueva no arranca.

**Non-Goals**

- Actualizar clones, worktrees, agentes, ramas de proyectos o herramientas globales.
- Sondear periódicamente, imponer reinicios por inactividad o introducir un servicio permanente.

## Decisions

### Entrega y versión

Usar la versión de `pyproject.toml` para generar la etiqueta `vX.Y.Z`, el archivo `trama-X.Y.Z.tar.gz` y su suma SHA-256 publicada en la descripción de la release junto al nombre del archivo. Empaquetar desde una revisión limpia los recursos del panel, lanzador, instalador, archivos de escritorio, manifiestos y bloqueos de Python y npm. Excluir entornos, datos del usuario y archivos ajenos a la distribución. Una etiqueta Git por sí sola no acredita que el paquete esté listo para instalar.

Consultar por HTTPS el listado de releases de `WhitekongSoftwareOrg/TRAMA` sin credenciales ni datos del proyecto abierto. Recorrer las páginas necesarias dentro del plazo de consulta. Descartar respuestas incompletas si se agota el plazo. Validar la etiqueta estable, indicadores de publicación y presencia del archivo y su suma. Comparar numéricamente `(mayor, menor)` con la copia en ejecución y ordenar las candidatas por la terna completa. Así, desde `0.1.0` se puede saltar a `0.2.3`, pero desde `0.2.0` se ignora ese mismo parche. Usar solo la última publicación por fecha podría ocultar una versión válida.

### Inicio y barra superior

Activar la comprobación solo desde la ruta gestionada por el instalador y con su marcador presente. Programar un temporizador único de Textual tras la primera vista interactiva. Se proponen cinco segundos para separar la consulta del arranque y diez segundos de plazo total de consulta. Ejecutar la E/S fuera del bucle de interfaz, cancelar al salir y descartar resultados tardíos. Asociarla al sondeo Git multiplicaría las peticiones por proyecto.

Mantener en la instancia la versión ofrecida, la identidad del archivo y su suma. Mostrar el botón tras el espacio flexible de la barra y ajustar los rótulos según el ancho disponible en ambos idiomas. Reservar un símbolo propio y ayuda con el texto completo para la forma compacta. Reutilizar la traducción, el redimensionado y los eventos de Textual. La primera activación cambia el estado a «Actualizando…» e impide nuevas activaciones hasta terminar.

### Preparación y activación

El instalador mantendrá un lanzador estable en la ruta actual y versiones en directorios separados con una referencia local a la activa. Compartir con la actualización la preparación de una versión en su ruta definitiva, aún inactiva. La copia directa sobre el programa abierto podría dejar archivos de dos versiones mezclados.

Al pulsar, adquirir un bloqueo por instalación y volver a comprobar la versión activa para impedir retrocesos o escrituras concurrentes. Descargar solo el archivo seleccionado desde la distribución oficial por HTTPS. Verificar su suma antes de extraerlo en un directorio nuevo. Rechazar rutas externas, enlaces, archivos especiales y discrepancias de versión. Usar las operaciones locales del instalador para preparar las dependencias bloqueadas y probar la importación del panel y la CLI de OpenSpec. Ante un fallo, retirar solo la preparación fallida y devolver el control a la interfaz.

### Reinicio y recuperación

Guardar las pestañas y el índice activo con el mecanismo local `TRAMA_RESTORE` de `panel/workspace.py`. Solicitar la salida normal de Textual para liberar gráficos, SQLite y Conexiones e invalidar sus invitaciones. Mantener vivos los procesos tmux. El lanzador conservará el directorio de inicio y la terminal actual, evitando repetir la apertura gráfica de `--desktop`.

Tras el cierre, sustituir de forma atómica la referencia activa y supervisar el arranque hasta recibir una señal local de primera vista lista. Conservar la referencia anterior hasta la confirmación. Si el arranque falla o vence el plazo de confirmación, terminar el intento fallido antes de restaurar la referencia y abrir una sola vez la versión previa con el aviso de error. Un reemplazo directo del proceso sin supervisor impediría esa recuperación.

## Risks / Trade-offs

- **GitHub inaccesible o límite de peticiones** → Omitir la oferta hasta el próximo arranque y mantener disponible el método manual.
- **Paquete alterado** → Fijar la suma al detectar la versión y verificarla al descargar. La confianza en la publicación depende del acceso al repositorio oficial. La suma no aporta una firma independiente.
- **Espacio insuficiente o dos instancias abiertas** → Conservar la copia activa, serializar la activación y evitar eliminar versiones que sigan en uso, incluidas las carpetas de sesiones libres.
- **Cambio de formato de datos** → Verificar la compatibilidad con los datos anteriores antes de distribuir cada entrega. El arranque de prueba debe evitar migraciones irreversibles antes de confirmar la nueva versión.

## Migration Plan

1. Crear y publicar como primer hito la release estable `v0.1.0` de la base actual. Comprobar la instalación desde su paquete en una cuenta limpia.
2. Distribuir la primera versión con actualizador mediante el instalador manual. Reconocer la instalación anterior por su marcador y conservar las rutas públicas, los archivos ajenos y los datos de usuario. Documentar este único paso para las copias anteriores.
3. Probar el siguiente salto con dos entregas de ejemplo en un entorno aislado, incluido el retorno a la anterior. Si una publicación resulta defectuosa, retirarla de la oferta y documentar la reinstalación manual de la última entrega válida.
