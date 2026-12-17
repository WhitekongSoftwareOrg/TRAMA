"""Trama interface copy. Project documents and terminal output are never translated."""
EN = {
    "Copiar":"Copy", "Copiar vista":"Copy screen", "Texto copiado":"Text copied",
    "F2 Volver a leer la especificación":"F2 Back to specification",
    "F2 Leer especificación":"F2 Read specification", "F2 Leer spec":"F2 Read spec",
    "Responder":"Reply", "Ver resultado":"View result", "Trabajando":"Working",
    "Turno terminado":"Turn finished", "Turno listo":"Turn done",
    "F3 Sesiones":"F3 Sessions", "Historial de sesiones":"Session history",
    "Buscar por título, agente, proyecto o especificación…":"Search title, agent, project or specification…",
    "Sin coincidencias":"No matching sessions", "Desarrollo":"Development",
    "Sin puertos de desarrollo. Pulsa Todos para ver el resto.":"No development ports. Choose All to see the rest.",
    "↑ ↓ Elegir   Intro Abrir   Esc Cerrar":"↑ ↓ Choose   Enter Open   Esc Close",
    "Ctrl+N Nueva sesión":"Ctrl+N New session",
    "Cerrada":"Closed", "Terminada":"Finished", "Respuesta":"Reply needed",
    "Espera respuesta":"Needs input", "Desarrollo terminado":"Development finished",
    "Adjuntar archivo":"Attach file", "Adjuntar":"Attach", "Pegar":"Paste",
    "Elige un archivo o escribe su ruta y pulsa Intro.":"Choose a file or enter its path and press Enter.",
    "Ctrl+V pegar · Ctrl+O adjuntar · Ctrl+S enviar":"Ctrl+V paste · Ctrl+O attach · Ctrl+S send",
    "Pulsa para quitar el archivo":"Click to remove the file",
    "No se pudo pegar. Para texto prueba Ctrl+Mayús+V.":"Paste failed. For text try Ctrl+Shift+V.",
    "Rama base":"Base branch", "Buscar rama…":"Search branches…",
    "Seguir HEAD":"Follow HEAD", "Remota":"Remote",
    "Solo se aplicará a las ramas nuevas de este proyecto.":"Applies only to new branches in this project.",
    "Intro para elegir · Esc para cancelar":"Enter to choose · Esc to cancel",
    "Rama base no válida.":"Invalid base branch.",
    "La rama base ya no existe. Selecciona otra en la barra superior.":
        "The base branch no longer exists. Choose another in the top bar.",
    "Tamaño de letra":"Font size", "Predeterminado":"Default", "Del terminal":"Terminal default",
    "Automática":"Automatic",
    "Revisar con Codex":"Review with Codex", "Retomar revisión":"Resume review",
    "Revisión inicial":"Initial review", "R Revisar   N Crear":"R Review   N New",
    "Sin especificaciones vigentes":"No current specifications",
    "Especificaciones vigentes creadas.":"Current specifications created.",
    "No se crearon especificaciones.":"No specifications were created.",
    "Codex documentará solo las funciones ya implementadas. El código se mantiene intacto.":
        "Codex will document only implemented features and leave the code untouched.",
    "Instala Codex para generar las especificaciones del código existente.":
        "Install Codex to generate specifications from the existing code.",
    "Color de acento":"Accent color", "Personalizado":"Custom", "Azul":"Blue", "Cian":"Cyan",
    "Violeta":"Violet", "Rosa":"Pink", "Rojo":"Red", "Naranja":"Orange",
    "Amarillo":"Yellow", "Verde":"Green", "Menta":"Mint",
    "Buscando sesiones…":"Finding sessions…",
    "Sesiones":"Sessions", "Sesiones recientes":"Recent sessions", "Sin sesiones recientes":"No recent sessions",
    "Abierta":"Open", "Reanudar":"Resume", "Todos":"All",
    "La sesión ya no está disponible.":"This session is no longer available.",
    "A Carpeta  C Clonar  S Recientes":"A Folder  C Clone  S Recent",
    "Archivos pendientes":"Pending files",
    "Subir":"Push", "Crear rama":"Create branch", "Rama creada":"Branch created",
    "Configura un remoto de Git.":"Configure a Git remote.",
    "Primero crea la rama con B.":"Create a branch with B first.",
    "El remoto no tiene un proveedor de pull requests compatible.":"This remote does not have a supported pull request provider.",
    "Comprueba los permisos del repositorio y la sesión de la CLI.":"Check repository permissions and CLI authentication.",
    "Respuesta inesperada del proveedor.":"Unexpected provider response.",
    "Ya existe una solicitud abierta.":"An open request already exists.", "Solicitud creada.":"Request created.",
    "Elige otra rama de destino.":"Choose a different target branch.",
    "La rama de destino no existe en el remoto.":"The target branch does not exist on the remote.",
    "No hay commits ni cambios para enviar a esa rama.":"There are no commits or changes to send to this branch.",
    "Rama de destino":"Target branch", "Título":"Title",
    "Completa la solicitud en el formulario web tras subir la rama.":"Complete the request in the web form after pushing.",
    "Subir y crear PR":"Push and create PR", "Subir y ver enlace":"Push and get link",
    "Indica el título y la rama de destino.":"Enter a title and target branch.",
    "Rama subida. Completa la solicitud en el navegador.":"Branch pushed. Finish the request in your browser.",
    "Abrir formulario web":"Open web form",
    "＋ Sesión libre":"＋ Free session", "Sesión libre":"Free session", "F12 Servicios":"F12 Services",
    "SERVICIOS":"SERVICES", "Puertos locales":"Local ports", "Sin puertos en escucha":"No listening ports",
    "No se pudieron leer los puertos con ss.":"Could not read local ports with ss.",
    "Docker no disponible. Revisa el servicio y los permisos.":"Docker unavailable. Check the service and permissions.",
    "Docker no instalado":"Docker not installed", "Sin contenedores activos":"No running containers",
    "Abre un proyecto para configurar Git.":"Open a project to configure Git.",
    "Carpeta":"Folder", "⑂ Clonar":"⑂ Clone", "＋ Carpeta":"＋ Folder",
    "Clonar repositorio":"Clone repository", "⑂ Clonar URL":"⑂ Clone URL", "Guardar en":"Save in",
    "Clonar y abrir":"Clone and open", "Clonando…":"Cloning…",
    "Pega la URL con Ctrl+V y pulsa Intro para clonar.":"Paste the Git URL with Ctrl+V and press Enter to clone.",
    "Introduce una URL Git válida por HTTPS, SSH o git.":"Enter a valid HTTPS, SSH or git URL.",
    "El destino ya existe. Elige otra carpeta o abre la copia local.":"Destination exists. Choose a different folder or open the local copy.",
    "No se pudo clonar. Comprueba la URL, la conexión y tus credenciales de Git.":"Clone failed. Check the URL, connection and Git credentials.",
    "Abre una carpeta o clona un repositorio de Git.":"Open a folder or clone a Git repository.",
    "A Carpeta   C Clonar   Intro Abrir":"A Folder   C Clone   Enter Open",
    "No se pudo abrir la sesión":"Could not open session",
    "No instalado":"Not installed",
    "N Crear  M Editar  D Desarrollar":"N New  M Edit  D Develop",
    "Subiendo":"Pushing", "Archivos para el nuevo commit":"Files for the new commit",
    "nombre@ejemplo.com":"name@example.com",
    "⚠ Falló la subida. Revisa los permisos y el estado del remoto · F9":"⚠ Push failed. Check permissions and remote status · F9",
    "Configura primero tu nombre y correo de Git.":"Set your Git name and email first.",
    "El proyecto ya tiene un remoto.":"The project already has a remote.",
    "Usa una URL de Git o una ruta local válida.":"Enter a Git URL or valid local path.",
    "Configura las credenciales fuera de la URL.":"Configure credentials outside the URL.",
    "No se encuentra la copia de trabajo de esta rama.":"Worktree not found for this branch.",
    "Resuelve los conflictos de Git antes de subir.":"Resolve Git conflicts before pushing.",
    "Instala Git para trabajar con ramas.":"Install Git to work with branches.",
    "Proyectos":"Projects", "F1 Proyectos":"F1 Projects", "F10 Salir":"F10 Quit", "Agentes":"Agents",
    "＋ Añadir carpeta":"＋ Add folder", "Tu primer proyecto":"Your first project",
    "Selecciona una carpeta para empezar con OpenSpec.":"Select a folder to start with OpenSpec.",
    "Elegir carpeta  →":"Choose folder  →",
    "Las sesiones siguen abiertas al salir de Trama.":"Agent sessions keep running when you leave Trama.",
    "ESPECIFICACIONES":"SPECIFICATIONS", "＋ Nueva especificación":"＋ New specification",
    "Todas":"All", "Cambios":"Changes", "Vigentes":"Current", "↑ Subir":"↑ Push",
    "Modificar":"Edit", "Desarrollar":"Develop", "Retomar":"Resume", "Crear una especificación":"Create a specification",
    "Cerrar":"Close", "ACTIVIDAD":"ACTIVITY", "PROGRESO":"PROGRESS", "F2 Especificaciones":"F2 Specifications",
    "F4 Progreso":"F4 Progress", "F7 Archivos":"F7 Files", "ARCHIVOS":"FILES", "F9 Ajustes":"F9 Settings",
    "Configuración":"Settings", "Tema":"Theme", "Agente para sesiones nuevas":"Agent for new sessions",
    "Ninguno instalado":"None installed", "Idioma":"Language", "Fuente monoespaciada":"Monospace font",
    "Usar la del terminal":"Terminal default", "Cambiar la fuente abre Trama en otra ventana de terminal.":"Changing the font opens Trama in a new terminal window.",
    "Cancelar":"Cancel", "Guardar":"Save", "Fuente aplicada en una ventana nueva.":"Font applied in a new window.",
    "Fuente guardada. Se necesita un terminal compatible.":"Font saved. A supported terminal is required.",
    "Proyecto":"Project", "Rama":"Branch", "No se pudo abrir el archivo.":"Could not open the file.",
    "Carpeta no disponible":"Folder unavailable", "＋ Nueva  N":"＋ New  N", "Todo":"All",
    "Plan":"Plans", "Base":"Spec", "Proy.":"Proj.", "Des.":"Dev", "ARCH.":"FILES",
    "A Añadir   ↑↓ Elegir   Intro Abrir":"A Add   ↑↓ Select   Enter Open", "F6 Ampliar":"F6 Expand",
    "N Crear   M Modificar   D Desarrollar":"N New   M Edit   D Develop", "Git · Solo lectura":"Git · Read only",
    "Esc Volver":"Esc Back", "Solo lectura":"Read only", "sin copia local":"no checkout",
    "Repositorio sin copia de trabajo":"Repository without checkout", "Sin especificaciones":"No specifications",
    "Abre una copia de trabajo con los archivos del proyecto para usar el agente.":"Open a working copy with project files to use the agent.",
    "Describe tu idea y el agente preparará la propuesta y sus tareas.":"Describe your idea and the agent will prepare a proposal and tasks.",
    "Sin especificaciones vigentes.":"No current specifications.", "Aún no hay cambios.":"No changes yet.",
    "Pendiente":"Pending", "En curso":"In progress", "Curso":"Active", "Revisión":"Review", "En revisión":"In review",
    "Hecha":"Done", "Vigente":"Current", "TAREAS":"TASKS", "Sin selección":"Nothing selected",
    "Esperando especificación…":"Waiting for a specification…", "Sin tareas definidas.":"No tasks defined.",
    "Tareas no disponibles en el clon local.":"Tasks unavailable in local clone.",
    "Sin rama propia":"No branch yet", "Rama local":"Local branch", "Solo local":"Local only", "Modificada · local":"Changed · local",
    "Sin publicar":"Unpublished", "Sin comprobar":"Unchecked", "Modificada":"Modified", "Sincronizada":"Synced",
    "Remoto distinto":"Remote differs", "⚠ Revisar rama":"⚠ Check branch", "Propuesta":"Proposal", "Diseño":"Design",
    "Tareas":"Tasks", "Especificación":"Specification", "Nueva especificación":"New specification", "Crear":"Create",
    "No hay sesiones abiertas.":"No open sessions.", "La sesión ha terminado.":"Session ended.",
    "Añadir proyecto":"Add project", "Abre una carpeta o escribe su ruta y pulsa Intro.":"Open a folder or enter a path and press Enter.",
    "Ruta de la carpeta":"Folder path", "Ocultas":"Hidden", "Usar esta carpeta":"Use this folder",
    "Selecciona una carpeta existente.":"Select an existing folder.", "Cancelar  Esc":"Cancel  Esc",
    "Intro para otra línea · Ctrl+Intro o Ctrl+S para enviar":"Enter for a new line · Ctrl+Enter or Ctrl+S to send",
    "Por ejemplo, exportar las tareas pendientes a CSV…":"For example, export pending tasks to CSV…",
    "Volver  Esc":"Back  Esc", "Volver":"Back", "Enviar a":"Send to", "Diferencias":"Diff",
    "Rama completa":"Entire branch", "Sin commit":"Uncommitted", "Proyecto entero":"Entire project",
    "Copia de trabajo":"Working tree", "archivos":"files", "Sin diferencias en esta comparación.":"No differences in this comparison.",
    "Vista limitada a 6000 líneas.":"Preview limited to 6000 lines.",
    "Este proyecto aún no tiene repositorio Git.":"This project has no Git repository yet.",
    "Identidad de Git":"Git identity", "Nombre":"Name", "Correo":"Email", "Nombre para los commits":"Commit author",
    "Remoto origin · opcional":"Remote origin · optional", "URL SSH o HTTPS sin contraseña":"SSH or HTTPS URL without password",
    "Git usa tus credenciales SSH o HTTPS para acceder al remoto.":"Git uses your SSH or HTTPS credentials for remote access.",
    "Guardar y comprobar":"Save and check", "Subir rama":"Push branch", "Sin cambios pendientes de commit.":"No uncommitted changes.",
    "Se enviarán los commits de esta rama.":"The commits on this branch will be pushed.",
    "⚠ Sin remoto · F9 Ajustes → Git":"⚠ No remote · F9 Settings → Git",
    "Git se iniciará al crear una rama · F9 Ajustes → Git":"Git will initialize on branch creation · F9 Settings → Git",
    "⚠ Sin acceso al remoto. Revisa la red y las credenciales.":"⚠ Remote unavailable. Check your connection and credentials.",
    "⚠ No se pudo verificar el permiso de escritura.":"⚠ Could not verify write permission.",
    "Sin archivos":"No files", "Nueva pestaña":"New tab", "Cambiar de proyecto":"Switch project",
    "Revisar y subir esta rama  U":"Review and push this branch  U", "Modificar especificación  M":"Edit specification  M",
    "Desarrollar especificación  D":"Develop specification  D", "Revisar diferencias  F8":"Review changes  F8",
    "Sin cambios":"No changes", "No se pudo iniciar el agente":"Could not launch the agent",
    "Abre una copia de trabajo con los archivos de OpenSpec para iniciar el agente.":"Open a checkout with OpenSpec files to start an agent.",
    "No se pudo subir la rama":"Could not push branch", "Rama subida":"Branch pushed",
    "Escribe tu nombre y un correo válido.":"Enter your name and a valid email address.",
    "Nombre y correo obligatorios para trabajar con Git.":"Name and email are required to work with Git.",
    "Los datos se guardan solo en este repositorio.":"Settings are saved only in this repository.",
    " Al guardar se iniciará Git en esta carpeta.":" Saving will initialize Git in this folder.",
}


class Language:
    def tr(self, text):
        return EN.get(text, text) if self.prefs.language == "en" else text

    def layout_tab_labels(self, left, files, services):
        compact = left < 28 or self.size.width < 103
        narrow = files < 22
        short_ports = services < 24
        layout = (compact, narrow, short_ports, self.prefs.language)
        if self.last.get("tab-labels") == layout:
            return
        self.last["tab-labels"] = layout
        self.w("work").set_class(compact, "compact")
        self.w("create").label = self.tr("＋ Nueva  N" if compact else "Nueva especificación")
        self.w("files-label").update(self.tr("ARCH.") if narrow else "▸  " + self.tr("ARCHIVOS"))
        for name, full, short in (
            ("all", "Todas", "Todo" if compact else None),
            ("changes", "Cambios", "Plan" if compact else None),
            ("base", "Vigentes", "Base" if compact else None),
            ("tree-branch", "Rama", None),
            ("tree-project", "Proyecto", "Proy." if narrow else None),
            ("dev-ports", "Desarrollo", "Des." if short_ports else None),
            ("all-ports", "Todos", None),
        ):
            button = self.w(name)
            button.label = self.tr(short or full)
            button.tooltip = self.tr(full)

    def localize(self):
        for id, text in self.labels.items():
            widget = self.w(id)
            if hasattr(widget, "label"):
                widget.label = self.tr(text)
            else:
                widget.update(self.tr(text))
        for id, text in (("upload", "Revisar y subir esta rama  U"), ("edit", "Modificar especificación  M"),
                         ("develop", "Desarrollar especificación  D"), ("diff", "Revisar diferencias  F8"),
                         ("new-tab", "Nueva pestaña")):
            self.w(id).tooltip = self.tr(text) + ("  Ctrl+T" if id == "new-tab" else "")
        for id, icon in (("progress-head", "◉"), ("services-label", "◉")):
            self.w(id).update(icon + "  " + self.tr(self.labels[id]))
