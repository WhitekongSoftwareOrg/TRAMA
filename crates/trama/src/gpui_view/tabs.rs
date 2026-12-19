use super::desk::Desks;
use super::documents::Dialog;
use super::*;
use gpui_kit::component::menu::{ContextMenuExt, PopupMenuItem};
use gpui_kit::component::resizable::{HandleEdge, resize_handle};
use std::time::Instant;

#[derive(Clone, Copy)]
pub(super) enum Edge {
    Activity,
    Files,
    Diff,
    Progress,
    Services,
}
impl Render for Edge {
    fn render(&mut self, _: &mut Window, _: &mut Context<Self>) -> impl IntoElement {
        div()
    }
}
pub(super) struct Widths {
    pub left: f32,
    pub files: f32,
    pub diff: f32,
    pub right: f32,
    pub services: f32,
}
impl Default for Widths {
    fn default() -> Self {
        Self {
            left: 316.,
            files: 252.,
            diff: 250.,
            right: 248.,
            services: 384.,
        }
    }
}
impl Widths {
    pub fn service_limit(w: f32) -> f32 {
        (w - 540.).max(264.)
    }
    pub fn service_width(&self, w: f32) -> f32 {
        if w < 820. {
            w
        } else {
            self.services.clamp(264., Self::service_limit(w))
        }
    }
    pub fn set(&mut self, key: &str, cols: u64) {
        let n = cols as f32;
        match key {
            "services" => self.services = n * 12.,
            "left" => self.left = n * 10.,
            "right" => self.right = n * 10.,
            "files" => self.files = n * 10.,
            _ => (),
        }
    }

    pub fn fit(&mut self, w: f32) {
        if w < 760. {
            return;
        }
        self.left = self.left.clamp(276., (w - 515.).max(276.));
        self.right = self.right.clamp(176., (w - self.left - 321.).max(176.));
        self.files = self.files.clamp(200., (w - self.left - 290.).max(200.))
    }
}
#[derive(Clone, PartialEq, Eq, Hash, Debug)]
pub(super) enum Tab {
    Document,
    File(PathBuf),
    Shell(String),
    ProjectSession(String),
    Modify,
    Diff,
}
#[derive(Clone)]
struct DragTab {
    source: Tab,
    label: String,
    owner: desk::Key,
}
impl Render for DragTab {
    fn render(&mut self, _: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        div()
            .bg(Theme::global(cx).colors.list_active)
            .text_color(rgb(0xffffff))
            .px_3()
            .py_2()
            .rounded_md()
            .child(self.label.clone())
    }
}
pub(super) fn panel_title(d: &Dialog, en: bool) -> &'static str {
    match d {
        Dialog::Plan { form, .. } => form.title(),
        _ if en => "Differences",
        _ => "Diferencias",
    }
}
const SCOPES: &str = "project_free_sessions";
impl Desks {
    fn is_project_session(&self, s: &crate::sessions::Session) -> bool {
        s.mode == "issue" || (s.mode == "free" && self.free.contains(&s.shell.name))
    }
    pub(super) fn project_tabs(&self, app: &Workspace, i: usize) -> Vec<(Tab, String)> {
        let p = app.tabs[i].borrow();
        let mut tabs = vec![];
        for tab in &app.tabs {
            let tab = tab.borrow();
            let Some(s) = &tab.session else { continue };
            if s.folder != p.path || !self.is_project_session(s) {
                continue;
            }
            let kind = if s.mode == "issue" {
                p.tr("Incidencia", "Issue")
            } else {
                p.tr("Libre", "Free")
            };
            tabs.push((
                Tab::ProjectSession(s.shell.name.clone()),
                format!("{kind} · {}", crate::clients::name(&s.tool)),
            ));
        }
        tabs
    }
    pub(super) fn restore(app: &mut Workspace) -> Self {
        let mut desks = Self::default();
        for key in ["left", "right", "files", "services"] {
            if let Some(cols) = app.profile.settings().get(key).and_then(|v| v.as_u64()) {
                desks.widths.set(key, cols);
            }
        }
        let scopes = app
            .profile
            .settings()
            .get(SCOPES)
            .and_then(|v| v.as_array());
        let mut roots = vec![];
        for tab in &app.tabs {
            let tab = tab.borrow();
            let Some(s) = &tab.session else { continue };
            if s.mode == "free" && scopes.is_some_and(|v| v.iter().any(|id| id == &s.shell.name)) {
                desks.free.insert(s.shell.name.clone());
            }
            if desks.is_project_session(s) {
                roots.push(s.folder.clone())
            }
        }
        for root in roots {
            let _ = app.open(root);
        }
        desks
    }
    pub(super) fn panel(&self) -> Option<&Dialog> {
        let d = self.current()?;
        d.panels.get(d.panel.as_ref()?).map(Box::as_ref)
    }
    pub(super) fn panel_mut(&mut self) -> Option<&mut Dialog> {
        let d = self.current_mut()?;
        d.panels.get_mut(d.panel.as_ref()?).map(Box::as_mut)
    }
    pub(super) fn show_panel(&mut self, id: Tab, dialog: Dialog) {
        if let Some(d) = self.current_mut() {
            d.panels.insert(id.clone(), Box::new(dialog));
            d.panel = Some(id);
            d.selected = None;
            d.file = None;
            d.confirming = false;
            self.tree_focus = false
        }
    }
}
impl Desktop {
    pub(super) fn edge(&self, edge: Edge) -> impl IntoElement {
        let id = match edge {
            Edge::Activity => "activity-edge",
            Edge::Progress => "progress-edge",
            Edge::Services => "services-edge",
            Edge::Files => "files-edge",
            Edge::Diff => "diff-edge",
        };
        resize_handle(id, Axis::Horizontal)
            .inside(if matches!(edge, Edge::Progress | Edge::Services) {
                HandleEdge::Leading
            } else {
                HandleEdge::Trailing
            })
            .on_drag(edge, |edge, _, _, cx| cx.new(|_| *edge))
    }
    pub(super) fn resize_side(
        &mut self,
        e: &DragMoveEvent<Edge>,
        w: &mut Window,
        cx: &mut Context<Self>,
    ) {
        let x = f32::from(e.event.position.x);
        let width = f32::from(w.viewport_size().width);
        let dims = &mut self.desk.widths;
        match e.drag(cx) {
            Edge::Services => {
                let cols = ((width - x) / 12.)
                    .round()
                    .clamp(22., (Widths::service_limit(width) / 12.).floor())
                    as u64;
                dims.set("services", cols);
                self.service_drag = Some(cols);
            }
            Edge::Activity => dims.left = x,
            Edge::Files => dims.files = x - dims.left,
            Edge::Diff => return, // Measured inside the diff pane.
            Edge::Progress => dims.right = width - x,
        }
        dims.fit(width);
        cx.notify();
    }
    pub(super) fn owner_of(&self, i: usize) -> Option<usize> {
        let tab = self.workspace.tabs.get(i)?.borrow();
        let s = tab.session.as_ref()?;
        if !self.desk.is_project_session(s) {
            return None;
        }
        self.workspace.tabs.iter().position(|t| {
            let p = t.borrow();
            p.is_project() && p.path == s.folder
        })
    }
    pub(super) fn remember_free(&mut self, i: usize) {
        if let Some(s) = &self.workspace.tabs[i].borrow().session {
            self.desk.free.insert(s.shell.name.clone());
        }
        self.save_scope()
    }
    fn save_scope(&mut self) {
        let mut settings = self.workspace.profile.settings().clone();
        settings.insert(SCOPES.into(), serde_json::json!(&self.desk.free));
        if let Err(e) = self.workspace.profile.save(settings) {
            self.notice = e.to_string()
        }
    }
    pub(super) fn project_session(&mut self, i: usize, w: &mut Window, cx: &mut Context<Self>) {
        self.content(w, cx);
        self.desk.show_side = false;
        let p = self.workspace.tabs[i].borrow();
        if let Some(s) = &p.session {
            match pty::Panel::attach(&s.shell) {
                Ok(panel) => {
                    self.bottom = false;
                    self.terminal = Some(panel);
                    w.set_window_title(&format!("{} — Trama", s.label()));
                }
                Err(e) => self.notice = e.to_string(),
            }
        }
        cx.notify()
    }
    fn session_index(&self, name: &str) -> Option<usize> {
        self.workspace.tabs.iter().position(|t| {
            t.borrow()
                .session
                .as_ref()
                .is_some_and(|s| s.shell.name == name)
        })
    }
    pub(super) fn poll_desk(&mut self, cx: &mut Context<Self>) -> bool {
        let mut changed = false;
        for (key, d) in &mut self.desk.items {
            for (ix, file) in d.files.iter_mut().enumerate() {
                if self.desk.active.as_ref() == Some(key)
                    && d.file == Some(ix)
                    && self.dialog.is_none()
                {
                    changed |= file.tick(cx)
                } else {
                    file.pause()
                }
            }
        }
        if self
            .desk
            .probe
            .is_none_or(|t| t.elapsed() >= Duration::from_secs(2))
        {
            self.desk.probe = Some(Instant::now());
            let tracked = self
                .desk
                .items
                .values()
                .filter_map(|d| d.development.clone())
                .collect::<Vec<_>>();
            if !tracked.is_empty() {
                let server = self.workspace.profile.server.clone();
                let path = self.workspace.profile.home.join("trama.db");
                cx.spawn(async move |this, cx| {
                    let ended = cx
                        .background_executor()
                        .spawn(async move {
                            let Ok(db) = rusqlite::Connection::open_with_flags(
                                path,
                                rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY,
                            ) else {
                                return vec![];
                            };
                            tracked
                                .into_iter()
                                .filter(|n| {
                                    matches!(crate::clients::alive(&db, &server, n), Ok(false))
                                })
                                .collect::<Vec<_>>()
                        })
                        .await;
                    if !ended.is_empty() {
                        let _ = this.update(cx, |this, cx| {
                            for d in this.desk.items.values_mut() {
                                if d.development
                                    .as_ref()
                                    .is_some_and(|name| ended.contains(name))
                                {
                                    d.development = None
                                }
                            }
                            cx.notify()
                        });
                    }
                })
                .detach();
            }
        }
        changed
    }
    pub(super) fn project_session_active(&self) -> bool {
        self.terminal.as_ref().is_some_and(|t| {
            self.session_index(&t.name)
                .and_then(|i| self.owner_of(i))
                .is_some()
        })
    }
    fn active_tab(&self) -> Option<Tab> {
        let d = self.desk.current()?;
        if let Some(t) = &self.terminal {
            return Some(if self.project_session_active() {
                Tab::ProjectSession(t.name.clone())
            } else {
                Tab::Shell(t.name.clone())
            });
        }
        if let Some(id) = &d.panel {
            return Some(id.clone());
        }
        Some(
            d.file
                .map_or(Tab::Document, |ix| Tab::File(d.files[ix].path.clone())),
        )
    }
    pub(super) fn spec_link(
        &self,
        title: String,
        agents: Vec<&str>,
        cx: &mut Context<Self>,
    ) -> impl IntoElement {
        let active = self.active_tab() == Some(Tab::Document);
        let colors = &Theme::global(cx).colors;
        let hover = colors.button_primary_hover;
        let foreground = colors.primary_foreground;
        row()
            .id("spec-link")
            .h(px(32.))
            .max_w(relative(0.55))
            .flex_shrink_0()
            .px_3()
            .gap_2()
            .cursor_pointer()
            .border_1()
            .border_color(colors.primary)
            .bg(if active {
                colors.primary
            } else {
                colors.list_active
            })
            .text_color(if active {
                colors.primary_foreground
            } else {
                colors.primary
            })
            .when(!active, |link| {
                link.hover(move |s| s.bg(hover).text_color(foreground))
            })
            .when(agents.is_empty(), |s| {
                s.child(hero("document-text").size(px(16.)).flex_shrink_0())
            })
            .children(agents.into_iter().filter_map(icons::agent))
            .child(
                div()
                    .id("spec-title")
                    .min_w_0()
                    .overflow_x_scroll()
                    .whitespace_nowrap()
                    .text_sm()
                    .child(title),
            )
            .on_click(cx.listener(|this, _, w, cx| this.content(w, cx)))
    }
    pub(super) fn strip(&self, i: usize, cx: &mut Context<Self>) -> Div {
        let d = self.desk.current().unwrap();
        let p = self.workspace.tabs[i].borrow();
        let mut all = vec![];
        for (ix, (label, s)) in d.shells.iter().enumerate() {
            all.push((Tab::Shell(s.name.clone()), format!("{label} · {}", ix + 1)))
        }
        for v in &d.files {
            all.push((
                Tab::File(v.path.clone()),
                format!("{}{}", if v.dirty(cx) { "● " } else { "" }, name(&v.path)),
            ))
        }
        for panel in [Tab::Modify, Tab::Diff] {
            if let Some(dialog) = d.panels.get(&panel) {
                all.push((panel, panel_title(dialog, p.english).into()))
            }
        }
        self.tab_strip(all, false, cx)
    }
    pub(super) fn tab_strip(
        &self,
        mut all: Vec<(Tab, String)>,
        project: bool,
        cx: &mut Context<Self>,
    ) -> Div {
        let owner = self.desk.active.as_ref().unwrap();
        let order = if project {
            self.desk.project_order.get(&owner.0)
        } else {
            Some(&self.desk.current().unwrap().order)
        };
        if let Some(order) = order {
            all.sort_by_key(|(id, _)| order.iter().position(|t| t == id).unwrap_or(usize::MAX));
        }
        let active = self.active_tab();
        let ids = all.iter().map(|(id, _)| id.clone()).collect::<Vec<_>>();
        let mut strip = row().flex_1().min_w_0().h_full().items_end();
        for (ix, (id, label)) in all.into_iter().enumerate() {
            let select = id.clone();
            let close = id.clone();
            let over = id.clone();
            let order = ids.clone();
            let chosen = active.as_ref() == Some(&id);
            let drag = DragTab {
                owner: owner.clone(),
                source: id.clone(),
                label: label.clone(),
            };
            let target = Target::Inner(drag.owner.clone(), id.clone(), ids.clone());
            let icon = match &id {
                Tab::Shell(name) | Tab::ProjectSession(name) => {
                    self.alerts.session_tool(name).and_then(icons::agent)
                }
                _ => None,
            };
            let element = row()
                .id((if project { "project-session" } else { "inner" }, ix))
                .h(px(36.))
                .flex_shrink_0()
                .items_end()
                .border_t_2()
                .border_color(rgb(if chosen { self.palette().2 } else { EDGE }))
                .child(
                    KitTab::new()
                        .folder()
                        .when_some(icon, |t, icon| t.prefix(icon))
                        .selected(chosen)
                        .cursor_pointer()
                        .child(div().max_w(px(152.)).truncate().text_sm().child(label))
                        .child(
                            div()
                                .id((
                                    if project {
                                        "dismiss-session"
                                    } else {
                                        "dismiss"
                                    },
                                    ix,
                                ))
                                .rounded_sm()
                                .px_1()
                                .text_sm()
                                .hover(|s| s.bg(rgb(0x475569)))
                                .child(hero("x-mark").size(px(12.)))
                                .on_click(cx.listener(move |this, _, w, cx| {
                                    cx.stop_propagation();
                                    this.close_inner(&close, w, cx)
                                })),
                        )
                        .on_click(
                            cx.listener(move |this, _, w, cx| this.select_inner(&select, w, cx)),
                        )
                        .on_drag(drag, |drag, _, _, cx| cx.new(|_| drag.clone())),
                )
                .drag_over::<DragTab>(|s, _, _, cx| s.bg(Theme::global(cx).colors.list_active))
                .on_drop(cx.listener(move |this, drag: &DragTab, _, cx| {
                    if this.desk.active.as_ref() != Some(&drag.owner) {
                        return;
                    }
                    let mut order = order.clone();
                    if let Some(from) = order.iter().position(|id| id == &drag.source)
                        && let Some(to) = order.iter().position(|id| id == &over)
                    {
                        let item = order.remove(from);
                        order.insert(to, item);
                        if project {
                            this.desk.project_order.insert(drag.owner.0.clone(), order);
                        } else if let Some(d) = this.desk.current_mut() {
                            d.order = order;
                        }
                        cx.notify()
                    }
                }));
            strip = strip.child(self.tab_menu(element, target, cx));
        }
        div()
            .flex_1()
            .min_w(px(if ids.is_empty() { 0. } else { 128. }))
            .h_full()
            .child(
                strip
                    .id(if project { "project-tabs" } else { "open-tabs" })
                    .overflow_x_scroll(),
            )
    }
    pub(super) fn select_inner(&mut self, id: &Tab, w: &mut Window, cx: &mut Context<Self>) {
        let Some(d) = self.desk.current() else { return };
        match id {
            Tab::Document => self.content(w, cx),
            Tab::File(path) => {
                if let Some(ix) = d.files.iter().position(|v| &v.path == path) {
                    self.file_tab(ix, w, cx)
                }
            }
            Tab::Shell(name) => {
                if let Some(ix) = d.shells.iter().position(|(_, s)| s.name == *name) {
                    self.shell_tab(ix, w, cx)
                }
            }
            Tab::ProjectSession(name) => {
                if let Some(ix) = self.session_index(name) {
                    self.project_session(ix, w, cx)
                }
            }
            Tab::Modify | Tab::Diff => {
                self.content(w, cx);
                let d = self.desk.current_mut().unwrap();
                if let Some(panel) = d.panels.get(id) {
                    d.panel = Some(id.clone());
                    w.set_window_title(panel_title(panel, self.workspace.english));
                    if let Dialog::Plan { field, .. } = panel.as_ref() {
                        field.update(cx, |f, cx| f.focus(w, cx))
                    }
                }
            }
        }
    }
    pub(super) fn close_active(&mut self, w: &mut Window, cx: &mut Context<Self>) -> bool {
        let Some(id) = self.active_tab() else {
            return false;
        };
        if id == Tab::Document {
            // Consume Ctrl+W on the specification before it can close the project.
            return self
                .current
                .is_some_and(|i| self.workspace.tabs[i].borrow().catalog.current().is_some());
        }
        self.close_inner(&id, w, cx);
        true
    }
    fn close_inner(&mut self, id: &Tab, w: &mut Window, cx: &mut Context<Self>) {
        let active = self.active_tab().as_ref() == Some(id);
        let Some(d) = self.desk.current_mut() else {
            return;
        };
        match id {
            Tab::Document => return,
            Tab::File(path) => {
                let Some(ix) = d.files.iter().position(|v| &v.path == path) else {
                    return;
                };
                if active || d.files[ix].dirty(cx) {
                    self.file_tab(ix, w, cx);
                    self.edit_key("w", true, w, cx);
                    return;
                }
                d.files.remove(ix);
                if let Some(j) = d.file {
                    d.file = (j != ix).then(|| j - usize::from(j > ix))
                }
            }
            Tab::Shell(name) => {
                let Some(ix) = d.shells.iter().position(|(_, s)| s.name == *name) else {
                    return;
                };
                d.shells.remove(ix);
                if let Some(j) = d.selected {
                    d.selected = (j != ix).then(|| j - usize::from(j > ix))
                }
            }
            Tab::ProjectSession(name) => {
                if let Some(ix) = self.session_index(name) {
                    if let Err(e) = self.workspace.close_session(ix) {
                        self.notice = e.to_string();
                        cx.notify();
                        return;
                    }
                    self.workspace.tabs.remove(ix);
                    for i in [&mut self.current, &mut self.last].into_iter().flatten() {
                        if *i > ix {
                            *i -= 1
                        }
                    }
                    if self.desk.free.remove(name) {
                        self.save_scope();
                    }
                }
            }
            Tab::Modify | Tab::Diff => {
                if let Some(dialog) = d.panels.get_mut(id)
                    && let Dialog::Plan { form, field, .. } = dialog.as_mut()
                    && (!field.read(cx).value().is_empty() || !form.files.is_empty())
                    && !d.confirming
                {
                    form.error = self
                        .workspace
                        .tr(
                            "Vuelve a pulsar Cerrar para descartar el borrador",
                            "Click Close again to discard the draft",
                        )
                        .into();
                    d.confirming = true;
                    self.select_inner(id, w, cx);
                    return;
                }
                d.panels.remove(id);
            }
        }
        if active {
            self.content(w, cx)
        }
        cx.notify()
    }
}

#[derive(Clone)]
enum Target {
    Global(String),
    Inner(desk::Key, Tab, Vec<Tab>),
}
#[derive(Clone)]
struct GlobalDrag(String, String);
impl Render for GlobalDrag {
    fn render(&mut self, _: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        div()
            .bg(Theme::global(cx).colors.list_active)
            .text_color(rgb(0xffffff))
            .px_3()
            .py_2()
            .rounded_md()
            .child(self.1.clone())
    }
}
impl Desktop {
    pub(super) fn global_tabs(&self) -> Vec<usize> {
        let mut tabs = (0..self.workspace.tabs.len())
            .filter(|i| self.owner_of(*i).is_none())
            .collect::<Vec<_>>();
        tabs.sort_by_key(|i| {
            self.desk
                .global_order
                .iter()
                .position(|id| *id == self.workspace.tabs[*i].borrow().id)
                .unwrap_or(usize::MAX)
        });
        tabs
    }
    pub(super) fn global_tab(&self, i: usize, cx: &mut Context<Self>) -> impl IntoElement {
        let p = self.workspace.tabs[i].borrow();
        let id = p.id.clone();
        let over = id.clone();
        let label = p.label();
        let tools = if let Some(session) = &p.session {
            vec![session.tool.as_str()]
        } else if p.is_project() {
            self.alerts.tools_for(&p, None)
        } else {
            Vec::new()
        };
        let tab = row()
            .id(("global", i))
            .flex_shrink_0()
            .cursor_pointer()
            .h(px(36.))
            .border_t_2()
            .border_color(rgb(if self.current == Some(i) {
                self.palette().2
            } else {
                EDGE
            }))
            .child(
                KitTab::new()
                    .selected(self.current == Some(i))
                    .when(!tools.is_empty(), |t| {
                        t.prefix(
                            row()
                                .gap_1()
                                .children(tools.into_iter().filter_map(icons::agent)),
                        )
                    })
                    .cursor_pointer()
                    .label(label.clone())
                    .suffix(
                        div()
                            .id(("close", i))
                            .px_2()
                            .rounded_sm()
                            .hover(|s| s.bg(rgb(0x475569)))
                            .child(hero("x-mark").size(px(12.)))
                            .on_click(cx.listener(move |this, _, w, cx| {
                                cx.stop_propagation();
                                this.close(i, w, cx)
                            })),
                    )
                    .on_click(cx.listener(move |this, _, w, cx| this.switch(Some(i), w, cx)))
                    .on_drag(GlobalDrag(id.clone(), label), |drag, _, _, cx| {
                        cx.new(|_| drag.clone())
                    }),
            )
            .drag_over::<GlobalDrag>(|s, _, _, cx| s.bg(Theme::global(cx).colors.list_active))
            .on_drop(cx.listener(move |this, drag: &GlobalDrag, _, cx| {
                let mut order = this
                    .global_tabs()
                    .iter()
                    .map(|j| this.workspace.tabs[*j].borrow().id.clone())
                    .collect::<Vec<_>>();
                if let Some(from) = order.iter().position(|id| *id == drag.0)
                    && let Some(to) = order.iter().position(|id| *id == over)
                {
                    let moved = order.remove(from);
                    order.insert(to, moved);
                    this.desk.global_order = order;
                    cx.notify()
                }
            }));
        self.tab_menu(tab, Target::Global(id), cx)
    }
    fn tab_menu(
        &self,
        element: Stateful<Div>,
        target: Target,
        cx: &mut Context<Self>,
    ) -> impl IntoElement {
        let tr = |a, b| self.workspace.tr(a, b);
        let close = tr("Cerrar pestaña", "Close tab");
        let others = tr("Cerrar otras", "Close others");
        let path = match &target {
            Target::Global(id) => self.workspace.tabs.iter().find_map(|tab| {
                let p = tab.borrow();
                (p.id == *id && p.is_project()).then(|| {
                    (
                        tr("Abrir ruta del proyecto", "Open project folder"),
                        p.path.clone(),
                    )
                })
            }),
            Target::Inner(_, Tab::File(path), _) => path.parent().map(|dir| {
                (
                    tr("Abrir ruta del archivo", "Open containing folder"),
                    dir.to_owned(),
                )
            }),
            _ => None,
        };
        let owner = cx.weak_entity();
        let middle = target.clone();
        element
            .on_mouse_down(
                MouseButton::Middle,
                cx.listener(move |this, _, w, cx| {
                    cx.stop_propagation();
                    this.close_target(&middle, false, w, cx)
                }),
            )
            .context_menu(move |mut menu, _, _| {
                for (title, all) in [(close, false), (others, true)] {
                    let owner = owner.clone();
                    let target = target.clone();
                    menu = menu.item(PopupMenuItem::new(title).on_click(move |_, w, cx| {
                        let _ = owner.update(cx, |this, cx| this.close_target(&target, all, w, cx));
                    }));
                }
                if let Some((title, path)) = &path {
                    let path = path.clone();
                    let owner = owner.clone();
                    menu = menu.separator().item(PopupMenuItem::new(*title).on_click(
                        move |_, _, cx| {
                            let path = path.clone();
                            let owner = owner.clone();
                            cx.spawn(async move |cx| {
                                let ok = cx
                                    .background_executor()
                                    .spawn(async move {
                                        path.is_dir()
                                            && std::process::Command::new("xdg-open")
                                                .arg(path)
                                                .status()
                                                .is_ok_and(|s| s.success())
                                    })
                                    .await;
                                if !ok {
                                    let _ = owner.update(cx, |this, cx| {
                                        this.notice = this
                                            .workspace
                                            .tr(
                                                "No se pudo abrir la carpeta",
                                                "Could not open folder",
                                            )
                                            .into();
                                        cx.notify()
                                    });
                                }
                            })
                            .detach()
                        },
                    ));
                }
                menu
            })
    }
    fn close_target(
        &mut self,
        target: &Target,
        others: bool,
        w: &mut Window,
        cx: &mut Context<Self>,
    ) {
        let mut skipped = false;
        match target {
            Target::Global(id) => {
                let Some(i) = self
                    .workspace
                    .tabs
                    .iter()
                    .position(|t| t.borrow().id == *id)
                else {
                    return;
                };
                if !others {
                    self.close(i, w, cx);
                    return;
                }
                self.switch(Some(i), w, cx);
                let mut visible = self.global_tabs();
                visible.sort_unstable();
                for j in visible.into_iter().rev().filter(|j| *j != i) {
                    let key = self.workspace.tabs[j].borrow().id.clone();
                    if self
                        .desk
                        .items
                        .iter()
                        .any(|((k, _), d)| *k == key && d.has_drafts(cx))
                    {
                        skipped = true;
                        continue;
                    }
                    self.close(j, w, cx);
                }
            }
            Target::Inner(owner, id, tabs) => {
                if self.desk.active.as_ref() != Some(owner) {
                    return;
                }
                if !others {
                    self.close_inner(id, w, cx);
                    return;
                }
                self.select_inner(id, w, cx);
                for tab in tabs.iter().filter(|t| *t != id) {
                    let Some(d) = self.desk.current() else { return };
                    if match tab {
                        Tab::File(path) => d.files.iter().any(|v| v.path == *path && v.dirty(cx)),
                        Tab::Modify => d.has_plan(cx),
                        _ => false,
                    } {
                        skipped = true;
                        continue;
                    }
                    self.close_inner(tab, w, cx)
                }
            }
        }
        if skipped {
            self.notice = self
                .workspace
                .tr(
                    "Se conservaron las pestañas con borradores",
                    "Tabs with drafts were kept",
                )
                .into();
        }
        cx.notify()
    }
}

#[cfg(test)]
mod tests {
    use super::{Desks, SCOPES, Tab, Workspace};
    use crate::shell::Shell;

    #[test]
    fn project_bar_tracks_only_local_free_sessions_and_issues() -> trama_storage::Result<()> {
        let tmp = tempfile::tempdir()?;
        let project = tmp.path().join("project");
        let other = tmp.path().join("other");
        std::fs::create_dir_all(&project)?;
        std::fs::create_dir_all(&other)?;
        let mut app = Workspace::new(
            trama_storage::Profile::open(&tmp.path().join("data"))?,
            project.clone(),
        )?;
        let mut settings = app.profile.settings().clone();
        settings.insert(SCOPES.into(), serde_json::json!(["cx-local"]));
        app.profile.save(settings)?;
        for (name, mode, path) in [
            ("cx-global", "free", &project),
            ("cx-local", "free", &project),
            ("cx-issue", "issue", &project),
            ("cx-other", "issue", &other),
        ] {
            let shell = Shell {
                name: name.into(),
                server: "test".into(),
                bottom: false,
            };
            app.session_tab(shell, "codex", mode, path);
        }
        let desks = Desks::restore(&mut app);
        let sessions = |app: &Workspace, path: &std::path::Path| {
            let i = app
                .tabs
                .iter()
                .position(|tab| tab.borrow().is_project() && tab.borrow().path == path)
                .unwrap();
            desks
                .project_tabs(app, i)
                .into_iter()
                .map(|(tab, _)| tab)
                .collect::<Vec<_>>()
        };
        let local = Tab::ProjectSession("cx-local".into());
        let issue = Tab::ProjectSession("cx-issue".into());
        assert_eq!(sessions(&app, &project), [local, issue.clone()]);
        app.tabs.remove(1);
        assert_eq!(sessions(&app, &project), [issue]);
        app.tabs.remove(1);
        assert!(sessions(&app, &project).is_empty());
        assert_eq!(
            sessions(&app, &other),
            [Tab::ProjectSession("cx-other".into())]
        );
        Ok(())
    }
}
