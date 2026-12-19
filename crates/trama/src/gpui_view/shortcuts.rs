use super::*;

type Shortcut = (&'static str, &'static str, &'static str);
const GROUPS: &[(&str, &str, &[Shortcut])] = &[
    (
        "Aplicación",
        "Application",
        &[
            ("F1 · Ctrl+T · Ctrl+O", "Abrir proyecto", "Open project"),
            ("Ctrl+Shift+O", "Clonar repositorio", "Clone repository"),
            (
                "Ctrl+PageUp / PageDown",
                "Proyecto anterior o siguiente",
                "Previous or next project",
            ),
            ("Ctrl+W", "Cerrar pestaña activa", "Close active tab"),
            ("Ctrl+N", "Sesión libre", "Free session"),
            ("Ctrl+I", "Resolver incidencia", "Resolve issue"),
            ("F3", "Sesiones recientes", "Recent sessions"),
            ("F9", "Ajustes", "Settings"),
            (
                "F11",
                "Abrir aviso prioritario o avisos",
                "Priority alert or alerts",
            ),
            ("Shift+F11", "Lista de avisos", "Alerts list"),
            ("F12", "Servicios", "Services"),
            ("Alt+J", "Tareas programadas", "Scheduled jobs"),
            ("Alt+C", "Conexiones", "Connections"),
            ("Ctrl+G", "Acceso de agentes", "Agent access"),
            ("Esc", "Volver o cancelar", "Back or cancel"),
            ("F10", "Salir o cerrar el diálogo", "Quit or close dialog"),
        ],
    ),
    (
        "Selector de proyectos",
        "Project picker",
        &[
            ("↑ / ↓", "Seleccionar carpeta", "Select folder"),
            ("→", "Entrar en la carpeta", "Browse folder"),
            (
                "Alt+↑ · ←",
                "Subir un nivel (← sin búsqueda)",
                "Parent folder (← with empty search)",
            ),
            (
                "Ctrl+H",
                "Mostrar u ocultar carpetas ocultas",
                "Toggle hidden folders",
            ),
            (
                "Enter",
                "Abrir proyecto o confirmar clonación",
                "Open project or confirm clone",
            ),
        ],
    ),
    (
        "Actividad y especificación",
        "Activity and specification",
        &[
            ("Ctrl+F", "Buscar en Actividad", "Search activity"),
            (
                "Alt+1 / 2 / 3 / 4",
                "Todas, Cambios, Vigentes, Pendientes",
                "All, Changes, Current, Pending",
            ),
            (
                "↑ / ↓",
                "Seleccionar especificación",
                "Select specification",
            ),
            ("PageUp / PageDown", "Cambiar de página", "Change page"),
            ("← / →", "Cambiar documento", "Switch document"),
            ("Ctrl+Y", "Copiar documento", "Copy document"),
            ("N", "Nueva especificación", "New specification"),
            ("M", "Modificar con agente", "Modify with agent"),
            ("D", "Desarrollar o retomar", "Develop or resume"),
            ("Ctrl+E", "Editar documento", "Edit document"),
            ("Ctrl+K", "Completar", "Complete"),
            ("Ctrl+Delete", "Borrar", "Delete"),
            ("B", "Crear rama aislada", "Create isolated branch"),
            ("Ctrl+U", "Actualizar rama base", "Update base branch"),
            ("R", "Revisar con Codex", "Review with Codex"),
            ("U", "Subir", "Push"),
            (
                "F2",
                "Volver a la especificación",
                "Return to specification",
            ),
            ("F4", "Sigue la trama", "Follow the trama"),
            ("F5", "Terminal", "Terminal"),
            ("F7", "Archivos", "Files"),
            ("F8", "Diferencias", "Differences"),
        ],
    ),
    (
        "Archivos, editor y terminal",
        "Files, editor and terminal",
        &[
            (
                "Alt+1 / 2",
                "Archivos de rama o proyecto",
                "Branch or project files",
            ),
            (
                "↑ / ↓ · Enter",
                "Elegir y abrir carpeta o archivo",
                "Select and open folder or file",
            ),
            ("Alt+Enter", "Abrir con el sistema", "Open externally"),
            ("R", "Actualizar árbol", "Refresh tree"),
            ("Space", "Pausar o continuar vídeo", "Pause or resume video"),
            ("Ctrl+S", "Guardar", "Save"),
            (
                "Ctrl+D",
                "Descartar al confirmar el cierre",
                "Discard when prompted",
            ),
            ("Ctrl+A", "Seleccionar todo", "Select all"),
            (
                "Ctrl+X / C / V",
                "Cortar, copiar o pegar",
                "Cut, copy or paste",
            ),
            (
                "Ctrl+Z / Shift+Ctrl+Z",
                "Deshacer o rehacer",
                "Undo or redo",
            ),
            (
                "Ctrl+Shift+C",
                "Copiar selección o vista de terminal",
                "Copy terminal selection or view",
            ),
            (
                "Ctrl+V / Ctrl+Shift+V",
                "Pegar texto o imagen en terminal",
                "Paste text or image in terminal",
            ),
            (
                "Shift+PageUp / PageDown",
                "Desplazar terminal",
                "Scroll terminal",
            ),
        ],
    ),
    (
        "Planes e incidencias",
        "Plans and issues",
        &[
            (
                "Ctrl+O · Enter",
                "Adjuntar por ruta y confirmar",
                "Attach by path and confirm",
            ),
            ("Ctrl+V", "Pegar texto o adjuntar", "Paste text or attach"),
            ("Ctrl+S · Ctrl+Enter", "Enviar al agente", "Send to agent"),
            (
                "Tab · ← / → · Enter",
                "Elegir y confirmar borrado",
                "Choose and confirm deletion",
            ),
        ],
    ),
    (
        "Sesiones, avisos y progreso",
        "Sessions, alerts and progress",
        &[
            ("↑ / ↓ · Enter", "Seleccionar y abrir", "Select and open"),
            (
                "← / →",
                "Cambiar agente de sesión libre",
                "Change free session agent",
            ),
            (
                "Tab · F4",
                "Filtrar sesiones por agente",
                "Filter sessions by agent",
            ),
            ("PageUp / PageDown", "Desplazar progreso", "Scroll progress"),
            ("Ctrl+S", "Programar desde Tareas", "Schedule from Jobs"),
        ],
    ),
    (
        "Git y publicación",
        "Git and publishing",
        &[
            (
                "↑ / ↓",
                "Seleccionar archivo modificado",
                "Select changed file",
            ),
            (
                "← / →",
                "Rama completa o sin commit",
                "Full branch or uncommitted",
            ),
            ("R", "Actualizar diferencias", "Refresh differences"),
            ("PageUp / PageDown", "Desplazar parche", "Scroll patch"),
            ("Ctrl+C", "Copiar parche o resumen", "Copy patch or summary"),
            ("C", "Comprobar conflictos", "Check conflicts"),
            (
                "A",
                "Consultar conflictos al agente",
                "Ask agent about conflicts",
            ),
            ("Ctrl+S", "Confirmar subida", "Confirm push"),
        ],
    ),
    (
        "Ajustes",
        "Settings",
        &[
            (
                "Tab · ↑ / ↓",
                "Seleccionar preferencia",
                "Select preference",
            ),
            ("← / → · Space · Enter", "Cambiar valor", "Change value"),
            ("G", "Configuración Git", "Git settings"),
            ("Ctrl+B", "Cambiar base en Git", "Change base in Git"),
            ("Ctrl+H", "Alternar SSH en Git", "Toggle SSH in Git"),
            ("Ctrl+S", "Guardar ajustes", "Save settings"),
        ],
    ),
    (
        "Servicios y permisos",
        "Services and permissions",
        &[
            (
                "Tab · ← / →",
                "Cambiar filtro de servicios",
                "Switch service filter",
            ),
            ("R", "Actualizar servicios", "Refresh services"),
            (
                "↑ / ↓ · Enter",
                "Seleccionar servicio o vínculo de agente",
                "Select service or agent link",
            ),
            ("Ctrl+S", "Confirmar detención", "Confirm stop"),
            (
                "G · Ctrl+C",
                "Generar o copiar código de conexión",
                "Generate or copy connection code",
            ),
            (
                "Ctrl+Y · Ctrl+Enter",
                "Permitir acceso web",
                "Allow web access",
            ),
            (
                "Ctrl+Enter",
                "Permitir acción de agente una vez",
                "Allow agent action once",
            ),
            ("Esc", "Denegar solicitud", "Deny request"),
        ],
    ),
];

impl Desktop {
    pub(super) fn close_shortcuts(&mut self, w: &mut Window, cx: &mut Context<Self>) {
        if let Some(previous) = self.shortcuts.take() {
            previous.focus(w, cx);
            cx.notify()
        }
    }
    pub(super) fn shortcut_view(&self, cx: &mut Context<Self>) -> Div {
        let tr = |es, en| self.workspace.tr(es, en);
        let mut list = col()
            .id("key-list")
            .flex_1()
            .min_h_0()
            .overflow_y_scroll()
            .px_5()
            .pb_4();
        for &(es, en, entries) in GROUPS {
            list = list.child(
                div()
                    .flex_shrink_0()
                    .pt_4()
                    .pb_2()
                    .text_color(rgb(self.palette().2))
                    .font_weight(FontWeight::SEMIBOLD)
                    .child(tr(es, en)),
            );
            for &(keys, es, en) in entries {
                list = list.child(
                    row()
                        .flex_shrink_0()
                        .gap_3()
                        .py_1()
                        .border_b_1()
                        .border_color(rgb(EDGE))
                        .text_sm()
                        .child(div().flex_1().child(tr(es, en)))
                        .child(
                            div()
                                .text_xs()
                                .font_family("monospace")
                                .rounded_md()
                                .border_1()
                                .border_color(rgb(EDGE))
                                .bg(rgb(self.palette().0))
                                .px_2()
                                .py_1()
                                .child(keys),
                        ),
                );
            }
        }
        col()
            .size_full()
            .bg(rgb(PANEL))
            .child(
                row()
                    .px_5()
                    .py_3()
                    .gap_2()
                    .border_b_1()
                    .border_color(rgb(EDGE))
                    .child(hero("key"))
                    .child(
                        div()
                            .flex_1()
                            .text_lg()
                            .font_weight(FontWeight::BOLD)
                            .child(tr("Atajos", "Shortcuts")),
                    )
                    .child(
                        action_button("close-keys")
                            .ghost()
                            .icon(hero("x-mark"))
                            .accessibility_label(tr("Cerrar", "Close"))
                            .on_click(cx.listener(|this, _, w, cx| this.close_shortcuts(w, cx))),
                    ),
            )
            .child(list)
    }
}
