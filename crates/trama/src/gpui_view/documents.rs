use super::*;
use crate::{completion, deletion};
use gpui_kit::component::input::{Editor, EditorState, Textarea, TextareaState};
use trama_core::edit::Draft;

pub(super) enum Dialog {
    File(Box<viewer::View>),
    Connections,
    Progress(crate::activity::Progress),
    Alerts(Entity<InputState>, ScrollHandle),
    Services,
    Sessions(Entity<InputState>),
    Free(crate::sessions::Picker),
    Publication(Box<crate::publication::Panel>),
    Diff(Box<crate::differences::View>),
    Git {
        form: Box<crate::base::Form>,
        name: Entity<InputState>,
        email: Entity<InputState>,
    },
    Plan {
        form: crate::planning::Plan,
        path: Option<Entity<InputState>>,
        field: Entity<EditorState>,
    },
    Edit {
        draft: Draft,
        field: Entity<TextareaState>,
        asking: bool,
    },
    Merging(crate::integration::Job),
    MergeError(String),
    Conflicts(Box<crate::integration::Conflict>),
    DeleteBlocked(String),
    Deleting(std::thread::JoinHandle<std::result::Result<String, String>>),
    Delete {
        request: Box<deletion::Request>,
        confirm: bool,
    },
}
impl Desktop {
    pub(super) fn connections_view(&mut self, w: &mut Window, cx: &mut Context<Self>) {
        self.dialog = Some(Dialog::Connections);
        w.set_window_title(self.workspace.tr("Conexiones", "Connections"));
        self.focus.focus(w, cx);
        cx.notify()
    }

    pub(super) fn open_alert(&mut self, id: usize, w: &mut Window, cx: &mut Context<Self>) {
        match self.alerts.open(id, &mut self.workspace) {
            Ok((i, shell)) => {
                self.dialog = None;
                if self.workspace.tabs[i].borrow().is_project() {
                    // prepare() attaches the selected shell when switch resets the active desk.
                    self.desk
                        .record(&self.workspace.tabs[i].borrow(), shell.name.clone(), shell);
                }
                self.switch(Some(i), w, cx);
            }
            Err(e) => {
                self.alerts.error = e.to_string();
                self.notice = e.to_string()
            }
        }
        cx.notify()
    }
    pub(super) fn alert_dialog(&mut self, w: &mut Window, cx: &mut Context<Self>) {
        self.alerts.query.clear();
        self.alerts.error.clear();
        self.alerts.index = 0;
        let input = cx.new(|cx| {
            InputState::new(w, cx).placeholder(self.workspace.tr("Buscar avisos", "Search alerts"))
        });
        cx.subscribe_in(&input, w, |this, field, event: &InputEvent, _, cx| {
            if matches!(event, InputEvent::Change) {
                this.alerts.query = field.read(cx).value().to_string();
                this.alerts.index = 0;
                this.alerts.error.clear();
                if let Some(Dialog::Alerts(_, scroll)) = &this.dialog {
                    scroll.scroll_to_item(0);
                }
                cx.notify()
            }
        })
        .detach();
        input.update(cx, |field, cx| field.focus(w, cx));
        w.set_window_title(self.workspace.tr("Avisos", "Alerts"));
        self.dialog = Some(Dialog::Alerts(input, ScrollHandle::new()));
        cx.notify()
    }

    pub(super) fn conversations_dialog(&mut self, w: &mut Window, cx: &mut Context<Self>) {
        self.home.restore = w.focused(cx);
        self.conversations = Default::default();
        self.conversations.refresh(&self.workspace);
        let input = cx.new(|cx| {
            InputState::new(w, cx).placeholder(
                self.workspace
                    .tr("Buscar conversaciones", "Search conversations"),
            )
        });
        cx.subscribe_in(&input, w, |this, field, event: &InputEvent, _, cx| {
            if matches!(event, InputEvent::Change) {
                this.conversations.query = field.read(cx).value().to_string();
                this.conversations.index = 0;
                cx.notify()
            }
        })
        .detach();
        input.update(cx, |field, cx| field.focus(w, cx));
        w.set_window_title("…");
        self.dialog = Some(Dialog::Sessions(input));
        cx.notify();
    }
    pub(super) fn resume(&mut self, w: &mut Window, cx: &mut Context<Self>) {
        let history = if self.dialog.is_some() {
            &mut self.conversations
        } else {
            &mut self.home.history
        };
        if let Some((i, shell)) = history.open(&mut self.workspace) {
            self.dialog = None;
            self.switch(Some(i), w, cx);
            if self.workspace.tabs[i].borrow().is_project() {
                self.bottom = shell.bottom;
                match pty::Panel::attach(&shell) {
                    Ok(p) => {
                        self.desk.record(
                            &self.workspace.tabs[i].borrow(),
                            shell.name.clone(),
                            shell,
                        );
                        self.terminal = Some(p)
                    }
                    Err(e) => self.notice = e.to_string(),
                }
            }
        } else {
            self.notice = history.error.clone()
        }
        cx.notify()
    }

    pub(super) fn free_session(&mut self, w: &mut Window, cx: &mut Context<Self>) {
        match crate::sessions::Picker::new(&self.workspace, self.current) {
            Ok(picker) => {
                w.set_window_title(picker.title());
                self.free_focus = w.focused(cx);
                self.dialog = Some(Dialog::Free(picker));
                self.focus.focus(w, cx)
            }
            Err(e) => self.notice = e.to_string(),
        }
        cx.notify();
    }
    pub(super) fn document_action(&mut self, key: &str, w: &mut Window, cx: &mut Context<Self>) {
        let Some(i) = self.current else { return };
        let mut p = self.workspace.tabs[i].borrow_mut();
        if p.closing.is_some() {
            return;
        }
        self.notice.clear();
        if key == "p"
            && self
                .desk
                .current()
                .is_some_and(|d| d.panels.contains_key(&tabs::Tab::Modify))
        {
            drop(p);
            self.select_inner(&tabs::Tab::Modify, w, cx);
            return;
        }
        if key == "delete"
            && self
                .desk
                .current()
                .is_some_and(|d| d.has_drafts(cx) || d.update.is_some() || d.development.is_some())
        {
            self.focus.focus(w, cx);
            self.dialog=Some(Dialog::DeleteBlocked(p.tr("Guarda o descarta los borradores y espera a que terminen las operaciones en curso.","Save or discard drafts and wait for ongoing operations to finish.").into()));
            cx.notify();
            return;
        }
        if matches!(key, "delete" | "k" | "e") && !self.desk.release(cx) {
            self.notice = p
                .tr(
                    "Guarda o descarta los cambios pendientes",
                    "Save or discard pending changes",
                )
                .into();
            cx.notify();
            return;
        }
        match key {
            "progress" => {
                let mut view = crate::activity::Progress::default();
                view.update(&p);
                p.monitor.tree_visible = true;
                self.dialog = Some(Dialog::Progress(view));
                w.set_window_title(p.tr("Progreso", "Progress"));
                self.focus.focus(w, cx)
            }
            "issue" | "n" | "p" => {
                match crate::planning::Plan::new(&p, key == "p", self.saved.agents.selected[1]) {
                    Ok(mut form) => {
                        if key == "issue" {
                            form.issue = true;
                            form.tool = self.saved.agents.selected[0];
                        }
                        let field = viewer::markdown(String::new(), w, cx);
                        field.update(cx, |field, cx| field.focus(w, cx));
                        w.set_window_title(form.title());
                        let dialog = Dialog::Plan {
                            form,
                            field,
                            path: None,
                        };
                        if key == "p" {
                            self.terminal = None;
                            self.desk.show_panel(tabs::Tab::Modify, dialog)
                        } else {
                            self.dialog = Some(dialog);
                            self.desk.bases = None
                        }
                    }
                    Err(e) => self.notice = e.to_string(),
                }
            }
            "git" => match crate::base::Form::new(&p) {
                Ok(form) => {
                    let name = cx.new(|cx| InputState::new(w, cx).default_value(form.name.clone()));
                    let email =
                        cx.new(|cx| InputState::new(w, cx).default_value(form.email.clone()));
                    name.update(cx, |field, cx| field.focus(w, cx));
                    w.set_window_title("Git");
                    self.dialog = Some(Dialog::Git {
                        form: Box::new(form),
                        name,
                        email,
                    })
                }
                Err(e) => self.notice = e.to_string(),
            },
            "diff" => match crate::differences::View::open(&p) {
                Ok(view) => {
                    self.terminal = None;
                    self.desk
                        .show_panel(tabs::Tab::Diff, Dialog::Diff(Box::new(view)));
                    self.focus.focus(w, cx);
                    w.set_window_title(p.tr("Diferencias", "Differences"))
                }
                Err(e) => self.notice = e.to_string(),
            },
            "publish" => match crate::publication::Panel::new(&p, false) {
                Ok(panel) => {
                    self.dialog = Some(Dialog::Publication(Box::new(panel)));
                    self.focus.focus(w, cx);
                    w.set_window_title(p.tr("Revisar subida", "Review push"))
                }
                Err(e) => self.notice = e.to_string(),
            },
            "d" => {
                drop(p);
                self.develop(false, w, cx);
                return;
            }
            "r" => p.review(),
            "e" => match Draft::open(&p.catalog, p.editor_root()) {
                Ok(draft) => {
                    let field = cx
                        .new(|cx| TextareaState::new(w, cx).default_value(draft.original.clone()));
                    field.update(cx, |field, cx| field.focus(w, cx));
                    w.set_window_title(p.tr("Editar Markdown", "Edit Markdown"));
                    self.dialog = Some(Dialog::Edit {
                        draft,
                        field,
                        asking: false,
                    })
                }
                Err(e) => self.notice = e.message(p.english).into(),
            },
            "delete" => match deletion::Request::prepare(&p) {
                Ok(request) => {
                    w.set_window_title(p.tr("Confirmar borrado", "Confirm deletion"));
                    self.focus.focus(w, cx);
                    self.dialog = Some(Dialog::Delete {
                        request: Box::new(request),
                        confirm: false,
                    })
                }
                Err(e) => {
                    self.focus.focus(w, cx);
                    self.dialog = Some(Dialog::DeleteBlocked(e.to_string()));
                }
            },
            "k" => {
                if let Some(req) = completion::Request::from_project(&p) {
                    p.complete(req)
                }
            }
            _ => (),
        }
        cx.notify()
    }
    pub(super) fn dialog_key(
        &mut self,
        k: &str,
        ctrl: bool,
        w: &mut Window,
        cx: &mut Context<Self>,
    ) -> bool {
        if self.dialog.is_none()
            && let Some(d) = self.desk.current_mut()
            && let Some(id) = d.panel.take()
        {
            self.dialog = d.panels.remove(&id).map(|p| *p);
            // Preserve Escape for the embedded modification tab only.
            let k = match (&self.dialog, k) {
                (Some(Dialog::Plan { path: None, .. }), "escape") => "cancel-plan",
                _ => k,
            };
            let handled = self.dialog_key(k, ctrl, w, cx);
            if let Some(dialog) = self.dialog.take() {
                self.desk.show_panel(id, dialog)
            }
            return handled;
        }
        let Some(dialog) = self.dialog.as_mut() else {
            return false;
        };
        let k = if k == "f10" && !matches!(dialog, Dialog::Edit { .. } | Dialog::Plan { .. }) {
            "escape"
        } else {
            k
        };
        let mut remove = false;
        let done = match dialog {
            Dialog::File(view) => match view.key(k, ctrl, w, cx, self.workspace.english) {
                Some(done) => done,
                None => return false,
            },
            Dialog::Connections => {
                match k {
                    "escape" => {
                        self.dialog = None;
                        if let Some(i) = self.current {
                            w.set_window_title(&format!(
                                "{} — Trama",
                                self.workspace.tabs[i].borrow().label()
                            ));
                            self.focus.focus(w, cx)
                        } else {
                            self.switch(None, w, cx)
                        }
                    }
                    "g" => self.connections.generate(),
                    "c" if ctrl => {
                        if let Some(code) = self.connections.code() {
                            cx.write_to_clipboard(ClipboardItem::new_string(code))
                        }
                    }
                    _ => (),
                }
                cx.notify();
                return true;
            }
            Dialog::Progress(view) => {
                match k {
                    "escape" | "f4" => {
                        self.dialog = None;
                        self.switch(self.current, w, cx)
                    }
                    "up" => view.step(-1),
                    "down" => view.step(1),
                    "pageup" => view.step(-10),
                    "pagedown" => view.step(10),
                    "enter" => view.jump(),
                    _ => (),
                }
                cx.notify();
                return true;
            }
            Dialog::Alerts(_, scroll) => {
                match k {
                    "escape" => {
                        self.dialog = None;
                        if let Some(i) = self.current {
                            w.set_window_title(&format!(
                                "{} — Trama",
                                self.workspace.tabs[i].borrow().label()
                            ));
                            self.focus.focus(w, cx)
                        } else {
                            w.set_window_title("Trama");
                            self.input.update(cx, |field, cx| field.focus(w, cx));
                        }
                    }
                    "up" | "down" => {
                        self.alerts.select(if k == "up" { -1 } else { 1 });
                        scroll.scroll_to_item(self.alerts.index);
                    }
                    "enter" => {
                        if let Some((id, _)) = self.alerts.rows().get(self.alerts.index) {
                            self.open_alert(*id, w, cx)
                        }
                    }
                    _ => return false,
                }
                cx.notify();
                return true;
            }
            Dialog::Services => {
                if self
                    .services
                    .key(if k == "s" && ctrl { "confirm" } else { k })
                {
                    self.dialog = None;
                    self.switch(self.current, w, cx)
                } else if matches!(k, "down" | "up" | "left" | "right" | "tab" | "escape") {
                    let i = self.services.index;
                    let entries = self.services.entries();
                    let headers = if entries.get(i).is_some_and(|r| r.docker) {
                        if entries.first().is_some_and(|r| r.docker) {
                            3
                        } else {
                            2
                        }
                    } else {
                        1
                    };
                    self.service_scroll
                        .scroll_to_item(if i == 0 { 0 } else { i + headers });
                }
                cx.notify();
                return true;
            }
            Dialog::Sessions(_) => {
                match k {
                    "escape" | "f3" => {
                        self.dialog = None;
                        self.dismiss_to_workspace(w, cx)
                    }
                    "up" => self.conversations.step(-1),
                    "down" => self.conversations.step(1),
                    "tab" | "f4" => self.conversations.cycle(),
                    "enter" => self.resume(w, cx),
                    _ => return false,
                }
                cx.notify();
                return true;
            }
            Dialog::Free(picker) => {
                let mut next = None;
                match k {
                    "escape" | "f10" => {
                        self.dialog = None;
                        let label = if let Some(panel) = self.desk.panel() {
                            tabs::panel_title(panel, self.workspace.english).into()
                        } else if let Some(d) = self.desk.current()
                            && let Some(ix) = d.file
                        {
                            format!("{} — Trama", name(&d.files[ix].path))
                        } else if let Some(term) = &self.terminal
                            && let Some(p) = self.workspace.tabs.iter().find(|p| {
                                p.borrow()
                                    .session
                                    .as_ref()
                                    .is_some_and(|s| s.shell.name == term.name)
                            })
                        {
                            format!("{} — Trama", p.borrow().label())
                        } else {
                            self.current
                                .map(|i| {
                                    format!("{} — Trama", self.workspace.tabs[i].borrow().label())
                                })
                                .unwrap_or_else(|| "Trama".into())
                        };
                        w.set_window_title(&label);
                        self.free_focus
                            .take()
                            .unwrap_or_else(|| self.focus.clone())
                            .focus(w, cx);
                    }
                    "left" | "right" => picker.agents.cycle(0, if k == "left" { -1 } else { 1 }),
                    "up" | "down" => picker.index = (picker.index + 1) % picker.folders.len(),
                    "enter" => match picker.start(&mut self.workspace) {
                        Ok(i) => {
                            if picker.index + 1 < picker.folders.len() {
                                self.remember_free(i)
                            }
                            next = Some(Some(i))
                        }
                        Err(e) => picker.error = e.to_string(),
                    },
                    _ => (),
                }
                if let Some(index) = next {
                    self.free_focus = None;
                    self.dialog = None;
                    self.switch(index, w, cx)
                }
                cx.notify();
                return true;
            }

            Dialog::Publication(panel) => match (k, ctrl) {
                ("escape" | "f10", _) => {
                    if let Some(c) = &mut self.control {
                        c.publication_finished(&mut self.workspace, None)
                    }
                    true
                }
                ("s", true) => {
                    let allowed = self
                        .control
                        .as_ref()
                        .is_none_or(|c| c.publication_allowed(&self.workspace, self.current));
                    let ok = allowed
                        && panel.confirm(&self.workspace.tabs[self.current.unwrap()].borrow());
                    if !allowed {
                        panel.ready = false;
                        panel.message = self
                            .workspace
                            .tr("Permiso caducado", "Authorization expired")
                            .into();
                    }
                    if let Some(c) = &mut self.control {
                        c.publication_finished(&mut self.workspace, Some(ok))
                    }
                    if let Some(d) = self.desk.current_mut() {
                        d.due = None;
                    }
                    false
                }
                ("c", true) => {
                    cx.write_to_clipboard(ClipboardItem::new_string(panel.text()));
                    false
                }
                ("a", _) if !panel.conflicts.is_empty() => {
                    let p = self.workspace.tabs[self.current.unwrap()].borrow();
                    match panel
                        .assist(
                            &p,
                            &mut self.workspace.profile,
                            self.saved.agents.selected[3],
                        )
                        .and_then(|s| Ok((pty::Panel::attach(&s)?, s)))
                    {
                        Ok((output, shell)) => {
                            self.desk.record(
                                &p,
                                crate::clients::name(self.saved.agents.selected[3]).into(),
                                shell,
                            );
                            self.bottom = self.saved.bottom;
                            self.terminal = Some(output);
                            true
                        }
                        Err(e) => {
                            panel.message = e.to_string();
                            false
                        }
                    }
                }
                ("check", _) | ("c", false) if panel.can_compare() => {
                    panel.compare();
                    false
                }
                _ => false,
            },
            Dialog::Diff(v) => match k {
                "pageup" | "pagedown" => {
                    self.scroll_patch(k, cx);
                    false
                }
                "escape" | "f8" | "f10" => true,
                "c" if ctrl => {
                    cx.write_to_clipboard(ClipboardItem::new_string(v.patch.clone()));
                    false
                }
                _ => {
                    v.action(k);
                    if matches!(k, "up" | "down" | "left" | "right")
                        && let Some(i) = self.current
                    {
                        v.reveal_selection(&mut self.workspace.tabs[i].borrow_mut());
                    }
                    false
                }
            },
            Dialog::Git { form, name, email } => match (k, ctrl) {
                ("escape" | "f10", _) => true,
                ("base", _) | ("b", true) => {
                    form.index = (form.index + 1) % form.options.len();
                    false
                }
                ("ssh", _) | ("h", true) => {
                    form.enabled = form.enabled.map(|v| !v);
                    false
                }
                ("s", true) => {
                    form.name = name.read(cx).value().to_string();
                    form.email = email.read(cx).value().to_string();
                    let mut p = self.workspace.tabs[self.current.unwrap()].borrow_mut();
                    match form.save(&mut p, &mut self.workspace.profile) {
                        Ok(()) => true,
                        Err(e) => {
                            form.error = e.to_string();
                            false
                        }
                    }
                }
                _ => return false,
            },
            Dialog::Plan { form, field, path } => {
                if let Some(input) = path
                    && k != "cancel-plan"
                {
                    match k {
                        "escape" => (),
                        "enter" => {
                            if !form.attach(&input.read(cx).value()) {
                                cx.notify();
                                return true;
                            }
                        }
                        _ => return false,
                    }
                    *path = None;
                    field.update(cx, |f, cx| f.focus(w, cx));
                    cx.notify();
                    return true;
                }
                if k == "o" && ctrl {
                    let input = cx.new(|cx| {
                        InputState::new(w, cx).placeholder(if form.en {
                            "File path"
                        } else {
                            "Ruta del archivo"
                        })
                    });
                    input.update(cx, |f, cx| f.focus(w, cx));
                    *path = Some(input);
                    cx.notify();
                    return true;
                }
                match (if k == "enter" && ctrl { "s" } else { k }, ctrl) {
                    ("cancel-plan", _) => true,
                    ("escape" | "f10", _) => false,
                    ("s", true) => {
                        let mut p = self.workspace.tabs[self.current.unwrap()].borrow_mut();
                        match form.submit_at(
                            &p,
                            &mut self.workspace.profile,
                            &field.read(cx).value(),
                        ) {
                            Ok((session, folder)) if form.issue => {
                                drop(p);
                                let i = self
                                    .workspace
                                    .session_tab(session, form.tool, "issue", &folder);
                                self.dialog = None;
                                self.switch(Some(i), w, cx);
                                return true;
                            }
                            Ok((session, folder)) => {
                                self.bottom = false;
                                match pty::Panel::attach(&session) {
                                    Ok(panel) => {
                                        let query = p.catalog.query.clone();
                                        if !p.select_plan(&folder) {
                                            form.error = p.tr("No se pudo seleccionar la rama de planificación. La sesión está disponible en F3.", "Could not select the planning branch. The session is available in F3.").into();
                                            cx.notify();
                                            return true;
                                        }
                                        if p.catalog.query != query {
                                            self.search = None;
                                        }
                                        self.desk.record(
                                            &p,
                                            format!(
                                                "{} · {}",
                                                form.title(),
                                                crate::clients::name(form.tool)
                                            ),
                                            session,
                                        );
                                        self.terminal = Some(panel)
                                    }
                                    Err(e) => {
                                        form.error = e.to_string();
                                        cx.notify();
                                        return true;
                                    }
                                }
                                true
                            }
                            Err(e) => {
                                form.error = e.to_string();
                                false
                            }
                        }
                    }
                    ("v", true) => {
                        match crate::planning::paste() {
                            Ok(crate::planning::Paste::Files(files)) => form.files.extend(files),
                            Ok(crate::planning::Paste::Text(text)) => {
                                field.update(cx, |f, cx| f.insert(text, w, cx))
                            }
                            Err(_) => return false,
                        }
                        false
                    }
                    ("d", true) => {
                        form.files.pop();
                        false
                    }
                    _ => return false,
                }
            }
            Dialog::Edit {
                draft,
                field,
                asking,
            } => {
                if *asking {
                    if k == "escape" {
                        *asking = false;
                        field.update(cx, |field, cx| field.focus(w, cx))
                    }
                    k == "d" && ctrl
                } else if matches!(k, "escape" | "f10") || k == "w" && ctrl {
                    *asking = field.read(cx).value().as_ref() != draft.original;
                    !*asking
                } else if ctrl && k == "s" {
                    match draft.save(&field.read(cx).value()) {
                        Ok(()) => true,
                        Err(e) => {
                            self.notice = e.message(self.workspace.english).into();
                            false
                        }
                    }
                } else {
                    return false;
                }
            }
            Dialog::Merging(_) | Dialog::Deleting(_) => false,
            Dialog::MergeError(_) => matches!(k, "escape" | "enter"),
            Dialog::Conflicts(conflict) => match k {
                "escape" => true,
                "resolve" => {
                    let p = self.workspace.tabs[self.current.unwrap()].borrow();
                    let tool = self.saved.agents.selected[3];
                    match conflict
                        .assist(&p, &mut self.workspace.profile, tool)
                        .and_then(|s| Ok((pty::Panel::attach(&s)?, s)))
                    {
                        Ok((output, shell)) => {
                            self.desk
                                .record(&p, crate::clients::name(tool).into(), shell);
                            self.bottom = self.saved.bottom;
                            self.terminal = Some(output);
                            true
                        }
                        Err(e) => {
                            self.notice = e.to_string();
                            false
                        }
                    }
                }
                _ => false,
            },
            Dialog::DeleteBlocked(_) => matches!(k, "escape" | "enter"),
            Dialog::Delete { confirm, .. } => match k {
                "tab" | "left" | "right" => {
                    *confirm = !*confirm;
                    false
                }
                "escape" | "f10" => true,
                "enter" | "remove" => {
                    remove = k == "remove" || *confirm;
                    true
                }
                _ => false,
            },
        };
        if done {
            let mut p = self.workspace.tabs[self.current.unwrap()].borrow_mut();
            if let Some(Dialog::Delete { request, .. }) = self.dialog.take() {
                if remove {
                    self.dialog = Some(match request.start(&p) {
                        Ok(job) => Dialog::Deleting(job),
                        Err(e) => {
                            p.reload();
                            Dialog::DeleteBlocked(e.to_string())
                        }
                    });
                    cx.notify();
                    return true;
                }
            } else {
                p.reload()
            }
            self.notice.clear();
            if let Some(prefs) = &self.prefs {
                w.set_window_title(if prefs.values.english {
                    "Settings"
                } else {
                    "Ajustes"
                });
                self.focus.focus(w, cx);
                cx.notify();
                return true;
            }
            w.set_window_title(&format!("{} — Trama", name(&p.path)));
            self.focus.focus(w, cx)
        }
        cx.notify();
        true
    }
    pub(super) fn dialog_view(
        &self,
        dialog: &Dialog,
        w: &mut Window,
        cx: &mut Context<Self>,
    ) -> Div {
        let tr = |a, b| self.workspace.tr(a, b);
        let (bg, fg, _) = self.palette();
        let embedded = self.dialog.is_none();
        let body = col()
            .size_full()
            .p_4()
            .gap_3()
            .bg(rgb(bg))
            .text_color(rgb(fg))
            .when(
                !embedded
                    && !matches!(
                        dialog,
                        Dialog::Plan { .. }
                            | Dialog::Free(_)
                            | Dialog::Alerts(..)
                            | Dialog::Connections
                            | Dialog::Services
                    ),
                |body| {
                    body.track_focus(&self.focus)
                        .capture_key_down(cx.listener(Self::key))
                },
            );
        let button = |key: &'static str, label: &'static str, selected: bool| {
            action_button(key)
                .label(label)
                .when(selected, |s| s.primary())
                .on_click(cx.listener(move |this, _, w, cx| {
                    this.dialog_key(key, true, w, cx);
                }))
        };
        match dialog {
            Dialog::File(view) => view.render(body, self.workspace.english, cx),
            Dialog::Connections => body
                .child(div().text_xl().child(tr("Conexiones", "Connections")))
                .child(
                    div()
                        .id("connected-devices")
                        .flex_1()
                        .min_h_0()
                        .overflow_y_scroll()
                        .text_sm()
                        .child(self.connections.text(self.workspace.english)),
                )
                .child(
                    row()
                        .flex_wrap()
                        .justify_end()
                        .gap_2()
                        .child(button("g", tr("Generar código", "Generate code"), true))
                        .when(self.connections.code().is_some(), |s| {
                            s.child(button("c", tr("Copiar", "Copy"), false))
                        })
                        .child(button("escape", tr("Cerrar", "Close"), false)),
                ),
            Dialog::Progress(view) => {
                let mut list = col().id("progress-scroll").flex_1().overflow_y_scroll();
                if view.lines.is_empty() {
                    list = list.child(tr("Selecciona un cambio", "Select a change"))
                }
                for (i, text) in view
                    .lines
                    .iter()
                    .enumerate()
                    .skip(view.selected.saturating_sub(3))
                {
                    list = list.child(
                        div()
                            .id(("progress", i))
                            .cursor_pointer()
                            .p_2()
                            .rounded_md()
                            .when(i == view.selected, |s| s.bg(self.selection()))
                            .hover(|s| s.bg(rgb(EDGE)))
                            .child(icons::progress(text))
                            .on_click(cx.listener(move |this, _, _, cx| {
                                if let Some(Dialog::Progress(view)) = &mut this.dialog {
                                    view.selected = i;
                                    view.jump();
                                    cx.notify()
                                }
                            })),
                    );
                }
                body.child(list).child(
                    row()
                        .gap_2()
                        .when_some(
                            self.current.and_then(|i| {
                                let p = self.workspace.tabs[i].borrow();
                                self.validate_button(
                                    &p,
                                    p.catalog.current()?,
                                    "validate-progress",
                                    false,
                                    cx,
                                )
                            }),
                            |s, b| s.child(b),
                        )
                        .child(button("escape", tr("Cerrar", "Close"), false)),
                )
            }
            Dialog::Alerts(input, scroll) => {
                let h = &self.alerts;
                let rows = h.rows();
                let mut list = col()
                    .id("alerts-list")
                    .flex_1()
                    .min_h_0()
                    .overflow_y_scroll()
                    .track_scroll(scroll);
                if rows.is_empty() {
                    list = list.child(if h.query.is_empty() {
                        tr("Sin avisos", "No alerts")
                    } else {
                        tr("Sin resultados", "No matches")
                    })
                }
                for (i, (id, text)) in rows.into_iter().enumerate() {
                    list = list.child(
                        div()
                            .id(("alert", id))
                            .flex_shrink_0()
                            .cursor_pointer()
                            .p_2()
                            .rounded_md()
                            .when(i == h.index, |s| s.bg(self.selection()))
                            .hover(|s| s.bg(rgb(EDGE)))
                            .child(text)
                            .on_click(
                                cx.listener(move |this, _, w, cx| this.open_alert(id, w, cx)),
                            ),
                    );
                }
                body.child(
                    row()
                        .justify_between()
                        .child(div().text_xl().child(tr("Avisos", "Alerts")))
                        .child(button("escape", tr("Cerrar", "Close"), false)),
                )
                .child(Input::new(input))
                .child(list)
                .when(!h.error.is_empty(), |body| {
                    body.child(kicker(h.error.clone()))
                })
            }
            Dialog::Services => {
                use gpui_kit::assets::IconName;
                let p = &self.services;
                if p.ready() {
                    w.set_window_title(p.title())
                }
                let tool = |key: &'static str, icon, label: &'static str| {
                    action_button(key)
                        .small()
                        .ghost()
                        .icon(hero(icon))
                        .accessibility_label(label)
                        .tooltip(label)
                        .on_click(cx.listener(move |this, _, w, cx| {
                            this.dialog_key(
                                if key == "close-services" {
                                    "escape"
                                } else {
                                    key
                                },
                                false,
                                w,
                                cx,
                            );
                        }))
                };
                let prompt = p.prompt();
                let header = row()
                    .gap_2()
                    .flex_shrink_0()
                    .child(
                        div()
                            .text_color(rgb(self.palette().2))
                            .child(IconName::Server),
                    )
                    .child(
                        div()
                            .flex_1()
                            .text_lg()
                            .font_weight(FontWeight::SEMIBOLD)
                            .child(p.title()),
                    )
                    .when(prompt.is_none(), |s| {
                        s.child(tool("r", "arrow-path", tr("Actualizar", "Refresh")))
                    })
                    .child(tool(
                        "close-services",
                        "x-mark",
                        if prompt.is_some() {
                            tr("Cancelar", "Cancel")
                        } else {
                            tr("Cerrar", "Close")
                        },
                    ));
                let body = body.child(header);
                if let Some(text) = prompt {
                    return body
                        .child(
                            col()
                                .id("stop-details")
                                .flex_1()
                                .min_h_0()
                                .overflow_y_scroll()
                                .child(
                                    text.rsplit_once('\n')
                                        .map_or(text.as_str(), |(s, _)| s)
                                        .to_owned(),
                                ),
                        )
                        .child(
                            row()
                                .gap_3()
                                .flex_wrap()
                                .child(button("escape", tr("Cancelar", "Cancel"), true))
                                .child(button("confirm", tr("Detener", "Stop"), false)),
                        );
                }
                let entries = p.entries();
                let mut list = col()
                    .flex_1()
                    .min_h_0()
                    .id("services-list")
                    .track_scroll(&self.service_scroll)
                    .overflow_y_scroll()
                    .gap_1();
                for docker in [false, true] {
                    let count = entries.iter().filter(|r| r.docker == docker).count();
                    let (icon, label, tint) = if docker {
                        (IconName::Container, "Docker", 0x58baff)
                    } else {
                        (IconName::Network, tr("Red", "Network"), 0x61d6b3)
                    };
                    list = list.child(
                        row()
                            .gap_2()
                            .pt_3()
                            .pb_1()
                            .flex_shrink_0()
                            .child(div().text_color(rgb(tint)).text_lg().child(icon))
                            .child(
                                div()
                                    .text_sm()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .flex_1()
                                    .child(label),
                            )
                            .child(kicker(count.to_string())),
                    );
                    if count == 0 && p.ready() {
                        list = list.child(kicker(if docker {
                            tr("Sin contenedores visibles", "No visible containers")
                        } else {
                            tr("Sin puertos visibles", "No visible ports")
                        }));
                    }
                    for (i, entry) in entries
                        .iter()
                        .enumerate()
                        .filter(|(_, r)| r.docker == docker)
                    {
                        let glyph = if docker {
                            IconName::Container
                        } else {
                            IconName::EthernetPort
                        };
                        list = list.child(
                            row()
                                .id(("service", i))
                                .cursor_pointer()
                                .flex_shrink_0()
                                .p_2()
                                .gap_2()
                                .rounded_md()
                                .when(i == p.index, |s| s.bg(self.selection()))
                                .hover(|s| s.bg(rgb(EDGE)))
                                .child(div().text_color(rgb(tint)).child(glyph))
                                .child(
                                    col()
                                        .flex_1()
                                        .min_w_0()
                                        .gap_1()
                                        .child(
                                            div()
                                                .text_sm()
                                                .font_weight(FontWeight::SEMIBOLD)
                                                .child(entry.title.clone()),
                                        )
                                        .when(!entry.details.is_empty(), |s| {
                                            s.child(kicker(entry.details.clone()))
                                        })
                                        .child(
                                            div()
                                                .text_xs()
                                                .text_color(rgb(self.palette().2))
                                                .child(entry.action),
                                        ),
                                )
                                .on_click(cx.listener(move |this, _, w, cx| {
                                    this.services.index = i;
                                    this.dialog_key("enter", false, w, cx);
                                })),
                        );
                    }
                }
                body.child(
                    row()
                        .gap_2()
                        .flex_wrap()
                        .flex_shrink_0()
                        .child(button(
                            if p.all { "left" } else { "dev" },
                            tr("Desarrollo", "Development"),
                            !p.all,
                        ))
                        .child(button(
                            if p.all { "all" } else { "right" },
                            tr("Todos", "All"),
                            p.all,
                        )),
                )
                .child(list)
                .child(kicker(p.info()))
            }
            Dialog::Sessions(input) => {
                let h = &self.conversations;
                if h.ready() {
                    w.set_window_title(self.workspace.tr("Sesiones", "Sessions"))
                }
                let mut list = col().id("conversation-list").flex_1().overflow_y_scroll();
                for (i, item) in h
                    .rows()
                    .into_iter()
                    .enumerate()
                    .skip(h.index.saturating_sub(3))
                    .take(80)
                {
                    list = list.child(
                        div()
                            .id(("conversation", i))
                            .cursor_pointer()
                            .p_2()
                            .rounded_md()
                            .when(i == h.index, |s| s.bg(self.selection()))
                            .hover(|s| s.bg(rgb(EDGE)))
                            .child(
                                row()
                                    .gap_2()
                                    .children(icons::agent(&item.tool))
                                    .child(div().min_w_0().truncate().child(item.label())),
                            )
                            .on_click(cx.listener(move |this, _, w, cx| {
                                this.conversations.index = i;
                                this.resume(w, cx)
                            })),
                    );
                }
                body.child(h.heading(self.workspace.english, false))
                    .child(Input::new(input))
                    .child(list)
                    .when(!h.error.is_empty(), |body| {
                        body.child(kicker(h.error.clone()))
                    })
            }
            Dialog::Free(picker) => {
                let mut card = body
                    .id("free-picker")
                    .overflow_y_scroll()
                    .gap_2()
                    .child(
                        row()
                            .child(
                                div()
                                    .text_lg()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .child(picker.title()),
                            )
                            .child(div().flex_1())
                            .child(
                                button("escape", "", false)
                                    .icon(hero("x-mark"))
                                    .accessibility_label(tr("Cerrar", "Close"))
                                    .ghost(),
                            ),
                    )
                    .child(
                        row()
                            .gap_2()
                            .child(
                                button("left", "", false)
                                    .icon(hero("chevron-left"))
                                    .accessibility_label(tr("Anterior", "Previous")),
                            )
                            .child(
                                row()
                                    .flex_1()
                                    .justify_center()
                                    .gap_2()
                                    .children(icons::agent(picker.agents.selected[0]))
                                    .child(picker.agent()),
                            )
                            .child(
                                button("right", "", false)
                                    .icon(hero("chevron-right"))
                                    .accessibility_label(tr("Siguiente", "Next")),
                            ),
                    );
                for (i, path) in picker.folders.iter().enumerate() {
                    let label = if i + 1 == picker.folders.len() {
                        tr("Carpeta de Trama", "Trama folder")
                    } else {
                        tr("Proyecto actual", "Current project")
                    };
                    card = card.child(
                        col()
                            .id(("destination", i))
                            .flex_shrink_0()
                            .cursor_pointer()
                            .rounded_md()
                            .border_1()
                            .border_color(rgb(if i == picker.index {
                                self.palette().2
                            } else {
                                EDGE
                            }))
                            .bg(if i == picker.index {
                                self.selection()
                            } else {
                                rgb(PANEL)
                            })
                            .hover(|s| s.bg(rgb(EDGE)))
                            .px_3()
                            .py_1()
                            .child(div().text_sm().child(label))
                            .child(kicker(path.display().to_string()).truncate())
                            .on_click(cx.listener(move |this, _, w, cx| {
                                if let Some(Dialog::Free(p)) = &mut this.dialog {
                                    p.index = i;
                                }
                                this.dialog_key("enter", false, w, cx);
                            })),
                    )
                }
                div()
                    .size_full()
                    .child(card.when(!picker.error.is_empty(), |card| {
                        card.child(kicker(picker.error.clone()))
                    }))
            }
            Dialog::Publication(panel) => body
                .child(div().text_xl().child(tr("Revisar subida", "Review push")))
                .child(
                    div()
                        .id("review")
                        .flex_1()
                        .overflow_y_scroll()
                        .child(panel.review_text(false)),
                )
                .child(
                    row()
                        .gap_2()
                        .child(button("escape", tr("Cerrar", "Close"), false))
                        .child(button("c", tr("Copiar", "Copy"), false))
                        .when(panel.can_compare(), |s| {
                            s.child(button(
                                "check",
                                tr("Comprobar conflictos", "Check conflicts"),
                                true,
                            ))
                        })
                        .when(!panel.conflicts.is_empty(), |s| {
                            s.child(button("a", tr("Consultar al agente", "Ask agent"), false))
                        })
                        .when(panel.ready, |s| {
                            s.child(button("s", tr("Confirmar subida", "Confirm push"), true))
                        }),
                ),
            Dialog::Diff(v) => {
                use gpui_kit::component::Disableable;
                let bar = row()
                    .gap_2()
                    .child(
                        button("left", tr("Rama completa", "Full branch"), !v.pending)
                            .when(v.standalone(), |b| b.disabled(true).cursor_default()),
                    )
                    .child(button("right", tr("Sin commit", "Uncommitted"), v.pending))
                    .child(
                        button("r", "", false)
                            .icon(hero("arrow-path"))
                            .accessibility_label(tr("Actualizar", "Refresh")),
                    )
                    .child(div().flex_1().truncate().child(v.caption()))
                    .child(button("escape", tr("Cerrar", "Close"), false));
                let mut files = col().id("diff-files").size_full().overflow_y_scroll();
                for (i, (path, k)) in v.files.iter().enumerate() {
                    let full_path = path.clone();
                    files = files.child(
                        div()
                            .id(("patchfile", i))
                            .flex_shrink_0()
                            .cursor_pointer()
                            .p_2()
                            .truncate()
                            .when(i == v.index, |s| s.bg(self.selection()))
                            .child(format!("{k}  {path}"))
                            .tooltip(move |w, cx| {
                                gpui_kit::component::tooltip::Tooltip::new(full_path.clone())
                                    .build(w, cx)
                            })
                            .on_click(cx.listener(move |this, _, _, cx| {
                                if let Some(Dialog::Diff(v)) =
                                    this.dialog.as_mut().or_else(|| this.desk.panel_mut())
                                {
                                    v.index = i;
                                    v.action("r");
                                    if let Some(tab) = this.current {
                                        v.reveal_selection(
                                            &mut this.workspace.tabs[tab].borrow_mut(),
                                        );
                                    }
                                    cx.notify()
                                }
                            })),
                    )
                }
                let patch = self.patch_editor(&v.patch, w, cx);
                let paths = div()
                    .relative()
                    .h_full()
                    .flex_shrink_0()
                    .w(px(self.desk.widths.diff))
                    .max_w(relative(0.75))
                    .child(files.border_r_1().border_color(rgb(EDGE)))
                    .child(self.edge(tabs::Edge::Diff));
                body.child(bar).child(
                    row()
                        .flex_1()
                        .min_h_0()
                        .min_w_0()
                        .w_full()
                        .child(paths)
                        .child(patch)
                        .on_drag_move(cx.listener(|this, e: &DragMoveEvent<tabs::Edge>, _, cx| {
                            if matches!(e.drag(cx), tabs::Edge::Diff) {
                                let x = f32::from(e.event.position.x - e.bounds.origin.x);
                                let max = f32::from(e.bounds.size.width) * 0.75;
                                this.desk.widths.diff = x.clamp(100., max.max(100.));
                                cx.notify();
                            }
                        })),
                )
            }
            Dialog::Git { form, name, email } => {
                let mut fields = col()
                    .max_w(px(580.))
                    .w_full()
                    .gap_3()
                    .child(div().text_xl().child("Git"))
                    .child(kicker(tr("Nombre", "Name")))
                    .child(Input::new(name))
                    .child(kicker(tr("Correo", "Email")))
                    .child(Input::new(email))
                    .child(
                        action_button("base")
                            .icon(hero("share"))
                            .label(format!("Base · {}", form.label()))
                            .on_click(cx.listener(|this, _, w, cx| {
                                this.dialog_key("base", false, w, cx);
                            })),
                    );
                if let Some(on) = form.enabled {
                    fields = fields.child(button(
                        "ssh",
                        if on { "GitHub SSH" } else { "GitHub HTTPS" },
                        on,
                    ))
                }
                fields = fields.child(kicker(form.error.clone())).child(
                    row()
                        .gap_2()
                        .child(button("escape", tr("Cancelar", "Cancel"), false))
                        .child(button("s", tr("Guardar", "Save"), true)),
                );
                body.child(
                    col()
                        .id("gitform")
                        .size_full()
                        .items_center()
                        .overflow_y_scroll()
                        .child(fields.flex_shrink_0()),
                )
            }
            Dialog::Plan { form, field, path } => {
                let mut files = row().gap_1().id("files").overflow_x_scroll();
                for (i, file) in form.files.iter().enumerate() {
                    files = files.child(
                        action_button(("remove", i))
                            .icon(hero("x-mark"))
                            .label(file.name().to_owned())
                            .on_click(cx.listener(move |this, _, _, cx| {
                                if let Some(Dialog::Plan { form, .. }) =
                                    this.dialog.as_mut().or_else(|| this.desk.panel_mut())
                                    && i < form.files.len()
                                {
                                    form.files.remove(i);
                                    cx.notify()
                                }
                            })),
                    )
                }
                body.capture_action(cx.listener(
                    |this, _: &gpui_kit::component::input::Paste, w, cx| {
                        if this.dialog_key("v", true, w, cx) {
                            cx.stop_propagation()
                        }
                    },
                ))
                .child(div().text_xl().child(form.title()))
                .child(kicker(if form.issue {
                    tr("Descripción", "Description")
                } else {
                    tr("Solo planificación", "Planning only")
                }))
                .child(
                    div()
                        .flex_1()
                        .min_h_0()
                        .w_full()
                        .child(Editor::new(field).size_full()),
                )
                .when_some(path.as_ref(), |s, input| s.child(Input::new(input)))
                .when(!form.files.is_empty(), |s| s.child(files.flex_shrink_0()))
                .when(!form.error.is_empty(), |s| {
                    s.child(kicker(form.error.clone()))
                })
                .child(
                    row()
                        .flex_wrap()
                        .flex_shrink_0()
                        .justify_end()
                        .gap_2()
                        .child(
                            button("o", tr("Adjuntar", "Attach"), false).icon(hero("paper-clip")),
                        )
                        .child(button("cancel-plan", tr("Cancelar", "Cancel"), false))
                        .child(
                            action_button("submit-plan")
                                .primary()
                                .children(icons::agent(form.tool))
                                .label(format!(
                                    "{} {}",
                                    tr("Enviar a", "Send to"),
                                    crate::clients::name(form.tool)
                                ))
                                .on_click(cx.listener(|this, _, w, cx| {
                                    this.dialog_key("s", true, w, cx);
                                })),
                        ),
                )
            }
            Dialog::Edit {
                draft,
                field,
                asking,
            } => {
                let mut bar = row().gap_2().justify_end();
                if *asking {
                    bar = bar
                        .child(tr("Cambios sin guardar", "Unsaved changes"))
                        .child(button(
                            "escape",
                            tr("Seguir editando", "Keep editing"),
                            true,
                        ))
                        .child(button("d", tr("Descartar", "Discard"), false))
                } else {
                    bar = bar
                        .child(button("escape", tr("Cancelar", "Cancel"), false))
                        .child(button("s", tr("Guardar", "Save"), true))
                }
                body.child(div().truncate().child(draft.path.display().to_string()))
                    .child(
                        Textarea::new(field)
                            .h(px((f32::from(w.viewport_size().height) - 168.).max(60.)))
                            .readonly(*asking),
                    )
                    .child(kicker(self.notice.clone()))
                    .child(bar)
            }
            Dialog::Merging(_) => body.child(tr(
                "Validando tareas y fusionando con Git…",
                "Validating tasks and merging with Git…",
            )),
            Dialog::MergeError(reason) => body
                .child(
                    div()
                        .text_xl()
                        .child(tr("No se pudo integrar la rama", "Could not merge branch")),
                )
                .child(
                    div()
                        .id("merge-error")
                        .flex_1()
                        .overflow_y_scroll()
                        .child(reason.clone()),
                )
                .child(button("escape", tr("Cerrar", "Close"), true)),
            Dialog::Conflicts(conflict) => {
                let tool = self.saved.agents.selected[3];
                let title = format!(
                    "{} · {} → {}",
                    tr("Conflictos de Git", "Git conflicts"),
                    conflict.branch,
                    conflict.target
                );
                let hint = tr(
                    "Cerrar deja el merge pendiente. Puedes resolverlo manualmente o cancelarlo con git merge --abort.",
                    "Closing leaves the merge in progress. Resolve it manually or run git merge --abort.",
                );
                let actions = row()
                    .gap_2()
                    .child(button("escape", tr("Cerrar", "Close"), false))
                    .when(!tool.is_empty(), |r| {
                        r.child(
                            action_button("resolve")
                                .primary()
                                .children(icons::agent(tool))
                                .label(format!(
                                    "{} {}",
                                    tr("Resolver con", "Resolve with"),
                                    crate::clients::name(tool)
                                ))
                                .on_click(cx.listener(|this, _, w, cx| {
                                    this.dialog_key("resolve", false, w, cx);
                                })),
                        )
                    });
                body.child(div().text_xl().child(title))
                    .child(kicker(conflict.folder.display().to_string()))
                    .child(
                        div()
                            .id("merge-files")
                            .flex_1()
                            .overflow_y_scroll()
                            .child(conflict.files.clone()),
                    )
                    .child(hint)
                    .child(kicker(self.notice.clone()))
                    .child(actions)
            }
            Dialog::Deleting(_) => body.child(tr(
                "Aplicando el borrado confirmado…",
                "Applying confirmed deletion…",
            )),
            Dialog::DeleteBlocked(reason) => body
                .child(
                    div()
                        .text_xl()
                        .child(tr("No se puede borrar", "Cannot delete")),
                )
                .child(div().flex_1().child(reason.clone()))
                .child(button("escape", tr("Cerrar", "Close"), true)),
            Dialog::Delete { request, confirm } => body
                .child(div().text_xl().child(if request.publishes() {
                    tr(
                        "Atención · Se publicará el borrado en main",
                        "Warning · Deletion will be pushed to main",
                    )
                } else {
                    tr("Confirmar borrado", "Confirm deletion")
                }))
                .child(
                    div()
                        .id("target")
                        .flex_1()
                        .overflow_y_scroll()
                        .child(request.detail.clone()),
                )
                .child(
                    row()
                        .gap_2()
                        .justify_end()
                        .child(button("escape", tr("Cancelar", "Cancel"), !*confirm))
                        .child(button("remove", request.label(), *confirm)),
                ),
        }
    }
}
