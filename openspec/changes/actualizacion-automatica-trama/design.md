# Diseño de la actualización de Trama

## Context

Esta copia contiene un prototipo sobre `0.1.0`. La referencia local de `main` en la revisión es `v0.2.6` y su instalación aún copia los archivos directamente en `~/.local/opt/trama`. El salto inicial requiere el instalador manual. El prototipo se debe contrastar con el lanzador, el instalador y el ciclo de vida actuales antes de distribuirlo.

El navegador local ocupa el extremo derecho. El cambio activo `conexiones-remotas-tailscale` modifica «Adaptar las barras al espacio». El delta del actualizador deja intactos ambos contratos.

## Goals / Non-Goals

**Goals**

- Separar la consulta de metadatos de la instalación, con una sola decisión de actualización por instancia.
- Poder preparar y probar una entrega sin modificar el programa en ejecución, y recuperar la anterior si la nueva no arranca.

**Non-Goals**

- Actualizar clones, worktrees, agentes, ramas de proyectos o herramientas globales.
- Sondear periódicamente, imponer reinicios por inactividad o introducir un servicio permanente.

## Decisions

### Entrega y versión

Usar la versión de `pyproject.toml` para generar la etiqueta `vX.Y.Z`, el archivo `trama-X.Y.Z.tar.gz` y su suma SHA-256 publicada en la descripción de la release junto al nombre del archivo. Empaquetar desde una revisión limpia los recursos del panel, lanzador, instalador, archivos de escritorio, manifiestos y bloqueos de Python y npm. Contrastar el inventario con el instalador de la revisión de entrega, incluidos `panel/local.html`, `panel/local.js`, `panel/skills/{es,en}/trama/SKILL.md`, `.agents/skills/trama-schedule/SKILL.md` y los módulos de agentes, tareas y MCP. Probar desde la extracción sin acceso al clon para detectar archivos omitidos por las reglas de empaquetado. Excluir entornos, datos del usuario y archivos ajenos a la distribución. Una etiqueta Git por sí sola no acredita que el paquete esté listo para instalar.

Consultar por HTTPS el listado de releases de `WhitekongSoftwareOrg/TRAMA` sin credenciales ni datos del proyecto abierto. Recorrer las páginas necesarias dentro del plazo de consulta. Descartar respuestas incompletas si se agota el plazo. Validar la etiqueta estable, indicadores de publicación y presencia del archivo y su suma. Comparar numéricamente las tres partes de cada versión y elegir el máximo estrictamente superior. Ignorar el parche dejaría fuera cambios funcionales de la serie 0.2.x. El orden de publicación tampoco garantiza el máximo.

### Inicio y barra superior

Activar la comprobación solo desde la ruta gestionada por el instalador y con su marcador presente. Excluir los modos sin interfaz (`--version`, `agent`, `jobs`, `mcp`) antes de iniciar la supervisión gráfica para preservar sus salidas y protocolos. Programar un temporizador único de Textual tras la primera vista interactiva. Se proponen cinco segundos para separar la consulta del arranque y diez segundos de plazo total de consulta. Ejecutar la E/S fuera del bucle de interfaz, cancelar al salir y descartar resultados tardíos. Asociarla al sondeo Git multiplicaría las peticiones por proyecto.

Mantener en la instancia la versión ofrecida, la identidad del archivo y su suma. Mostrar el botón a la izquierda del icono del navegador y reservar espacio para ambos controles y ajustar los rótulos según el ancho disponible en ambos idiomas. Reservar un símbolo propio y ayuda con el texto completo para la forma compacta. Reutilizar la traducción, el redimensionado y los eventos de Textual. La primera activación cambia el estado a «Actualizando…» e impide nuevas activaciones hasta terminar.

### Preparación y activación

El instalador mantendrá un lanzador estable en la ruta actual y versiones en directorios separados con una referencia local a la activa. Compartir con la actualización la preparación de una versión en su ruta definitiva, aún inactiva. La copia directa sobre el programa abierto podría dejar archivos de dos versiones mezclados.

Al pulsar, adquirir un bloqueo por instalación y volver a comprobar la versión activa para impedir retrocesos o escrituras concurrentes. Descargar solo el archivo seleccionado desde la distribución oficial por HTTPS. Verificar su suma antes de extraerlo en un directorio nuevo. Rechazar rutas externas, enlaces, archivos especiales y discrepancias de versión. Usar las operaciones locales del instalador para preparar las dependencias bloqueadas y probar la importación del panel y la CLI de OpenSpec. Ante un fallo, retirar solo la preparación fallida y devolver el control a la interfaz.

### Reinicio y recuperación

Guardar al finalizar la preparación las pestañas, su selección, el modo de terminal y el índice activo con el mecanismo local `TRAMA_RESTORE` de `panel/workspace.py`. Solicitar la salida normal de Textual para liberar gráficos, SQLite, la vista web, los canales de agentes de esa instancia y Conexiones e invalidar sus invitaciones. Mantener vivos los procesos tmux y el planificador. Reconectar con las sesiones existentes por su identidad y respetar sus permisos. Volver a leer los borradores y las tareas persistentes. Dejar que el planificador reclame cada vencimiento una sola vez, incluso si dos instancias coinciden. Evitar relanzar agentes o reproducir trabajos al restaurar la interfaz. Recrear los servicios locales con la dirección efectiva de la instancia resultante. El lanzador conservará el directorio de inicio y la terminal actual, evitando repetir la apertura gráfica de `--desktop`.

Tras el cierre, sustituir de forma atómica la referencia activa y supervisar el arranque hasta recibir una señal local de primera vista lista. Conservar la referencia anterior hasta la confirmación. Si el arranque falla o vence el plazo de confirmación, terminar el intento fallido antes de restaurar la referencia y abrir una sola vez la versión previa con el aviso de error. Un reemplazo directo del proceso sin supervisor impediría esa recuperación.

## Risks / Trade-offs

- **GitHub inaccesible o límite de peticiones** → Omitir la oferta hasta el próximo arranque y mantener disponible el método manual.
- **Paquete alterado** → Fijar la suma al detectar la versión y verificarla al descargar. La confianza en la publicación depende del acceso al repositorio oficial. La suma no aporta una firma independiente.
- **Espacio insuficiente o dos instancias abiertas** → Conservar la copia activa, serializar la activación y evitar eliminar versiones que sigan en uso, incluidas las carpetas de sesiones libres.
- **Cambio de formato de datos** → Verificar la compatibilidad con los datos anteriores antes de distribuir cada entrega. Exigir formatos legibles por ambas versiones durante la transición y rechazar la activación si requiere una migración irreversible antes de la confirmación. Restaurar solo la referencia del programa, ya que reponer una copia antigua de la base perdería resultados concurrentes.

## Migration Plan

1. Preparar `0.3.0` con los recursos de la aplicación actual y verificar una instalación limpia y otra sobre `0.2.6` con su marcador. Conservar los accesos públicos, archivos ajenos y datos de usuario. Preparar la versión separada antes de sustituir el lanzador y mantener el acceso previo si falla la preparación.
2. Ensayar el salto de `0.3.0` a un paquete simulado `0.3.1` con éxito, fallo y falta de confirmación. Comprobar la continuidad de las sesiones y del planificador en los tres casos.
3. Tras verificar la entrega, distribuir el paquete con su suma y documentar el paso manual único para copias anteriores. Si la publicación resulta defectuosa, retirarla de la oferta y documentar la reinstalación manual de la última entrega válida.
