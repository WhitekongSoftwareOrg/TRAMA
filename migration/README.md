# Comprobación de la migración

En la revisión de paridad de Inicio (tarea 3.4), comprueba la rotación de paisajes cada diez segundos en terminal y en GPUI al activar explícitamente los paisajes. En GPUI observa la banda de Möbius durante dos ciclos y más de veinte segundos sin red, abre un proyecto y vuelve con F1. El escritorio añade búsqueda de sesiones en el panel y conserva el diálogo F3 independiente.

Desde la raíz, con OpenSpec en PATH, uv, Git y tmux disponibles, ejecuta

```sh
uv sync --frozen
mkdir -p target
.venv/bin/python -m migration.matrix > target/matrix.json
.venv/bin/python -m unittest migration.test_matrix
.venv/bin/python -m migration.reference > target/reference.json
```

La matriz lee 25 capacidades y 536 escenarios del catálogo vigente. `baseline.json` distingue los 492 escenarios anteriores de las 44 altas de la migración y conserva los textos modificados. Cada clave identifica contenido, idioma y vista. Se verifica la ventana GPUI en español e inglés, incluida la shell integrada y la web local, y se comprueba la CLI sin ventana. Ratatui queda disponible como opción heredada sin duplicar la matriz. Conserva el texto anterior junto al esperado tras los deltas de instalación. También incluye los recorridos del manual, los métodos de prueba y las entradas de automatización. Para cada caso registra el identificador de prueba en `test`, el resultado en `result` y la evidencia en `evidence`. Ejecuta `.venv/bin/python -m migration.matrix --check target/matrix.json` para detectar filas omitidas o sin acreditar. Solo se acepta el resultado `ok`. El inventario inicial queda pendiente.

La referencia ejecuta dos veces la versión Python con entornos independientes bajo la copia de trabajo. Cada proceso recibe exclusivamente las variables definidas por el ensayo. Se aíslan HOME, XDG_DATA_HOME, directorio temporal, servidor tmux y configuración Git. Los dos repositorios se inicializan sin commits. Los proveedores ficticios devuelven sus argumentos. Se normalizan las rutas y se compara el contenido de la guía sin el identificador aleatorio de la respuesta. El ensayo falla ante cualquier diferencia.

## Seguimiento de paridad

La aceptación funcional de la 1.0.19 permitió archivar la migración el 19 de diciembre de 2026. Queda por completar la comparación de escritorio y CLI en español e inglés, incluida la web y la shell integrada. Para acreditar paridad deben coincidir los recorridos y existir evidencia por fila, sin acciones ausentes ni diferencias sin resolver.

## Cambios de referencia

Las filas vigentes procedentes de `ocultar-archivados-en-cambios` comprueban que Todas conserva el historial, mientras Cambios y sus subpestañas excluyen los archivados incluso con búsqueda, mapa y cierre de la última propuesta. El manual anterior incluye archivados en Cambios. Conservamos ambas expectativas separadas hasta la integración.

Las filas vigentes procedentes de `conexiones-remotas-tailscale` requieren una ruta privada, invitaciones de un uso durante cinco minutos, aislamiento por instancia y ausencia de acceso remoto a datos y acciones. La desconexión invalida los códigos sin terminar tmux. Los dobles comprueban el protocolo y la interfaz. Las pruebas reales de tailnet siguen en el plan de ese cambio.

```sh
.venv/bin/python -m migration.reference test_connections test_trama.InterfaceTests.test_archives_excluded_from_all_change_filters test_trama.InterfaceTests.test_last_change_archived
```

## Compilar el núcleo

Se necesitan Rust con Cargo y el destino `wasm32-unknown-unknown` para el cliente web empaquetado (instálalo con `rustup target add wasm32-unknown-unknown`), un enlazador C, pkg-config y SQLite 3 con `sqlite3_serialize`. Para GPUI Kit 1.0.0 se ha probado Rust 1.100.1. La versión 1.97.1 falla al compilar las macros de GPUI. En Linux se necesitan XCB, xkbcommon, xkbcommon-x11, un entorno gráfico compatible y un controlador gráfico. La shell integrada usa el demonio nativo de sesiones PTY de Trama (sin depender de tmux). El lanzador instalado ejecuta directamente el binario Rust.

### Probar GPUI sin GTK ni VTE

GPUI es la interfaz predeterminada del workspace Rust. GTK se compila por separado para las pruebas de referencia.

Desde la raíz, con el toolchain de Rust indicado arriba, ejecuta

```sh
cargo build --workspace --locked
cargo test --workspace --locked
cp target/debug/trama target/debug/trama-gpui
XDG_DATA_HOME="$PWD/target/perfil-prueba" ./target/debug/trama-gpui --desktop
```

Usa un perfil situado fuera del repositorio que quieras desarrollar. Si abres esta misma copia del código de Trama, elige otro directorio de datos externo al repositorio para las pruebas. El binario busca OpenSpec en el PATH y, si falta, en las dependencias de la instalación. Una preparación fallida muestra el error en la especificación.

La copia conserva el ejecutable GPUI aunque después se compile la referencia. Para alternar con Ratatui usa el mismo perfil y cambia `--desktop` por `--terminal`. En GPUI usa **Ctrl+T** para buscar otra carpeta, **Ctrl+Mayús+O** para clonar y **F7** para explorar archivos. Si la propuesta tiene una copia de trabajo, **Alt+1** muestra la rama y **Alt+2** el proyecto dentro del explorador. **F5** abre la shell y **F2** vuelve al catálogo. Pulsa **F9** para ver los ajustes. Selecciona un campo con **↑ ↓**, cambia su valor con **← →** o los botones y escribe seis dígitos hexadecimales para personalizar el acento. **Ctrl+S** guarda, **Esc** cancela. La posición de la terminal se aplica en su siguiente apertura.

In GPUI use **Ctrl+T** to browse folders, **Ctrl+Shift+O** to clone, **F7** to browse files and **Alt+1 / Alt+2** to switch between the worktree and the project. **F5** opens the shell and **F2** returns to the catalog. Press **F9** for settings. Select with **↑ ↓**, change with **← →** or the buttons and type six hex digits for a custom accent. **Ctrl+S** saves and **Esc** cancels. The terminal layout applies on the next launch.

La barra de proyectos ocupa todo el ancho. **Conexiones** abre un diálogo sobre la vista actual. En **Actividad**, bajo la cabecera, usa **Nueva especificación** encima de Buscar, elige una rama base o filtra escribiendo en la búsqueda. La base se consulta cada minuto. El icono **↻** del lateral avanza esa base. El acento de **F9** identifica la selección y los colores del mapa indican el estado. **Nueva especificación** y **Resolver incidencia** usan el editor Markdown con adjuntos mediante **Ctrl+V** o **Ctrl+O**. **Actualizar Git** dentro de una especificación solo admite un avance directo seguro desde el remoto de su rama. Si aún no tiene rama, aparece deshabilitado. **F8** muestra el parche con decoraciones en el editor. El mapa se mantiene al pie de la lista. Selecciona una especificación para ver sus acciones sobre el documento y el progreso de cada tarea a la derecha.

Los documentos locales editables se abren en el editor. **Desarrollar** recupera una sesión existente o crea una. Mientras esté activa, puedes volver a su pestaña o usar **Retomar** si la cerraste. **+ Agente** inicia otra sesión con el agente de desarrollo configurado en **F9**. **Modificar** abre una pestaña de planificación. Arrastra una pestaña sobre otra de la misma barra para moverla. Usa **×**, el botón central o **Ctrl+W** para cerrar la vista. El clic derecho permite cerrar la pestaña, cerrar las demás de la barra conservando los borradores y abrir la carpeta del proyecto o del archivo. Cerrar una sesión libre termina su proceso.

En **Ctrl+N**, el destino «Proyecto actual» abre una pestaña interna que se mantiene al cambiar de especificación. «Carpeta de Trama» abre una pestaña global. Para ajustar el ancho de Actividad, Archivos o Sigue la trama, arrastra el borde interior del panel.

Drag tabs within either bar to reorder them. Middle-click, **×** or **Ctrl+W** closes the view. Right-click to close a tab, close other tabs in the same bar while keeping drafts or open the project or file folder. Closing a free session ends its process. **Ctrl+N** opens a project tab for Current project or a global tab for the Trama folder. **+ Agent** uses the development agent configured in **F9**. Drag the inner edge of Activity, Files or Follow the thread to resize it.

En **F7**, un clic o **Intro** abre el archivo. El editor admite texto UTF-8 de hasta 4 MiB. Usa **Ctrl+S** para guardar o **Esc** y **Ctrl+D** para descartar el borrador. El visor admite imágenes compatibles de hasta 32 megapíxeles. La reproducción de vídeo requiere FFmpeg con el protocolo `fd` y usa `ffplay` para el audio si está disponible. Pulsa **Espacio** para pausar o reanudar. **Alt+Intro** abre el archivo con la aplicación del sistema, que también se utiliza si el formato no es compatible.

The project bar spans the window above **Activity**. Use **F9** to change the selection accent. **Connections** opens a compact dialog. New specifications and issues use the Markdown editor. In **Activity**, select and update the base branch with **↻**, filter as you type or create a specification. The base is checked every minute. Update Git only fast-forwards the selected specification branch. Edit documents directly, use + Agent for another session and F8 for decorated diffs. Select a specification to see its actions and task progress. In **F7**, click a file or press **Enter** to open it. Use **Ctrl+S** to save UTF-8 text up to 4 MiB, or **Esc** then **Ctrl+D** to discard changes. Supported images open up to 32 megapixels. Video uses FFmpeg with the `fd` protocol and optional `ffplay` audio. Press **Space** to pause or resume. **Alt+Enter** and unsupported formats use the system application.

En las pruebas se usa `target/debug/trama` directamente. Ejecuta este bloque con la compilación GPUI anterior, Xvfb, xauth, xdotool, xclip, ImageMagick, FFmpeg, gio y Git disponibles.

```sh
export TRAMA_DESKTOP=gpui
xvfb-run -a .venv/bin/python -m unittest -v migration.test_startup.Startup.test_window migration.test_tabs.Tabs.test_notebook migration.test_tabs.Tabs.test_clone migration.gpui
xvfb-run -a .venv/bin/python -m migration.compare --ui > target/report-gpui.json
unset TRAMA_DESKTOP
.venv/bin/python -m migration.matrix --check target/report-gpui.json
```

El informe parcial acredita CLI y navegación en ambos idiomas. La comprobación de la matriz falla mientras queden casos sin cubrir. Las pruebas de compatibilidad de la interfaz de terminal se pueden ejecutar por separado.

## Comprobar la referencia temporal de GTK y VTE

El ejecutable de prueba está en `target/debug/trama`. Usa un perfil desechable para las pruebas. El arranque recupera tareas pendientes de ese perfil. El esquema anterior a las tablas de tareas se respalda en `trama-pre-jobs-*.db` con permisos 0600 antes de actualizarlo en una transacción exclusiva.

Para las pruebas gráficas se requieren Xvfb, xauth, xdotool, xclip y las bibliotecas GTK 4.10 o posterior y VTE GTK4. Ejecuta desde la raíz con SQLite que incluya `sqlite3_serialize` y la instalación de desarrollo descrita arriba.

```sh
cargo build --workspace --locked --no-default-features --features gtk-reference
cargo build --locked --example inspect
cargo test --workspace --locked --no-default-features --features gtk-reference
export TRAMA_DESKTOP=gtk
xvfb-run -a .venv/bin/python -m unittest discover -s migration -v
.venv/bin/python -m migration.reference test_jobs
.venv/bin/python -m migration.reference --rust-agent
unset TRAMA_DESKTOP
.venv/bin/python -m migration.compare > target/report.json
.venv/bin/python -m migration.matrix --check target/report.json
```

El informe compara versión, ayuda y consultas MCP en procesos independientes. El control de paridad devuelve un error mientras haya filas pendientes. Los ensayos de componentes no acreditan por sí mismos un recorrido completo en los dos idiomas. Las pruebas gráficas abren el binario por ruta y mediante la entrada de escritorio con PATH temporal. El lanzador instalado todavía corresponde al programa anterior.

## Abrir varias carpetas en Rust

Ejecuta `target/debug/trama --desktop` o `target/debug/trama --terminal` desde el directorio que quieras explorar. Para aislar los datos de la prueba, define `XDG_DATA_HOME` con una ruta absoluta de prueba antes de arrancar.

1. Pulsa **Ctrl+T** o **Ctrl+O**. En escritorio también puedes pulsar **+**. Escribe parte del nombre de una subcarpeta o pega una ruta. La búsqueda filtra un nivel cada vez y admite rutas relativas y `~/`.
2. Elige con **↑** y **↓**, entra con **→** y abre con **Intro**. Para subir un nivel usa **Alt+↑** en escritorio o **←** en terminal. **Esc** vuelve al proyecto anterior.
3. Repite con otro proyecto. Usa **Ctrl+Re Pág** y **Ctrl+Av Pág** para cambiar de pestaña. **Ctrl+W** cierra la activa. Volver a abrir la misma ruta recupera la pestaña existente.
4. **F1** muestra los proyectos recientes. Para clonar usa **Clonar URL** en escritorio o **C** desde Inicio en terminal. Comprueba el destino antes de pulsar **Intro**. Si ya existe, elige otra carpeta.
5. **F7** muestra los archivos del proyecto o su copia de trabajo y **F5** abre la terminal. **F10** sale de Trama.

## Accesos de GTK y Ratatui · GTK and Ratatui shortcuts

| Tecla / Key | Español | English |
| --- | --- | --- |
| F1 | Proyectos recientes | Recent projects |
| Ctrl+T, Ctrl+O | Buscar una carpeta | Find a folder |
| Ctrl+Re Pág / Ctrl+Av Pág | Pestaña anterior o siguiente | Previous or next tab |
| Ctrl+W | Cerrar la pestaña | Close tab |
| F2 | Volver al catálogo desde la shell | Return to the catalog from the shell |
| F5 | Mostrar u ocultar la terminal | Show or hide the terminal |
| F7 | Explorar archivos | Browse files |
| Ctrl+E | Editar el Markdown local | Edit local Markdown |
| Ctrl+S | Guardar el borrador | Save the draft |
| Esc | Cancelar o seguir editando si se pide confirmación | Cancel or keep editing at the confirmation prompt |
| Ctrl+D | Confirmar el descarte cuando se solicite | Confirm discard when prompted |
| Ctrl+Y | Copiar el Markdown original del documento | Copy the original Markdown |
| F9 | Ajustes | Settings |
| F10 | Salir de la vista principal | Exit from the main view |

En el catálogo de terminal, usa **Tab** para cambiar de filtro, **/** para buscar, **↑ ↓** para mover el cursor e **Intro** para abrir una fila. **← →** recorre documentos, **F6** amplía la lectura y **G** alterna el historial Git. En F9, cambia de campo con **Tab**, elige con **← →** y confirma con **Intro**. En escritorio, pulsa **Guardar** o **Ctrl+S**. **Esc** descarta la vista previa. Se puede escribir un color como `#60ADFF`. El tamaño admite de 6 a 48 puntos o la opción automática. El emulador externo controla su propia fuente. El modo de la shell se aplica en la siguiente apertura.

In the terminal catalog, use **Tab** to change filters, **/** to search, **↑ ↓** to move the cursor and **Enter** to open a row. **← →** switches documents, **F6** expands the reader and **G** toggles Git history. In F9, move between fields with **Tab**, choose with **← →** and confirm with **Enter**. In the desktop app, click **Save** or press **Ctrl+S**. **Esc** cancels the preview. Type a custom accent such as `#60ADFF`. Font size can be automatic or 6 to 48 points. An external terminal emulator controls its own font. The shell layout takes effect the next time you open it.

El catálogo vuelve a leer los archivos de la pestaña visible en segundo plano. Pulsa una celda del mapa para abrir la entrada correspondiente, incluso en otra página. En terminal usa la rueda sobre el mapa o **Alt+Re Pág / Alt+Av Pág** para desplazarte. Si cambia un archivo durante la edición, conserva el borrador con **Ctrl+A** y **Ctrl+C** antes de descartarlo.

The catalog checks the visible tab for file changes in the background. Click a map cell to open its entry, even on a different page. In the terminal, scroll over the map or press **Alt+Page Up / Alt+Page Down**. If the file changes while editing, copy your draft with **Ctrl+A** and **Ctrl+C** before discarding it.

Para incluir la comprobación de rutas, edición y reapertura de pestañas en ambos idiomas, ejecuta desde la raíz con las dependencias gráficas indicadas arriba.

```sh
xvfb-run -a .venv/bin/python -m migration.compare --ui > target/report.json
.venv/bin/python -m migration.matrix --check target/report.json
```

### Borrado y cierre / Deletion and completion

En el lector de escritorio usa la papelera o **Ctrl+Supr**. En la terminal pulsa **Supr**. **Intro** cancela de forma predeterminada. Para confirmar pulsa **Tab** y **Intro**. En un borrador local solo se elimina el registro. En un cambio activo se borra la carpeta completa, incluidos archivos sin seguimiento. En una capacidad vigente se elimina solo su `spec.md`.

En cambios con todas las tareas marcadas usa **Marcar como completada** o **Ctrl+K** en terminal. Hace falta `openspec` en `PATH`. Trama valida y ensaya la sincronización en una copia temporal antes de archivar el cambio seleccionado. Prueba el cierre y el borrado en un proyecto desechable.

In the desktop reader use the trash button or **Ctrl+Delete**. In the terminal press **Delete**. **Enter** cancels by default. Press **Tab** then **Enter** to confirm. For local drafts only the record is removed. For active changes the entire folder is deleted, including untracked files. For current capabilities only `spec.md` is removed.

When all tasks are checked use **Mark as completed** or **Ctrl+K** in the terminal. This requires `openspec` on `PATH`. Trama validates and rehearses synchronization in a temporary copy before archiving the selected change. Test completion and deletion in a disposable project.

### Catálogo e historial / Catalog and history

| Acción / Action | Escritorio / Desktop | Terminal |
|---|---|---|
| Todas, Cambios, Vigentes, Pendientes / All, Changes, Current, Pending | Alt+1…4 | Tab |
| Todos, Trabajando, Pendientes de subir, Por crear PR / All, Working, Pending push, Create PR | Ctrl+Alt+1…4 | 1…4 en Cambios / in Changes |
| Buscar / Search | Ctrl+F | / |
| Árbol Git / Git tree | — | G |
| Acceso de agentes / Agent access | Ctrl+G | Ctrl+G |
| Otra base / Next base | — | B |
| Leer base / Read base | — | V |
| Cambiar documento / Switch document | ← → | ← → |

«Cambios» excluye las propuestas archivadas. «Todas» las conserva. Al cambiar de subpestaña se mantiene el documento abierto aunque su fila deje de aparecer. La comparación del árbol se limita a la pestaña actual. No cambia la rama, el índice ni la base guardada del proyecto. El árbol Git solo se ofrece en terminal.

Al abrir el árbol o los filtros de publicación, Trama puede consultar las ramas y solicitudes del remoto `origin` de GitHub mediante `gh api` en modo lectura. La consulta se reutiliza durante 45 segundos. Si no puede comprobar la ausencia de solicitudes, la entrada queda fuera de «Por crear PR». Con un remoto local se comparan las referencias disponibles en disco. La actividad se obtiene de las sesiones activas asociadas al proyecto.

“Changes” excludes archived proposals. “All” retains them. Switching subfilters keeps the current document open even when its row disappears. The tree comparison is local to the tab and leaves the branch, index and saved project base unchanged. The Git tree is available only in the terminal.

Opening the tree or publication filters can query GitHub branches and pull requests for `origin` using read-only `gh api` calls. Results are reused for 45 seconds. “Create PR” requires verified absence of a pull request. For local remotes, Trama compares available refs on disk. Activity comes from active sessions linked to the project.

## Instalación y reversión

Desde la versión 1.0.0, `./trama` y `scripts/install.sh` usan Rust y GPUI. Desde el clon también se admite `./trama --rust --desktop`. Acepta también `--terminal`, `--version`, `agent`, `jobs` y `mcp`. Ejecuta Cargo con `--locked` y GPUI, instala OpenSpec en `target/openspec-cli` con `npm ci` y conserva el directorio desde donde se invocó. Requiere Cargo, la cadena de herramientas indicada arriba, Node y npm. Los diagnósticos de preparación van por stderr.

Para ensayar en un HOME temporal bajo el proyecto se necesitan además Xvfb, xdotool, rsvg-convert y desktop-file-utils. Usa rutas absolutas para Cargo, Node y sus cachés en el entorno de la prueba.

```sh
xvfb-run -a .venv/bin/python -m migration.install
TRAMA_CLEAN_TEST=1 xvfb-run -a .venv/bin/python -m migration.install
```

El segundo ensayo usa Bubblewrap y una cuenta de prueba con HOME vacío dentro de un espacio de nombres de Linux. Solo monta los ejecutables necesarios para el paquete. El controlador Python queda fuera. Comprueba el escritorio, la terminal, la autorización web, la versión, la guía del agente y MCP antes de restaurar el paquete anterior. Requiere que el sistema permita espacios de nombres de usuario.

Para una actualización voluntaria, cierra las ventanas de Trama, conserva una copia privada y coherente del perfil y de los cambios locales e invoca `scripts/install.sh --rust` en la cuenta de destino. El instalador prepara y verifica el binario, OpenSpec, escenas integradas, guías, iconos y entrada antes de cambiar el paquete en `~/.local/opt/trama`. El comando `~/.local/bin/trama` conserva la carpeta actual. La ventana se abre con `trama --desktop` o desde la entrada de escritorio. Node, Git y las bibliotecas de ejecución siguen siendo necesarios. La instalación no descarga clientes de agentes.

Para volver tras actualizar, cierra Trama Rust y ejecuta `scripts/install.sh --rollback-rust` desde el mismo clon. La operación requiere el paquete anterior en `~/.local/opt/trama.previous`. Conserva las copias anteriores adicionales en los directorios `trama.backup.*` anunciados durante la instalación. No restaura datos ni reinicia tmux. Antes de reactivar tareas comprueba las ejecuciones, las sesiones y los cambios de trabajo. Si el esquema del perfil es incompatible, guarda por separado lo escrito desde la copia de seguridad y concilia los cambios antes de restaurar datos. Una instalación nueva sin paquete previo no tiene reversión automática.

## Acciones en la vista previa / Preview actions

| Acción / Action | GPUI | Terminal |
| --- | --- | --- |
| Sesión independiente / Free session | Ctrl+N | Ctrl+N |
| Resolver incidencia / Resolve issue | Ctrl+I | I |
| Historial de agentes / Agent history | F3 | F3 |
| Cambiar cliente en el historial / Filter by client | F4 | F4 |
| Progreso y tareas / Progress and tasks | F4 | F4 |
| Propuesta nueva o modificación / New or modified proposal | N / M | N / M |
| Adjuntar, pegar, quitar último / Attach, paste, remove last | Ctrl+O / Ctrl+V / Ctrl+D | Ctrl+O / Ctrl+V / Ctrl+D |
| Enviar / Submit | Ctrl+S | Ctrl+S |
| Revisar, aislar, desarrollar / Review, isolate, develop | R / B / D | R / B / D |
| Ajustes Git / Git settings | F9, G | F9, G |
| Diferencias / Differences | F8 | F8 |
| Revisar subida o solicitud / Review push or pull request | U / P | U / P |
| Aviso prioritario, historial / Priority alert, history | F11 / Mayús+F11 | F11 / Shift+F11 |
| Servicios y filtros / Services and filters | F12, ← → | F12, ← → |
| Revisar parada, confirmar, cancelar / Review stop, confirm, cancel | Intro, Ctrl+S, Esc | Enter, Ctrl+S, Esc |
| Tareas programadas / Scheduled tasks | Alt+J | Alt+J |
| Programar desde Tareas / Schedule from Jobs | Ctrl+S | Ctrl+S |
| Conexiones privadas / Private connections | Alt+C | Alt+C |

F12 abre Servicios a la derecha en ventanas amplias. Arrastra el borde izquierdo para ajustar el ancho. Trama lo recuerda al volver a abrir la aplicación. En ventanas estrechas el panel ocupa toda la vista. Los filtros Desarrollo y Todos se aplican a Red y mantienen visibles los contenedores Docker. Antes de detener un proceso, comprueba los puertos afectados, incluidos los que oculta el filtro.

F12 opens Services on the right in wide windows. Drag the left edge to resize it. Trama remembers the width when you reopen the app. In narrow windows the panel fills the view. Development and All filter the Network list and keep Docker containers visible. Before stopping a process, check the affected ports, including those hidden by the filter.

El enlace del pie abre el navegador de esta instancia. Una visita manual requiere comprobar el identificador de ocho caracteres y permitir el acceso localmente. Esc lo deniega. La vista de navegador de GPUI permite navegar por carpetas, pestañas, documentos y terminal. Los diálogos todavía tienen una representación limitada. Las decisiones de control de agentes y emparejamiento se toman en la aplicación. La vista de Ratatui usa el búfer de la terminal. F10 cierra los canales locales y deja las sesiones activas disponibles. Cerrar explícitamente una pestaña libre termina solo esa conversación.

Tras reiniciar, pulsa Ctrl+G, elige una sesión con las flechas y pulsa Intro para renovar o revocar el vínculo. Esc vuelve a la vista anterior. El canal de `agent` verifica el proceso de origen y su fase. `agent actions` indica qué operaciones están disponibles. Algunas operaciones de la referencia siguen pendientes. Las revisiones requieren una decisión local para esa solicitud concreta. En Conexiones, G solicita una ruta privada de Tailscale Serve y genera un código temporal de un solo uso solo tras verificar la ruta. El cliente emparejado recibe únicamente confirmación de conexión. El servidor local y las sesiones funcionan sin Tailscale.

The footer link opens this instance in a browser. Manual access requires matching the eight-character identifier and granting access locally. Esc denies it. GPUI currently exposes folder, tab, document and terminal navigation with limited dialog support. Ratatui shares its terminal buffer. Agent reviews require a local decision. Use `agent actions` to check availability. In Connections, G requests a private Tailscale Serve route and a single-use invitation. Pairing only confirms connectivity. F10 closes this instance's channels and preserves active sessions. Explicitly closing a free tab ends that conversation.

## Límites de la vista previa

La validación de OpenSpec comprueba la estructura del cambio. La paridad exhaustiva se comprueba por separado con `migration.matrix --check`. Una fila sin evidencia bloquea la declaración de paridad. La suite de regresión de GPUI se ejecuta desde la raíz con el binario predeterminado recién compilado y Node disponible para comprobar el módulo WebAssembly servido por la aplicación.

```sh
cargo build --workspace --locked
cargo test --workspace --locked
cargo clippy --workspace --locked --all-targets -- -D warnings
xvfb-run -a -s '-screen 0 1280x820x24' env TRAMA_DESKTOP=gpui .venv/bin/python -m unittest -v migration.gpui $(find migration -name 'test_*.py' | sort | sed 's|/|.|g;s|\.py$||')
```

La comparación de la CLI sin vínculo verifica los esquemas, las respuestas JSON, los diagnósticos y los códigos de salida en los dos idiomas. Por sí sola no acredita la ejecución de las acciones con autorización. La prueba `migration.gpui.Projects.test_control` usa un proceso hijo simulado, dos ventanas, dos navegadores y un servidor tmux aislado para comprobar decisiones y revocación.

La matriz ejecuta el control de agentes en ambos idiomas con un repositorio local y registra la clonación, el cambio de paisaje, la edición de borradores y adjuntos, la creación de propuestas, el salto a una tarea, el filtro y ancho de Servicios, la revisión de paradas y la solicitud de salida. Si falla una ruta, conserva el error en las filas afectadas y continúa con las demás. El informe incompleto sigue bloqueando el archivo.

GPUI incluye controladores para las acciones del catálogo. La aplicación valida el vínculo, la fase y el destino antes de ejecutar una solicitud. Las acciones de ventana necesitan la pestaña activa y el campo, la sesión o el panel indicado. Un campo ausente o un identificador de otra terminal provoca un error. Las peticiones de subida y creación de una solicitud de integración mantienen una segunda revisión de Git antes de efectuar cambios. El estado de la petición sigue en `awaiting_user` mientras espera esa decisión.

La prueba de catálogo comprueba la disponibilidad declarada, las restricciones por fase y las acciones reservadas a la persona. Las pruebas de interacción cubren un subconjunto. Queda por comprobar cada combinación de campo, proveedor y destino, incluidas las acciones de publicación y resolución iniciadas por agentes.

La apertura y el cierre de secciones por agentes tienen cobertura parcial. El ensayo `migration.reference --rust-agent` ejecuta `test_agent_control.py` en una copia temporal de la referencia que invoca directamente el binario Rust. Esto comprueba el cliente contra el servidor anterior. La prueba de GPUI verifica el servidor Rust.

Una sesión libre vinculada puede pedir una parada con `services.request_stop`. El argumento `service` identifica una escucha como `127.0.0.1:3000 TCP` o un contenedor mediante `docker:` seguido de su identificador completo. La solicitud no se puede programar. La revisión local muestra el identificador de solicitud, el responsable y los puertos afectados. Solo la persona puede aceptar o cancelar. Trama vuelve a comprobar la identidad antes de actuar y verifica el resultado. `services.stop` sigue reservado al control local.
