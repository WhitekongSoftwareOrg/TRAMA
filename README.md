<p align="center">
  <img src="desktop/trama.svg" width="92" alt="Logotipo de Trama">
</p>

<h1 align="center">Trama</h1>

<p align="center">
  <strong>De una idea a una pull request, desde la terminal.</strong><br>
  Proyectos, especificaciones OpenSpec y agentes de IA en un mismo espacio de trabajo para Linux.
</p>

<p align="center">
  <a href="#instalación">Instalación</a> ·
  <a href="#flujo-de-trabajo">Flujo de trabajo</a> ·
  <a href="#primera-especificación">Primer cambio</a> ·
  <a href="#atajos">Atajos</a> ·
  <a href="docs/manual.md">Manual completo</a> ·
  <a href="openspec/README.md">OpenSpec de Trama</a>
</p>

**Trama 1.0.12** abre una ventana nativa de Linux con Rust y GPUI Kit. Tras instalarla, busca **Trama** en el menú de aplicaciones. El botón **Atajos** reúne las combinaciones de teclado. La [nota de versión](migration/1.0.12.md) explica cómo alternar entre sesiones libres y especificaciones. La comprobación de paridad sigue abierta.

![Trama con la propuesta de reserva de butacas, su rama Git y tres de cinco tareas completadas](docs/especificacion.png)

En **Lumbre**, un teatro ficticio, dos personas intentan reservar la misma butaca. ¿Qué debería ocurrir? En Trama puedes escribir la regla, pedir a un agente que la desarrolle y revisar el cambio en su propia rama. El [recorrido completo](#flujo-de-trabajo) sigue tres propuestas del mismo teatro hasta su integración. Mientras trabaja, puedes cambiar de proyecto. Si necesita una decisión, **F11** te devuelve a la conversación.

Las capturas proceden de la interfaz de Trama con proyectos de demostración, un repositorio Git temporal y datos simulados de sesiones y servicios.

## Qué puedes hacer

| Área | Funciones |
| --- | --- |
| Proyectos | Añadir carpetas, clonar por URL, abrir pestañas y recuperar sesiones recientes. |
| OpenSpec | Leer requisitos, propuestas, diseños y tareas. Importar especificaciones, crear cambios y documentar con Codex lo que ya existe. |
| Agentes | Elegir entre Codex, Claude Code, Pi, OpenCode y Google Antigravity. Desarrollar en paralelo, retomar conversaciones y abrir sesiones libres. |
| Seguimiento | Ver tareas, porcentaje y mapa de actividad. Recibir avisos de preguntas, fin de turno y archivado. |
| Git | Elegir rama de origen, aislar cambios en `worktrees`, consultar diferencias, subir ramas y abrir pull requests. |
| Entorno | Abrir una shell, explorar archivos, liberar puertos y detener contenedores Docker. |
| Interfaz | Usar teclado y ratón, redimensionar paneles, cambiar tema, acento, idioma, fuente y tamaño. |

## Instalación

### Requisitos

- **Linux**, Git con `worktree`. Para compilar desde el clon se necesitan Bash, Rust, Cargo, el destino `wasm32-unknown-unknown` y las [bibliotecas de desarrollo](migration/README.md#compilar-el-núcleo). Las sesiones persistentes se gestionan con el demonio PTY integrado de Trama (sin depender de `tmux`).
- **Node.js 22.20 o posterior** con npm. Trama instala su propia versión de OpenSpec con el archivo de bloqueo.
- Para trabajar con IA, instala y autentica al menos una CLI disponible en el `PATH`. En **F9** verás cuáles ha encontrado Trama. Puedes explorar documentos sin iniciar un agente.

| Agente | Ejecutable | Para qué se utiliza |
| --- | --- | --- |
| [Codex](https://github.com/openai/codex) | `codex` | Propuestas, desarrollo, sesiones libres y revisión inicial de proyectos. Requiere soporte para `--no-daemon`. |
| [Claude Code](https://github.com/anthropics/claude-code) | `claude` | Propuestas, desarrollo, sesiones libres e historial. |
| [Pi](https://pi.dev/) | `pi` | Propuestas, desarrollo, sesiones libres e historial. |
| [OpenCode](https://opencode.ai/) | `opencode` | Propuestas, desarrollo, sesiones libres e historial. |
| [Google Antigravity CLI](https://antigravity.google/docs/cli/reference/) | `agy` | Sesiones interactivas libres, planificación, desarrollo, incidencias e historial compatible. |

Google Antigravity es opcional. Comprueba con `command -v agy` que está en el PATH y abre `agy` para autenticarte y revisar sus avisos. **Programar tarea** puede abrir una conversación con él. Para ejecutar el Job elige explícitamente un agente admitido por Jobs si tienes Antigravity como predeterminado.

Desde **F3** puedes volver a una terminal viva. Una vez cerrada, Trama solo puede [reanudar la conversación](https://antigravity.google/docs/cli/commands/resume/) si conoce su ID exacto y directorio y el cliente conserva el hilo. La [línea de estado](https://antigravity.google/docs/cli/statusline/) permite obtener esos datos durante la sesión. Si ya tienes una línea personalizada, Trama la conserva y puede faltar el registro.

Los cinco agentes pueden ayudarte también con los conflictos de Git. Cada agente gestiona su cuenta, sus permisos y el coste de sus modelos. Trama utiliza las sesiones locales de esas herramientas.

**Acceso remoto opcional.** Puedes trabajar en local sin Tailscale. Para conectar un cliente Android o web desde otro dispositivo, [instala Tailscale](https://tailscale.com/download) en el ordenador Linux y en el dispositivo donde se ejecuta el cliente o navegador. Inicia sesión en ambos, comprueba con `tailscale status` y la lista de dispositivos que pertenecen a la misma red privada (tailnet) y mantén ambos conectados. Un equipo externo compartido no es suficiente.

En Linux necesitas el servicio del sistema `tailscaled`, la CLI y permisos de usuario para [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve) en primer plano. Pide al administrador que compruebe MagicDNS, HTTPS y las reglas de acceso TCP desde los clientes previstos a los puertos 8443–8452 del ordenador. Trama elige el primero libre de ese intervalo por instancia. Si hay una ruta pública de Funnel o no se puede verificar el acceso privado, la invitación no estará disponible.

### Permisos de los agentes

**F9 → Permisos totales por defecto** es opcional y viene desactivado. Al activarlo, el agente podría ejecutar comandos y modificar archivos fuera del proyecto sin confirmación. Úsalo solo en entornos aislados. Trama comprueba la interfaz del ejecutable antes de solicitar el modo en cada proceso nuevo, también al recuperar conversaciones.

| Cliente e interfaz de referencia | Inicio interactivo | Reanudación con proceso nuevo |
| --- | --- | --- |
| Codex 0.177.4 (`codex --help` y `codex resume --help`) | Sustituye `--sandbox workspace-write` por `--dangerously-bypass-approvals-and-sandbox`. Mantiene `--no-daemon` y `-C`. | Comprueba la opción en `resume` y conserva el ID. |
| [Claude Code 2.1, referencia de CLI](https://code.claude.com/docs/en/cli-reference) | `--dangerously-skip-permissions` solicita omitir las aprobaciones ordinarias. | La misma opción junto con `--resume ID`. |
| [OpenCode v1, interfaz interactiva](https://opencode.ai/v1/docs/cli/) | `--auto` autoriza lo que no esté denegado explícitamente. Se mantiene `--prompt` si hay mensaje. | `--auto --session ID`. El soporte exclusivo de `run` no basta. |
| Google Antigravity CLI | `--dangerously-skip-permissions` si la ayuda lo admite. El mensaje se entrega con `--prompt-interactive`. | La misma opción junto con `--conversation ID` si ambas están disponibles. |
| [Pi 1.10.0](https://pi.dev/) (`pi --help` y `docs/security.md` de la distribución) | Ya ejecuta herramientas con los permisos del proceso. No se añaden opciones ni se acepta la confianza del proyecto. | Conserva `--session archivo` con los mismos permisos nativos. |

Trama comprueba las opciones en la ayuda de la operación o, para Pi, la versión indicada. Si no puede verificarlas, avisa y usa el arranque habitual. Las políticas del cliente siguen vigentes. Si rechaza la solicitud, la terminal conserva el diagnóstico sin reintentar. **R** mantiene la revisión de solo lectura y **F5** abre la shell habitual.

### Control local desde los agentes

Desde una conversación compatible, usa `"$TRAMA_CLI" agent help` para leer la guía incluida con el clon y la instalación. También está en `$TRAMA_AGENT_GUIDE`. Consulta `context` y `actions` antes de enviar JSON por la entrada estándar. El [manual](docs/manual.md#control-local-desde-una-sesión-de-agente) muestra cómo elegir un documento, cerrar Archivos, guardar un tema y comprobar resultados.

**Ctrl+G** permite revisar, revocar o renovar los vínculos de esta instancia. Las solicitudes sensibles requieren tu decisión en la terminal. Las acciones de `trama agent schedule` solo se ejecutan mientras Trama siga abierta. Las tareas de **Alt+J** tienen su propio planificador en el servidor de sesiones local. Al salir con F10, las terminales supervivientes necesitan renovar el vínculo y se cancelan las acciones pendientes del vínculo. Este canal usa un socket Unix privado y es independiente de Tailscale. Si el cliente lo bloquea, conserva sus permisos actuales.

### Ejecutar desde el código fuente

```bash
git clone https://github.com/WhitekongSoftwareOrg/TRAMA.git
cd TRAMA
./trama
```

La primera ejecución compila el ejecutable Rust y prepara OpenSpec con npm. Para usar la interfaz de terminal, ejecuta `./trama --terminal`. Python y uv se utilizan en las pruebas de referencia.

### Instalar como aplicación de escritorio

El instalador necesita `rsvg-convert` y `desktop-file-utils`. Instala JetBrains Mono y Fontconfig para usar la tipografía prevista. La entrada de escritorio ejecuta el binario de Trama sin abrir una terminal.

```bash
# Desde el directorio TRAMA, sin sudo
./scripts/install.sh

```

Busca **Trama** en tu lanzador de aplicaciones. El instalador crea una copia independiente en `~/.local/opt/trama`, el comando `~/.local/bin/trama`, el archivo de escritorio y el icono. Para usar `trama` desde cualquier carpeta, incluye `~/.local/bin` en tu `PATH`.

Para actualizar la copia instalada, vuelve al clon original y ejecuta lo siguiente.

```bash
git pull --ff-only
./scripts/install.sh
```

Los datos y las copias de trabajo se guardan por separado. Cierra y abre Trama para usar la versión nueva. Comprueba la instalación con `trama --version`.

<details>
<summary>Dependencias opcionales por función</summary>

| Función | Herramientas |
| --- | --- |
| Pegar imágenes y archivos | `wl-clipboard` en Wayland o `xclip` en X11 |
| Abrir archivos en su aplicación | `xdg-open` |
| Consultar y liberar puertos | `ss` de iproute2. Para detener un proceso propio se necesita acceso a `/proc`, soporte de `pidfd` en Linux y permiso para enviar `SIGTERM`. |
| Consultar y detener contenedores | CLI opcional de Docker con acceso al motor. La parada requiere permisos de consulta (`context`, `info`, `ps`, `inspect`) y de `docker stop`. |
| Avisos del escritorio y sonido | `notify-send`, sonidos freedesktop y `pw-play` o `paplay` |
| Crear solicitudes por API | `gh` para GitHub.com o `glab` para GitLab.com, con sesión iniciada |
| Elegir fuente y tamaño en una ventana nueva | Foot en Wayland, Kitty, Ghostty o Alacritty |

</details>

## Primera especificación

![Inicio de Trama con las carpetas de Lumbre y el historial de los cuatro agentes](docs/inicio.png)

1. **Abre el proyecto.** Usa el selector de carpetas o el botón **Clonar**. La identidad Git se configura desde Ajustes.
2. **Elige la base.** Pulsa **⑂ Base** en la barra superior. En el ejemplo usamos `develop`. Trama comprueba cada minuto si hay commits nuevos. Pulsa **↻** junto al selector para actualizar la base por avance directo antes de crear propuestas. Las ramas que ya existen conservan su origen.
3. **Escribe la propuesta.** Pulsa **N**, describe el objetivo y envíalo con **Ctrl+S** o **Ctrl+Intro**. Puedes pegar texto o imágenes con **Ctrl+V** y adjuntar documentos con **Ctrl+O**. Trama prepara los archivos de OpenSpec que falten y pide al agente que se limite a planificar.
4. **Lee y ajusta.** Usa las pestañas de la especificación para editar Markdown y guarda con **Ctrl+S**.
5. **Desarrolla.** Pulsa **D** para iniciar directamente la implementación. La confianza en la carpeta y los permisos de las herramientas dependen de la CLI. El agente recibe instrucciones para probar, actualizar las tareas, validar y archivar el cambio.
6. **Revisa.** Abre **F8**, selecciona un archivo y comprueba el diff. **U** abre la revisión de subida. **P** prepara una pull request. Confirmar la publicación es una acción explícita.

> **Ejemplo de petición**
>
> Dos personas pueden elegir la butaca B12 a la vez. Solo la primera podrá bloquearla durante cinco minutos. Si cancela o vence el plazo, la siguiente podrá reservarla. Incluye escenarios para los tres casos.

### Si el proyecto ya existe

- **Con OpenSpec.** Selecciona la raíz o una carpeta dentro de `openspec/`. **Todas** reúne cambios activos, archivados y especificaciones vigentes. Trama puede consultar los documentos de `HEAD` en modo de solo lectura cuando falta la copia local.
- **Buscar especificaciones.** Haz clic en el campo bajo **Todas**, **Cambios**, **Vigentes** y **Pendientes** o pulsa **Mayús+Tab** desde la lista. Al escribir, Trama busca el texto literal en el nombre y en los documentos disponibles del filtro activo. Cada pestaña conserva su consulta al cambiar de filtro. Bórrala para recuperar el orden original.

  Por ejemplo, si la lista contiene `cobros`, `pago-movil`, `pedidos` y `validar-pago`, y los documentos de las tres primeras entradas mencionan «pago», al escribir `PAGO` verás primero `pago-movil` y `validar-pago` por nombre, seguidos de `cobros` y `pedidos` por contenido. Cada entrada aparece una sola vez.

- **Sin especificaciones vigentes.** Usa **R · Revisar con Codex**. La revisión de solo lectura busca comportamientos que ya estén implementados. Trama comprueba las evidencias y valida los documentos en una carpeta temporal antes de añadirlos. Revisa el resultado antes de publicarlo.

En **Pendientes** verás los cambios con estado **Pendiente**, incluso si aún no tienen plan. Por ejemplo, si `reservar-butacas` y `cancelar-reserva` tienen 0/3 tareas completadas y el agente ya trabaja en el segundo, solo aparece el primero. El segundo está **En curso** y puedes consultarlo en **Cambios**.

| Crear con referencias | Importar una base existente |
| --- | --- |
| [![Formulario con un plano y un PDF de ejemplo](docs/adjuntos.png)](docs/adjuntos.png) | [![Revisión de una carpeta sin especificaciones](docs/revision.png)](docs/revision.png) |

## Flujo de trabajo

[![Tres propuestas de Lumbre pasan a Claude Code, Codex y Pi. Tras contrastar los requisitos de OpenSpec, el equipo desarrolla en ramas aisladas, revisa el código, abre una PR y hace el merge en GitHub.](docs/flujo.png)](docs/flujo.svg)

### 1. Reparte las propuestas entre agentes

Elige `develop` en **⑂ Base**. Para reservar butacas, abre **F9**, elige Claude Code en **Agente para planificación (N y M)** y Codex en **Agente para desarrollo (D)**. Pulsa **Guardar** una vez. Con **N** escribe la propuesta y envíala con **Ctrl+S**. Vuelve con **F2** para leerla. Puedes ajustarla con **M** en Claude Code y, cuando esté lista, pulsar **D** para desarrollarla con Codex en la misma rama sin volver a F9.

Para probar las otras filas, cambia solo el agente de planificación antes de pulsar **N**. Cada sesión conserva su agente y sigue trabajando en segundo plano.

| Propuesta en Lumbre | Agente de planificación | Escenario que debe cubrir OpenSpec |
| --- | --- | --- |
| Reservar butacas | Claude Code | Dos personas eligen B12 al mismo tiempo. Solo una obtiene el bloqueo de cinco minutos. |
| Avisar de vacantes | Codex | Al liberarse B12, la primera persona de la lista tiene diez minutos para confirmar. |
| Validar entradas | Pi | Un lector acepta el QR de una entrada confirmada una sola vez. |

Cada agente prepara una propuesta y sus tareas en `openspec/changes/<cambio>/`. En el caso de las reservas, estos son los archivos que puedes leer con **F2**.

```text
openspec/changes/reservar-butacas/
├── proposal.md              Objetivo y alcance
├── design.md                Decisiones técnicas, si hacen falta
├── specs/reservas/spec.md   Requisitos y escenarios del cambio
└── tasks.md                 Tareas que alimentan el panel de progreso
```

### 2. Detecta reglas incompatibles

En Lumbre, el primer plan devuelve una butaca al público al vencer el bloqueo. El segundo se la reserva a la lista de espera. **¿Qué debe pasar si ambos se aplican a B12?**

Trama pide al agente que consulte los requisitos vigentes y los cambios relacionados disponibles en su copia, y que avise antes de sobrescribir una regla incompatible. Las ramas están aisladas, así que una propuesta reciente de otra rama puede quedar fuera de su vista. Compara los planes con **F2** y comparte la regla acordada con ambos agentes mediante **M**. La validación estricta de OpenSpec comprueba la estructura de los documentos. La decisión sobre el comportamiento corresponde al equipo.

> **Acuerdo para las dos propuestas**
>
> Si hay lista de espera, el asiento se ofrece en exclusiva durante diez minutos a la primera persona. Solo vuelve a la venta general cuando se agota la lista. El bloqueo de cinco minutos se aplica a la venta general.

### 3. Desarrolla en una rama aislada

Selecciona la propuesta y pulsa **D · Desarrollar**. Trama crea automáticamente una rama `spec/…` y un `worktree` al enviar una propuesta nueva. **D** reutiliza esa rama. Si importaste una especificación sin rama, **D** la crea antes de arrancar al agente. También puedes crearla previamente con **B**.

Con **F4** revisas el avance. Si el agente pide una decisión, **F11** te lleva a la pregunta. Al terminar las pruebas y la validación, el agente debe sincronizar los requisitos con `openspec/specs/` y archivar la propuesta. El cambio archivado aparece como **Hecha** en esa copia. La integración en `develop` todavía está pendiente.

En **Todas**, la lista y el mapa muestran primero las especificaciones en estado **Pendiente**. Después aparecen las que figuran como **Hecha** y tienen trabajo que aún falta integrar en la base elegida y subir a GitHub. Puede tratarse de una rama sin publicar, commits locales o archivos modificados que se pueden subir. El resto queda al final, incluidos los casos en que Git no puede confirmar ambas condiciones. Cada grupo conserva su orden anterior. **Cambios** y **Vigentes** mantienen su orden habitual.

Por ejemplo, si **Reservar butacas** y **Avisar de vacantes** ya están archivadas y ambas siguen fuera de `develop`, la primera aparece en el segundo grupo si tiene commits por subir. Si la segunda ya está sincronizada con GitHub, queda en el grupo general. Al subir la primera, la selección y el documento abierto siguen a la misma especificación.

### 4. Revisa y fusiona

1. **F8 · Rama completa.** Comprueba los archivos y el parche desde el inicio de la rama. Revisa también los requisitos y las pruebas. **Sin commit** acota la vista a los archivos pendientes.
2. **Prueba la copia correcta.** **F5** abre la raíz del proyecto. Ejecuta `git worktree list` y entra con `cd` en la ruta de la rama que revisas. En Lumbre, simula dos reservas simultáneas, deja expirar el bloqueo y comprueba que la lista tiene prioridad.
3. **P · Pull request.** Revisa los archivos, el título y la rama de destino. El destino sugerido puede ser la rama predeterminada del remoto. En el ejemplo, selecciona `develop`. Confirma **Subir y crear PR** o usa el formulario web disponible. Si Trama ya conoce una solicitud de esa rama en GitHub.com o GitLab.com, verás su enlace **PR #…** y se desactivará **P**. Con **U** puedes publicar solo la rama.
4. **Merge en GitHub.** Abre la solicitud, revisa las comprobaciones y consigue las aprobaciones requeridas. Selecciona **Merge pull request** y confirma con **Confirm merge** si el repositorio admite ese método. Consulta las [opciones de fusión de GitHub](https://docs.github.com/es/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request). Si otra propuesta cambió las mismas reglas, actualiza la rama y repite las pruebas antes de fusionar.

La lista de especificaciones distingue el estado de subida, la integración en `main` y la PR. **Sincronizada** indica que la rama coincide con su copia remota. **En main** indica que sus cambios ya están integrados.

En una PR abierta, pulsa **Comprobar conflictos**. Git simula la fusión y muestra los archivos afectados sin iniciar un agente ni modificar tu copia de trabajo. Si elegiste OpenCode en **F9 → Agente para conflictos de Git** y hay conflictos, verás **Abrir con OpenCode**. Solo al pulsarlo se abre la conversación en la copia de la propuesta. OpenCode recibe la comparación y la instrucción de esperar tus indicaciones antes de modificar o publicar.

## Resolver una incidencia

En la pestaña del proyecto, pulsa **Resolver incidencia** junto a **＋ Sesión libre**. En una ventana estrecha busca **Incidencia** o **!**. También puedes enfocar el botón con **Tab** y pulsar **Intro**. El formulario muestra el agente de **F9** y la raíz del proyecto, incluso si tienes seleccionada una propuesta con otra copia de trabajo.

1. Describe qué ocurrió y qué esperabas. **Intro** añade una línea. Usa **Ctrl+O** para adjuntar registros y **Ctrl+V** para pegar texto o capturas. Pulsa sobre un adjunto para retirarlo. Puedes enviar solo una captura.
2. Pulsa **Enviar a** junto al nombre del agente, **Ctrl+S** o **Ctrl+Intro**. **Esc** y **Cancelar** vuelven al proyecto sin enviar. Trama guarda las copias de los adjuntos fuera del repositorio y abre una pestaña independiente por informe. **F3** recupera la conversación activa.
3. Revisa el diagnóstico. El agente recibe el encargo de contrastar las evidencias con los requisitos, los cambios activos, la configuración, el código y las pruebas. Si falta OpenSpec, puede continuar con los datos disponibles. Debe explicar la causa probable, indicar qué información falta y proponer una corrección con pasos para verificarla. Se le pide esperar instrucciones antes de intervenir. Siguen vigentes los permisos de **F9**.

Puedes informar de un fallo sin seleccionar una especificación ni tener una PR. Usa **N** para crear una propuesta, **Ctrl+N** para elegir agente y carpeta en una sesión libre, y **Comprobar conflictos** para revisar la fusión de una PR en la copia de su propuesta.

### Filtrar Cambios por estado

Cada vez que entras en **Cambios**, **Todos** muestra los borradores y las propuestas activas. Las propuestas archivadas siguen disponibles en **Todas**, incluso si queda trabajo por subir. Elige un filtro con un clic o con **Tab** e **Intro**. La lista y el mapa se actualizan juntos y el documento sigue abierto aunque su fila desaparezca.

- **Trabajando** muestra los cambios con un agente activo. Si Claude Code está editando *Reservar butacas*, también verás esa rama en **Pendientes de subir**.
- **Pendientes de subir** incluye las ediciones locales y los commits que quedan por publicar. Una rama que solo está atrasada queda fuera.
- **Por crear PR** muestra ramas sincronizadas con trabajo pendiente de integrar cuando el proveedor confirma que no tienen solicitud asociada. Si *Avisar de vacantes* cumple esas condiciones y *Validar entradas* ya tiene una PR abierta, solo aparece la primera. Una solicitud cerrada sin fusionar tampoco cuenta como ausencia.

Si falla la consulta al proveedor, puedes seguir leyendo todos los cambios en **Todos**.

## Agentes en paralelo

Pulsa **＋ Sesión libre** o **Ctrl+N** para abrir una conversación independiente. En **Agente** puedes elegir entre los clientes instalados. Por ejemplo, deja **Codex** en **F9** para las especificaciones y elige **Pi** para las sesiones libres. La primera vez se propone el **Agente para sesiones libres** de F9. Si cambias ese ajuste en F9, la próxima sesión propondrá el nuevo agente. Tras abrir la sesión, Trama recuerda tu elección para las siguientes, incluso al cambiar de proyecto o reiniciar.

- Desde un proyecto o una de sus sesiones libres, confirma con un clic o con las flechas e **Intro** en **Proyecto actual** (la raíz del proyecto, incluso si la propuesta tiene su propia copia de trabajo) o **Carpeta de Trama** (la raíz de la instalación).
- Desde Inicio o una sesión libre global, revisa la ruta fija de la instalación y confirma con **Abrir** o **Intro**.
- **Tab** alterna entre el agente y la confirmación. **Esc** cancela sin cambiar la preferencia.

Al elegir una sesión libre o una incidencia del proyecto, se ocultan el panel y las pestañas de la especificación. Pulsa una entrada de **Actividad** para volver a abrirla, aunque sea la misma que estabas viendo. La sesión sigue abierta en su pestaña.

Cerrar una pestaña libre con **×**, clic central o **Ctrl+W** termina su proceso. **F3** permite recuperar la conversación si el agente guardó el historial. Salir con **F10** conserva las pestañas libres abiertas.

**F5** abre o retoma la shell del proyecto. En **F9 → Apertura de la terminal** elige **Vista central** (inicial) o **Panel inferior** para [consultar un documento o una conversación mientras ejecutas comandos](docs/manual.md#terminal-y-sesiones-libres). Cerrar la pestaña de un proyecto mantiene sus agentes en segundo plano. El servidor local de sesiones de Trama y la sesión del sistema deben seguir activos.

La **campana 🔔** del pie muestra el número de sesiones pendientes y se vuelve azul si hay preguntas. Haz clic o enfócala y pulsa **Intro** para buscar los avisos de esta ejecución, incluidos los ya atendidos. Elige una fila con las flechas e **Intro** o con un clic. **Esc** cierra el visor sin atender ningún aviso.

| Indicador | Qué está pasando |
| --- | --- |
| ⠋ Trabajando | El indicador de la lista y el botón **Retomar** se animan mientras el agente trabaja. |
| ? Responder | Hay una pregunta o una aprobación pendiente. Pulsa **F11** para ir directamente a esa sesión. Las preguntas tienen prioridad sobre los resultados. |
| ✓ Turno listo | El agente ha terminado de responder. Puede quedar trabajo en la especificación. |
| En revisión | Todas las tareas están marcadas y el cambio sigue sin archivar. |
| ✓ Hecha | El cambio está archivado en OpenSpec. |

**Borrar una entrada local.** Abre la entrada y pulsa **Borrar** en su detalle, con un clic o con **Intro** sobre el botón. Comprueba el nombre, la copia de trabajo y la ruta del diálogo. El destino depende de la entrada abierta, aunque el cursor de la lista esté en otra fila.

- En **Cambios → Todos**, los borradores sin sesión aparecen al final. Abre el **borrador** y pulsa **Borrar** para quitar su registro local de Trama. Se conservan la rama Git, la copia de trabajo y sus archivos. Si la sesión sigue abierta, ciérrala primero.
- En un **cambio activo**, se elimina toda la carpeta `openspec/changes/<cambio>/`, incluidos los deltas, los archivos ocultos y los archivos sin seguimiento en Git, aunque queden tareas pendientes.
- En **Vigentes**, solo se elimina `openspec/specs/<capacidad>/spec.md`. Se conservan los demás archivos, las capacidades hijas y los cambios que la mencionan.

**Cancelar** tiene el foco inicial. Pulsa **Esc** o elige **Cancelar** para salir sin borrar nada. Si confirmas con **Borrar**, Trama no puede deshacer la operación. Las demás copias, las ramas, las sesiones y el histórico se conservan.

**Cerrar un cambio importado.** Si sincronizas una propuesta con 3/3 tareas marcadas, en **Cambios** aparecerá **En revisión**. Abre su detalle en una copia editable y pulsa **Marcar como completada**. Trama vuelve a leer las tareas, valida el cambio y ensaya la sincronización. Si todo encaja, OpenSpec incorpora los requisitos a **Vigentes** y archiva la propuesta. Desaparece de **Cambios** y puedes consultarla en **Todas** como **Hecha**. No hace falta una rama propia ni una sesión de agente. Si hay un conflicto, corrige el delta y vuelve a intentarlo.

La detección de preguntas y actividad depende del texto visible en cada terminal. Los avisos de escritorio y sonido requieren las herramientas opcionales. El archivado se comprueba por separado y puede generar un sonido incluso después de salir de Trama.

**F3 Sesiones** busca en los historiales locales por título, agente, proyecto, ruta, especificación o identificador. Recupera la terminal activa si existe. Para una conversación guardada, intenta abrir su proyecto y su especificación. Si falta la asociación, abre una pestaña libre. La reanudación requiere el registro local y la CLI correspondiente.

![Búsqueda de conversaciones en Codex, Claude Code, Pi y OpenCode](docs/historial.png)

### Cómo retomar el trabajo

| Situación | Acción |
| --- | --- |
| Claude Code espera tu decisión mientras lees otra propuesta | Usa **F11**, responde y vuelve con **F2**. Las demás sesiones siguen abiertas. |
| Quieres pasar un requisito de reservas a la propuesta de lista de espera | Selecciona el fragmento y pulsa **Ctrl+C**. Abre el otro cambio, pulsa **M** y pégalo con **Ctrl+V** cuando el agente pregunte qué debe modificar. |
| Cierras Trama y quieres recuperar el hilo | Pulsa **F3** y busca `reservar-butacas`. Si la sesión sigue activa, recuperarás la misma terminal. |
| Necesitas probar una idea sin modificar una propuesta | Pulsa **Ctrl+N**, revisa el agente y confirma **Proyecto actual** o **Carpeta de Trama**. Desde Inicio o una sesión libre global, pulsa **Abrir** para usar la instalación. **Esc** cancela. |

## Git y revisión de código

Cada cambio tiene una rama `spec/<nombre>-<id>` o `spec/<id>` y su propio directorio de trabajo. Dos cambios pueden avanzar en paralelo sin cambiar la rama del proyecto original. Las sesiones de la misma especificación comparten la copia. Para una especificación importada, **B** crea la rama automáticamente.

![Visor de diferencias de Lumbre con la reserva temporal de una butaca](docs/diff.png)

- **Rama completa** compara con el commit de partida. **Sin commit** compara con el último commit de la rama. Sin rama propia, el visor muestra los cambios de todo el proyecto.
- En **Archivos**, selecciona **Rama** y pulsa el nombre de la rama al pie del árbol para sincronizar. Si quedan archivos por confirmar, revisa la subida antes de publicar. A la derecha tienes **Diferencias** y **PR**. Para sincronizar la base del proyecto, pulsa **↻** en la barra inferior.
- **Pull request** permite revisar destino, título y descripción. Trama reutiliza una solicitud abierta equivalente o crea una mediante la CLI del proveedor. En proveedores compatibles también ofrece el formulario web. La fusión queda a cargo del equipo.

Consulta el [flujo de publicación y las limitaciones de cada proveedor](docs/manual.md#crear-ramas-y-pull-requests).

## Archivos, servicios y aspecto

![Explorador de la rama y servicios de desarrollo de Lumbre](docs/servicios.png)

**F7** abre el árbol de archivos de la rama o del proyecto. Un clic despliega una carpeta o abre el archivo con su aplicación predeterminada. Arrastra los separadores para ajustar las columnas.

**F12** abre **Servicios**. El listado puede incluir recursos de otros proyectos. **Desarrollo** muestra los puertos TCP y UDP habituales y **Todos** incluye el resto. Ambos filtros mantienen visibles los contenedores activos.

1. Pulsa **Tab** hasta la fila y luego **Intro**, o haz clic en ella.
2. En **Liberar puerto**, comprueba la dirección, el protocolo, el nombre y el PID. Trama solicita el cierre del proceso completo con una sola señal `SIGTERM`. También pueden cerrarse otros puertos, incluidos los que oculta el filtro. Si Docker publica ese puerto local y se identifica un único contenedor, se propone detenerlo.
3. En **Detener contenedor**, revisa el nombre, el ID y los puertos publicados. Puedes elegir un contenedor sin puertos. Si está configurado para eliminarse al salir, Docker lo eliminará automáticamente.
4. **Cancelar** tiene el foco inicial. Pulsa **Esc** para volver a la fila o elige **Detener** para confirmar. **×** solo oculta el panel.

Trama usa tus permisos actuales. Si falta información para verificar el destino, la fila explica la limitación. Una vez solicitada la parada, Trama actualiza ambas listas y comprueba el resultado. Si el puerto sigue ocupado o no se pudo verificar la parada, pulsa **↻** para consultar de nuevo. Puedes liberar puertos locales independientes aunque Docker no esté disponible.

En **F9** puedes repetir un agente o elegir uno distinto para cada uso. **Guardar** aplica las cuatro elecciones a las conversaciones nuevas de todos tus proyectos. **Cancelar** y **Esc** descartan los cambios. Las conversaciones que retomes conservan su agente original.

| Ajuste | Cuándo se usa |
| --- | --- |
| Agente para sesiones libres | **＋ Sesión libre** o **Ctrl+N** |
| Agente para planificación (N y M) | Crear o modificar una propuesta |
| Agente para desarrollo (D) | Iniciar la implementación |
| Agente para conflictos de Git | **Abrir con…** tras detectar conflictos |

Si ya tenías un agente seleccionado y sigue instalado, los cuatro ajustes empiezan con esa elección. Después, cambiar uno deja los demás intactos. Al arrancar, cada elección sin una CLI disponible toma la primera instalada en este orden, Codex, Claude Code, Pi, OpenCode y Google Antigravity. Si no hay ninguna, los selectores quedan desactivados. Los permisos siguen siendo comunes.

**F9** también permite elegir entre 112 temas, cambiar el acento y seleccionar idioma, fuente y tamaño. El valor inicial es **GitHub Dark** con acento azul. El inicio rota entre 15 escenas locales. Usa `TRAMA_ART=text ./trama` para forzar el modo de texto.

<details>
<summary>Ver ajustes de apariencia y agente</summary>

![Configuración de tema, color, agente, idioma y tipografía](docs/ajustes.png)

</details>

## Abrir Trama en el navegador del mismo equipo

Al arrancar, cada instancia reserva su propia dirección en localhost. No necesitas Internet, Tailscale ni un código de Conexiones.

- Pulsa **↗** en la esquina superior derecha o enfoca el icono y pulsa **Intro**. Se abrirá el navegador predeterminado con tu selección actual. Si aparece **×**, la vista web no está disponible.
- Para entrar a mano, pasa el puntero por **↗** o dale foco. Escribe la dirección completa de **Abrir en el navegador** (`http://localhost:<puerto>/`) y pulsa **Solicitar acceso**. Compara la referencia con la de la terminal. Acepta con **Ctrl+Y** en la terminal solo si has iniciado la solicitud y coincide la referencia. **Esc** la rechaza. Si falla el lanzador, el aviso también muestra la dirección.
- Ambas vistas comparten teclado, foco y sesiones. La terminal fija el tamaño. Puedes recargar la pestaña o cerrarla y volver a abrirla con **↗**. Al salir de Trama con **F10**, las vistas se desconectan y los permisos caducan. Las sesiones que sigan activas se pueden recuperar al volver.

## Conexiones desde Android o la web

1. Prepara los dos dispositivos según los [requisitos de Tailscale](#requisitos). Necesitas un cliente compatible con el [protocolo T1](docs/conexiones.md). Trama no incluye esos clientes remotos. Si usas un navegador, abre el cliente desde una página HTTPS de confianza.
2. Mantén Trama abierta y pulsa **Conexiones** en la barra superior (**⇄** en ventanas estrechas) o **Alt+C**. Pulsa **Generar código**. Si aparece un error, revisa el requisito indicado y pulsa **Reintentar**.
3. Introduce el código completo en el cliente. El código ya contiene el destino. Comprueba que coinciden la **Instancia** y el identificador de conexión en ambos dispositivos. El panel indica el tipo de cliente que declara cada conexión. El canal solo confirma y mantiene la conexión, sin acceso a los archivos ni al terminal.
4. Genera un código por cliente. Cada código dura cinco minutos y se consume al conectar. Generar otro invalida el anterior y mantiene las conexiones activas. **Esc** cierra el diálogo. Si no quedan clientes ni invitaciones, se retira la ruta privada.

Si se desconecta un cliente, necesitará otro código. Si se pierde Tailscale o sales con **F10**, se cierran los canales y se anula la invitación. Al volver, genera un código nuevo. Las sesiones locales se pueden recuperar mientras siga activo su servidor local de sesiones.

## Atajos

En el escritorio, consulta **Atajos** en la esquina inferior derecha. La referencia de la interfaz anterior puede diferir en función del contexto.

| Tecla | Acción | Tecla | Acción |
| --- | --- | --- | --- |
| F1 | Proyectos | F2 | Volver a leer la especificación o abrir la lista |
| F3 | Buscar sesiones | F4 | Progreso y tareas |
| F5 | Abrir la terminal del proyecto u ocultar el panel inferior enfocado | F6 | Ampliar o restaurar el panel central |
| F7 | Archivos | F8 | Diferencias Git |
| F9 | Ajustes y Git | F10 | Salir y conservar las sesiones |
| F11 | Abrir el aviso pendiente | F12 | Puertos y Docker |
| Ctrl+T / Ctrl+W | Abrir o cerrar pestaña | Ctrl+N | Nueva sesión libre |
| Ctrl+Re Pág / Av Pág | Cambiar pestaña | Esc | Volver o cerrar un diálogo |
| A / C / S | Añadir carpeta, clonar o ver sesiones recientes | R | Revisar el proyecto con Codex |
| N / M / D | Crear, modificar o desarrollar | B / U / P | Crear rama, subir o abrir PR |

Para [pegar una captura en la terminal de un agente](docs/manual.md#pegar-contenido-y-adjuntar-archivos), pulsa **Ctrl+V**. Trama pega la ruta de una copia temporal que Codex reconoce como imagen.

Para [copiar y pegar](docs/manual.md#copiar-y-pegar-texto) usa **Ctrl+C** con texto seleccionado y **Ctrl+V**. Sin selección, **Ctrl+C** interrumpe el proceso de la terminal.

Las letras se aplican en su vista correspondiente. Cuando escribes dentro de un agente, el texto se envía a su terminal.

## Trama en OpenSpec

Abre este mismo clon en Trama. El filtro **Vigentes** muestra el comportamiento esperado de cada capacidad. En **Todas** puedes leer las propuestas archivadas con sus tareas completadas. El [índice de especificaciones](openspec/README.md) enlaza cada capacidad con su implementación, sus pruebas y el cambio archivado.

Para preparar este catálogo usamos el módulo de ramas de Trama y comprobamos el resultado en su propia interfaz. El registro inicial documenta retrospectivamente **20 capacidades y 78 escenarios**, con **141 tareas y comprobaciones marcadas como hechas**. Para los cambios siguientes, parte de los requisitos vigentes y registra solo las diferencias de comportamiento en la nueva propuesta.

**Documentación oficial de OpenSpec** · [Primeros pasos](https://github.com/Fission-AI/OpenSpec/blob/main/docs/getting-started.md) · [Conceptos y ciclo de vida](https://github.com/Fission-AI/OpenSpec/blob/main/docs/concepts.md) · [Índice de documentación](https://github.com/Fission-AI/OpenSpec/tree/main/docs)

## Tecnologías y arquitectura

| Capa | Tecnologías | Código |
| --- | --- | --- |
| Interfaz | Python, Textual 8.2.8, Rich y estilos TCSS | [Aplicación](panel/app.py) · [Pestañas](panel/workspace.py) |
| Documentos | OpenSpec CLI 2.4.1, Markdown, Node.js y npm | [Lectura y prompts](panel/specs.py) · [Revisión inicial](panel/baseline.py) |
| Ejecución | tmux, subprocess, asyncio y SQLite | [Sesiones](panel/agents.py) · [Actividad](panel/activity.py) · [Historial](panel/history.py) |
| Control de versiones | Git CLI, worktrees y adaptadores de proveedores | [Ramas](panel/repository.py) · [Diff](panel/diffs.py) · [PR](panel/pulls.py) |
| Gráficos | Pillow, Unicode braille, SIXEL y protocolo gráfico de Kitty | [Fondos](panel/scenery.py) · [Renderizado](panel/dot_art.py) |
| Distribución | Bash, uv, npm, SVG y Desktop Entry | [Arranque](trama) · [Instalador](scripts/install.sh) |

## Datos locales y permisos

- Trama guarda preferencias, asociaciones de sesiones, adjuntos y copias de trabajo en `$XDG_DATA_HOME/trama` o `~/.local/share/trama`. Conserva los cambios de esas copias antes de borrar datos o mover el repositorio.
- El historial consulta los registros de los agentes del usuario. Los agentes reciben los documentos y adjuntos que les envíes. Comprueba sus permisos y revisa el diff antes de publicar.
- Las credenciales de Git, las de la API de GitHub o GitLab y las del agente se configuran por separado. Evita incluir tokens en la URL de clonación.
- Si no aparece un agente, comprueba su ejecutable y su autenticación desde una shell. Si falta un puerto, activa **Todos**. Si no se ven imágenes del fondo, consulta los [modos de renderizado](docs/manual.md#fondos-del-selector-de-proyectos).

## Desarrollo y pruebas

```bash
uv sync --frozen
npm ci --ignore-scripts --no-audit --no-fund
.venv/bin/python -m unittest discover -s tests -v
TRAMA_TEST_TMUX=1 .venv/bin/python -m unittest discover -s tests -v
node_modules/.bin/openspec validate --all --strict
node_modules/.bin/openspec validate --archived --strict
```

La segunda ejecución de las pruebas añade sesiones temporales de tmux y agentes simulados. Las pruebas Git usan repositorios locales. Para contribuir, revisa [las capacidades vigentes](openspec/specs), describe el escenario que cambia, añade pruebas y registra el resultado en OpenSpec. En una pull request incluye cómo reproducir el cambio y una captura si modifica la interfaz.

## Créditos

El [diagrama en formato vectorial](docs/flujo.svg) usa los iconos de [Claude](https://lobehub.com/icons/claude) y [Codex](https://lobehub.com/icons/codex) de LobeHub ([licencia MIT](docs/LICENSE-lobe-icons)) y el [logotipo de Pi](https://pi.dev/).

Los paisajes se incluyen desde [bas3line/ascii](https://github.com/bas3line/ascii) bajo su [licencia MIT](panel/scenes/LICENSE). Las paletas proceden de [Terminal Colors](https://terminalcolors.com/). Trama utiliza [OpenSpec](https://github.com/Fission-AI/OpenSpec) para organizar los requisitos y el ciclo de los cambios.

## Programar tareas locales

Abre **Alt+J** y elige **Programar tarea** para conversar con el agente de F9. También puedes registrar el mismo encargo por una de estas tres vías. Usa una sola por encargo.

- **Skill**. Indica al agente que lea [trama-schedule](.agents/skills/trama-schedule/SKILL.md) en el clon o en `~/.local/opt/trama/.agents/skills/trama-schedule/SKILL.md` tras instalar. Por ejemplo, «Programa Revisar pruebas en esta carpeta el 1 de enero de 2030 a las 10:00 UTC».
- **CLI**. Ejecuta desde la carpeta de destino con `trama` en PATH (o usa la ruta absoluta al lanzador del clon).
- **MCP**. Configura un servidor local de tipo stdio con el comando `trama` y el argumento `mcp`. Invoca `schedule_job` con el mismo objeto JSON que recibe la CLI, usando una ruta absoluta en `directory`.

```bash
python3 -c 'import json, os; print(json.dumps(dict(name="Revisar pruebas", instructions="Revisa las pruebas", directory=os.getcwd(), mode="once", start="2030-01-01T10:00:00Z")))' | trama jobs create
```

Elige una fecha futura con zona explícita. Para repetir cada 15 minutos cambia `mode` a `periodic` y añade `"interval_seconds": 900`. El campo opcional `agent` admite `codex`, `claude`, `pi` y `opencode`. Si lo omites se guarda el agente de F9. La respuesta incluye `id`, `mode` y `next_run` en UTC o un `error`. Consulta el [manual](docs/manual.md#tareas-programadas-con-el-panel-cerrado) antes de cerrar el panel.
