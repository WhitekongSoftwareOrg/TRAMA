use super::*;
use crate::{shell::Shell, workspace::Project};
use gpui_kit::component::input::{Editor, EditorState, LineDecoration, LineDecorationProvider};
use std::{cell::RefCell, collections::HashMap, rc::Rc, thread::JoinHandle};
use trama_core::edit::Draft;
pub(super) type Key = (String, PathBuf);

#[derive(Default)]
pub(super) struct Desks {
    pub active: Option<Key>,
    pub(super) global_order: Vec<String>,
    pub(super) project_order: HashMap<String, Vec<tabs::Tab>>,
    pub bases: Option<Vec<String>>,
    pub show_side: bool,
    pub compact: bool,
    pub(super) items: HashMap<Key, Desk>,
    pub(super) widths: tabs::Widths,
    pub(super) tree_focus: bool,
    pub(super) free: std::collections::HashSet<String>,
    pub(super) probe: Option<std::time::Instant>,

    explorer: HashMap<String, Key>,
    pub(super) patch: RefCell<Option<(String, Entity<EditorState>)>>,
}
#[derive(Default)]
pub(super) struct Desk {
    pub(super) files: Vec<viewer::View>,
    pub file: Option<usize>,
    docs: Vec<viewer::View>,
    doc: Option<usize>,
    pub(super) shells: Vec<(String, Shell)>,
    pub(super) selected: Option<usize>,
    tree: Option<crate::explorer::Explorer>,
    pub(super) update: Option<JoinHandle<(String, String, bool)>>,
    pub(super) due: Option<std::time::Instant>,
    pub(super) applying: bool,
    pub(super) branch: String,
    pub(super) status: String,
    review: bool,
    pub(super) order: Vec<tabs::Tab>,
    pub(super) panels: HashMap<tabs::Tab, Box<documents::Dialog>>,
    pub(super) panel: Option<tabs::Tab>,
    pub(super) started: bool,
    pub(super) development: Option<String>,
    launch_error: Option<String>,
    pub(super) confirming: bool,
}
fn key(p: &Project) -> Key {
    (
        p.id.clone(),
        p.worktree()
            .map(PathBuf::from)
            .or_else(|| p.catalog.current().map(|e| e.key.clone()))
            .unwrap_or_default(),
    )
}
impl Desks {
    pub(super) fn files_expanded(&self, p: &Project) -> bool {
        p.files.visible && (!self.compact || self.tree_focus)
    }
    pub fn current(&self) -> Option<&Desk> {
        self.items.get(self.active.as_ref()?)
    }
    pub(super) fn current_mut(&mut self) -> Option<&mut Desk> {
        self.items.get_mut(self.active.as_ref()?)
    }
    pub fn document(&self) -> Option<&viewer::View> {
        let d = self.current()?;
        d.docs.get(d.doc?)
    }
    pub fn shell_open(&self) -> bool {
        self.current()
            .is_some_and(|d| d.selected.is_some_and(|ix| d.shells[ix].0 == "Terminal"))
    }
    pub fn forget(&mut self, id: &str) {
        self.items.retain(|(owner, _), _| owner != id);
        self.explorer.remove(id);
        self.project_order.remove(id);
    }
    pub fn record(&mut self, p: &Project, label: String, mut shell: Shell) {
        if label != "Terminal" {
            shell.bottom = false;
        }
        let d = self.items.entry(key(p)).or_default();
        let index = d
            .shells
            .iter()
            .position(|(_, s)| s.name == shell.name)
            .unwrap_or_else(|| {
                d.shells.push((label, shell));
                d.shells.len() - 1
            });
        d.selected = Some(index);
        d.panel = None;
        d.file = None;
    }
    pub fn text_file(&mut self, p: &Project, v: viewer::View) -> Option<Entity<EditorState>> {
        let d = self.items.entry(key(p)).or_default();
        let index = d
            .files
            .iter()
            .position(|old| old.path == v.path)
            .unwrap_or_else(|| {
                d.files.push(v);
                d.files.len() - 1
            });
        d.panel = None;
        d.file = Some(index);
        d.selected = None;
        d.files[index].field.clone()
    }
    pub fn release(&mut self, cx: &App) -> bool {
        if let Some(d) = self.current_mut() {
            if d.docs.iter().chain(&d.files).any(|v| v.dirty(cx)) {
                return false;
            }
            d.docs.clear();
            d.doc = None
        }
        true
    }
    pub(super) fn buffer(&self) -> Option<&viewer::View> {
        let d = self.current()?;
        if let Some(index) = d.file {
            d.files.get(index)
        } else {
            self.document()
        }
    }
}
impl Desk {
    pub(super) fn has_drafts(&self, cx: &App) -> bool {
        self.docs
            .iter()
            .chain(&self.files)
            .any(|file| file.dirty(cx))
            || self.has_plan(cx)
    }
    pub(super) fn has_plan(&self, cx: &App) -> bool {
        self.panels.values().any(|dialog|matches!(dialog.as_ref(),documents::Dialog::Plan{form,field,..} if !form.files.is_empty() || !field.read(cx).value().is_empty()))
    }
}
impl Desktop {
    pub(super) fn poll_updates(&mut self) -> bool {
        let mut changed = false;
        for (owner, d) in &mut self.desk.items {
            if d.update.as_ref().is_some_and(JoinHandle::is_finished) {
                (d.branch, d.status, d.review) = d
                    .update
                    .take()
                    .unwrap()
                    .join()
                    .unwrap_or_else(|_| (String::new(), "⚠ Git".into(), false));
                d.review &= d.applying && self.desk.active.as_ref() == Some(owner);
                if d.applying {
                    d.applying = false;
                    for p in &self.workspace.tabs {
                        if p.borrow().id == owner.0 {
                            let mut tab = p.borrow_mut();
                            tab.reload();
                            tab.refresh_files();
                        }
                    }
                }
                changed = true
            }
        }
        if let Some(i) = self.current {
            let p = self.workspace.tabs[i].borrow();
            if p.is_project()
                && !p.files.original
                && p.worktree().is_some()
                && self.desk.files_expanded(&p)
                && self.desk.current().is_some_and(|d| {
                    d.update.is_none() && d.due.is_none_or(|t| t <= std::time::Instant::now())
                })
            {
                drop(p);
                self.check_spec(i, false);
                changed = true;
            }
        }
        changed
    }
    pub(super) fn check_spec(&mut self, i: usize, apply: bool) {
        let p = self.workspace.tabs[i].borrow();
        let Some(tree) = p.worktree().map(PathBuf::from) else {
            return;
        };
        let d = self.desk.items.entry(key(&p)).or_default();
        if d.update.is_some() {
            return;
        }
        let (project, db, en) = (p.path.clone(), p.database.clone(), p.english);
        d.applying = apply;
        d.due = Some(std::time::Instant::now() + Duration::from_secs(60));
        d.status = "…".into();
        let expected = d.branch.clone();
        d.update = Some(std::thread::spawn(move || {
            let ctx = match crate::differences::Context::from_paths(&project, &db, Some(&tree)) {
                Ok(ctx) if !ctx.branch.is_empty() => ctx,
                _ => return (String::new(), "⚠ Git · HEAD".into(), false),
            };
            let (status, review) =
                crate::base::sync_spec(&ctx, en, apply && ctx.branch == expected)
                    .unwrap_or_else(|e| (format!("⚠ {e}"), false));
            let review = review && ctx.branch == expected;
            (ctx.branch, status, review)
        }));
    }
    pub(super) fn prepare(&mut self, i: usize, w: &mut Window, cx: &mut Context<Self>) {
        if let Some(d) = self
            .desk
            .items
            .get_mut(&key(&self.workspace.tabs[i].borrow()))
            && std::mem::take(&mut d.review)
            && self.dialog.is_none()
            && self.prefs.is_none()
            && self.shortcuts.is_none()
        {
            // Defer until the project borrow used to find the desk has ended.
            cx.defer_in(w, move |this, w, cx| {
                if this.current == Some(i) && this.dialog.is_none() {
                    this.document_action("publish", w, cx);
                }
            });
        }
        if self.search.is_none() {
            self.find(w, cx);
            self.focus.focus(w, cx);
        }
        // Filtering the catalog must not replace a project session with a spec desk.
        if self.project_session_active() {
            return;
        }
        let mut p = self.workspace.tabs[i].borrow_mut();
        let k = key(&p);
        if self.desk.active.as_ref() != Some(&k) {
            if let Some(old) = self.desk.current_mut() {
                old.docs.retain(|v| v.dirty(cx));
                old.doc = None;
            }
            self.desk.tree_focus = false;
            self.terminal = None;
            if self.desk.explorer.get(&p.id) != Some(&k) {
                if let Some(old) = self.desk.explorer.insert(p.id.clone(), k.clone()) {
                    self.desk.items.entry(old).or_default().tree =
                        Some(std::mem::take(&mut p.files));
                }
                let saved = self.desk.items.entry(k.clone()).or_default().tree.take();
                if let Some(tree) = saved {
                    p.files = tree;
                } else if p.catalog.current().is_some() {
                    p.files.visible = true;
                }
                self.tree_version.borrow_mut().0.clear();
            }
            self.desk.active = Some(k.clone());
            let d = self.desk.items.entry(k.clone()).or_default();
            if d.development.is_none() && p.worktree().is_some() {
                match crate::clients::development(&p, &mut self.workspace.profile) {
                    Ok(previous) => {
                        d.started = previous.is_some();
                        d.development = previous.and_then(|session| session.live);
                    }
                    Err(e) => self.notice = e.to_string(),
                }
            }
            let header = if let Some(ix) = d.file {
                name(&d.files[ix].path)
            } else {
                p.label()
            };
            w.set_window_title(&format!("{header} — Trama"));
            if let Some(panel) = d.panel.as_ref().and_then(|id| d.panels.get(id)) {
                w.set_window_title(tabs::panel_title(panel, p.english));
            }
            if let Some(ix) = d.selected {
                let shell = &d.shells[ix].1;
                self.bottom = shell.bottom;
                match pty::Panel::attach(shell) {
                    Ok(panel) => self.terminal = Some(panel),
                    Err(e) => {
                        self.notice = e.to_string();
                        d.selected = None
                    }
                }
            }
        }
        if p.files.visible
            && p.files.root
                != if p.files.original {
                    &p.path
                } else {
                    p.editor_root()
                }
        {
            p.refresh_files()
        }
        let d = self.desk.items.entry(k).or_default();
        d.doc = None;
        if let Some(doc) = p.catalog.read()
            && p.closing.is_none()
        {
            let index = d.docs.iter().position(|v| v.path == doc.path);
            if let Some(index) = index {
                let v = &d.docs[index];
                if v.source == doc.text || v.dirty(cx) {
                    d.doc = Some(index);
                    return;
                }
                d.docs.remove(index);
            }
            let draft = Draft::open(&p.catalog, p.editor_root()).ok();
            d.doc = Some(d.docs.len());
            d.docs.push(viewer::View::document(doc, draft, w, cx))
        }
    }
    pub(super) fn content(&mut self, w: &mut Window, cx: &mut Context<Self>) {
        self.terminal = None;
        self.desk.tree_focus = false;
        if let Some(i) = self.current {
            let mut p = self.workspace.tabs[i].borrow_mut();
            if self.desk.compact {
                p.files.visible = false;
            }
            w.set_window_title(&format!("{} — Trama", p.label()));
        }
        if let Some(d) = self.desk.current_mut() {
            d.file = None;
            d.selected = None;
            d.panel = None
        }
        self.focus.focus(w, cx);
        cx.notify()
    }
    pub(super) fn file_tab(&mut self, index: usize, w: &mut Window, cx: &mut Context<Self>) {
        self.content(w, cx);
        let Some(d) = self.desk.current_mut() else {
            return;
        };
        d.file = Some(index);
        let v = &d.files[index];
        w.set_window_title(&format!("{} — Trama", name(&v.path)));
        if v.editor() {
            v.field.as_ref().unwrap().update(cx, |f, cx| f.focus(w, cx))
        }
    }
    pub(super) fn shell_tab(&mut self, index: usize, w: &mut Window, cx: &mut Context<Self>) {
        self.content(w, cx);
        let Some(d) = self.desk.current_mut() else {
            return;
        };
        let shell = &d.shells[index].1;
        match pty::Panel::attach(shell) {
            Ok(panel) => {
                self.terminal = Some(panel);
                self.bottom = shell.bottom;
                d.selected = Some(index)
            }
            Err(e) => self.notice = e.to_string(),
        }
    }
    fn session_actions(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let tr = |a, b| self.workspace.tr(a, b);
        row()
            .id("session-actions")
            .gap_1()
            .max_w(relative(0.65))
            .overflow_x_scroll()
            .child(
                action_button("free")
                    .small()
                    .ghost()
                    .icon(hero("plus"))
                    .label(tr("Sesión libre", "Free session"))
                    .on_click(cx.listener(|this, _, w, cx| this.free_session(w, cx))),
            )
            .child(
                action_button("issue")
                    .small()
                    .ghost()
                    .icon(hero("bug-ant"))
                    .label(tr("Resolver incidencia", "Resolve issue"))
                    .on_click(cx.listener(|this, _, w, cx| this.document_action("issue", w, cx))),
            )
    }
    fn with_activity_button(&self, bar: Div, cx: &mut Context<Self>) -> Div {
        if self.desk.compact {
            bar.child(
                action_button("activity")
                    .small()
                    .ghost()
                    .icon(hero("bars-3"))
                    .accessibility_label(self.workspace.tr("Actividad", "Activity"))
                    .on_click(cx.listener(|this, _, _, cx| {
                        this.desk.show_side = true;
                        cx.notify()
                    })),
            )
        } else {
            bar
        }
    }
    pub(super) fn project_bar(&self, i: usize, cx: &mut Context<Self>) -> Option<Div> {
        let sessions = self.desk.project_tabs(&self.workspace, i);
        if sessions.is_empty() {
            return None;
        }
        Some(
            self.with_activity_button(row(), cx)
                .w_full()
                .h(px(39.))
                .flex_shrink_0()
                .bg(rgb(PANEL))
                .border_b_1()
                .border_color(rgb(EDGE))
                .px_2()
                .gap_1()
                .child(self.tab_strip(sessions, true, cx))
                .child(self.session_actions(cx)),
        )
    }
    pub(super) fn inner_bar(&self, i: usize, has_sessions: bool, cx: &mut Context<Self>) -> Div {
        let p = self.workspace.tabs[i].borrow();
        let tr = |a, b| p.tr(a, b);
        let d = self.desk.current().unwrap();
        let mut bar = row()
            .gap_1()
            .px_2()
            .h(px(39.))
            .flex_shrink_0()
            .bg(rgb(PANEL));
        if !has_sessions {
            bar = self.with_activity_button(bar, cx);
        }
        if let Some(entry) = p.catalog.current() {
            bar = bar.child(self.spec_link(
                entry.title.clone(),
                self.alerts.tools_for(&p, Some(entry)),
                cx,
            ));
        }
        let tabs = row()
            .id("inner-tabs")
            .flex_1()
            .min_w_0()
            .h_full()
            .gap_1()
            .overflow_x_scroll()
            .child(self.strip(i, cx));
        let bar = bar.child(tabs);
        let bar = if has_sessions {
            bar
        } else {
            bar.child(self.session_actions(cx))
        };
        let mut out = col()
            .flex_shrink_0()
            .border_b_1()
            .border_color(rgb(EDGE))
            .child(bar);
        if let Some(error) = &d.launch_error {
            out = out.child(
                row()
                    .bg(rgb(0x49252e))
                    .px_3()
                    .py_1()
                    .child(
                        div()
                            .flex_1()
                            .min_w_0()
                            .text_sm()
                            .text_color(rgb(0xffc7cf))
                            .child(error.clone()),
                    )
                    .when(d.started && d.development.is_none(), |row| {
                        row.child(
                            action_button("restart-development")
                                .small()
                                .label(tr("Iniciar nuevo desarrollo", "Start new development"))
                                .on_click(cx.listener(|this, _, w, cx| this.develop(true, w, cx))),
                        )
                    })
                    .child(
                        action_button("dismiss-error")
                            .ghost()
                            .icon(hero("x-mark"))
                            .accessibility_label(tr("Cerrar", "Close"))
                            .on_click(cx.listener(|this, _, _, cx| {
                                if let Some(d) = this.desk.current_mut() {
                                    d.launch_error = None;
                                }
                                cx.notify()
                            })),
                    ),
            );
        }
        out
    }
    pub(super) fn develop(&mut self, restart: bool, w: &mut Window, cx: &mut Context<Self>) {
        let Some(i) = self.current else { return };
        let mut p = self.workspace.tabs[i].borrow_mut();
        if let Some(d) = self.desk.current_mut() {
            d.launch_error = None;
        }
        match crate::clients::open_development(
            &p,
            &mut self.workspace.profile,
            self.saved.agents.selected[2],
            restart,
        )
        .and_then(|(s, tool)| Ok((pty::Panel::attach(&s)?, s, tool)))
        {
            Ok((panel, s, tool)) => {
                self.bottom = false;
                self.terminal = Some(panel);
                self.focus.focus(w, cx);
                p.reload();
                let session = s.name.clone();
                self.desk.record(&p, crate::clients::name(&tool).into(), s);
                let d = self.desk.items.entry(key(&p)).or_default();
                d.started = true;
                d.development = Some(session);
                self.desk.tree_focus = false;
                self.notice.clear()
            }
            Err(e) => {
                let reason = e
                    .to_string()
                    .split_whitespace()
                    .collect::<Vec<_>>()
                    .join(" ");
                let message = format!(
                    "{} · {}",
                    p.tr("No se pudo abrir el agente", "Could not open agent"),
                    reason.chars().take(360).collect::<String>()
                );
                self.desk.items.entry(key(&p)).or_default().launch_error = Some(message);
            }
        }
        cx.notify()
    }
}

struct Marks(Vec<u8>);
impl LineDecorationProvider for Marks {
    fn has_gutter_icons(&self) -> bool {
        true
    }
    fn line_decorations(&self, rows: std::ops::Range<usize>, _: &App) -> Vec<LineDecoration> {
        rows.filter_map(|row| {
            let (bg, fg, icon) = match self.0.get(row)? {
                b'+' => (0x16412f, 0x71d6ad, "hero/plus.svg"),
                b'-' => (0x49252e, 0xff8995, "hero/minus.svg"),
                b'@' => (0x1b3550, 0x80bfff, "hero/code-bracket.svg"),
                _ => return None,
            };
            Some(
                LineDecoration::new(row)
                    .with_background(rgb(bg).into())
                    .with_gutter_icon(icon, rgb(fg).into()),
            )
        })
        .collect()
    }
}
impl Desktop {
    pub(super) fn scroll_patch(&self, k: &str, cx: &mut Context<Self>) {
        if let Some((_, editor)) = &*self.desk.patch.borrow() {
            editor.update(cx, |field, cx| {
                field.scroll_by_y_f64(if k == "pageup" { -195. } else { 195. }, cx)
            });
        }
    }
    pub(super) fn patch_editor(&self, patch: &str, w: &mut Window, cx: &mut Context<Self>) -> Div {
        let mut cache = self.desk.patch.borrow_mut();
        if cache.as_ref().is_none_or(|(s, _)| s != patch) {
            let marks = Marks(
                patch
                    .lines()
                    .map(|l| {
                        if l.starts_with("--- ") || l.starts_with("+++ ") {
                            b'@'
                        } else {
                            l.bytes().next().unwrap_or_default()
                        }
                    })
                    .collect(),
            );
            let state = cx.new(|cx| {
                EditorState::new(w, cx)
                    .line_number(true)
                    .default_value(patch.to_owned())
            });
            state.update(cx, |field, cx| {
                field.create_line_decorations_collection(Rc::new(marks), cx);
            });
            *cache = Some((patch.to_owned(), state));
        }
        div().flex_1().min_w_0().h_full().child(
            Editor::new(&cache.as_ref().unwrap().1)
                .readonly(true)
                .size_full(),
        )
    }
    pub(super) fn file_pane(&self, cx: &mut Context<Self>) -> Div {
        let v = self.desk.buffer().unwrap();
        let body = col().flex_1().min_w_0().min_h_0().p_3();
        if v.field.is_some() {
            body.child(self.buffer(v, cx))
        } else {
            v.render(body, self.workspace.english, cx)
        }
    }
    pub(super) fn buffer(&self, v: &viewer::View, cx: &mut Context<Self>) -> Div {
        let t = |a, b| self.workspace.tr(a, b);
        let button = |key: &'static str, label: &'static str| {
            action_button(key)
                .small()
                .compact()
                .label(label)
                .on_click(cx.listener(move |this, _, w, cx| {
                    this.edit_key(key, true, w, cx);
                }))
        };
        let mut bar = row()
            .gap_2()
            .flex_shrink_0()
            .child(kicker(name(&v.path)))
            .child(div().flex_1());
        if v.editor() {
            bar = bar.child(button("s", t("Guardar", "Save")));
            if v.asking {
                bar = bar
                    .child(button("d", t("Descartar", "Discard")))
                    .child(button("escape", t("Volver", "Back")))
            } else if v.dirty(cx) {
                bar = bar.child(button("escape", t("Cancelar", "Cancel")))
            }
        } else {
            bar = bar.child(kicker(t("Solo lectura", "Read only")))
        }
        if self.desk.current().is_some_and(|d| d.file.is_some()) && !v.asking {
            bar = bar.child(button("w", t("Cerrar", "Close")))
        }
        col()
            .flex_1()
            .min_h_0()
            .gap_1()
            .child(bar.id("buffer-controls").overflow_x_scroll())
            .when(v.asking, |b| {
                b.child(kicker(t("Cambios sin guardar", "Unsaved changes")))
            })
            .when(!v.error.is_empty(), |b| b.child(v.error.clone()))
            .child(
                div().flex_1().min_h_0().child(
                    Editor::new(v.field.as_ref().unwrap())
                        .readonly(!v.editor())
                        .size_full(),
                ),
            )
    }
    pub(super) fn edit_key(
        &mut self,
        k: &str,
        ctrl: bool,
        w: &mut Window,
        cx: &mut Context<Self>,
    ) -> bool {
        let Some(i) = self.current else { return false };
        let Some(d) = self.desk.current_mut() else {
            return false;
        };
        let v = if let Some(index) = d.file {
            d.files.get_mut(index)
        } else {
            d.doc.and_then(|idx| d.docs.get_mut(idx))
        };
        let Some(v) = v else { return false };
        let Some(done) = v.key(k, ctrl, w, cx, self.workspace.english) else {
            return false;
        };
        if done {
            let mut p = self.workspace.tabs[i].borrow_mut();
            if k == "s" && ctrl {
                p.reload();
                let root = if v.path.starts_with(p.editor_root()) {
                    p.editor_root()
                } else {
                    &p.path
                };
                v.saved(root, cx);
                if d.file.is_none()
                    && let Some(doc) = p.catalog.read()
                    && doc.path == v.path
                {
                    v.source = doc.text.clone()
                }
                self.notice = p.tr("Guardado", "Saved").into();
                cx.notify();
                return true;
            }
            if let Some(ix) = d.file.take() {
                d.files.remove(ix);
                if p.files.visible || self.desk.compact {
                    p.files.visible = true;
                    p.refresh_files();
                    self.desk.tree_focus = true
                }
            } else if let Some(ix) = d.doc.take() {
                d.docs.remove(ix);
            }

            w.set_window_title(&format!("{} — Trama", p.label()));
            self.focus.focus(w, cx);
        }
        cx.notify();
        true
    }
    pub(super) fn pending(
        &mut self,
        project: Option<usize>,
        w: &mut Window,
        cx: &mut Context<Self>,
    ) -> bool {
        let id = project.map(|i| self.workspace.tabs[i].borrow().id.clone());
        if self
            .desk
            .items
            .iter()
            .any(|((key, _), d)| id.as_ref().is_none_or(|id| id == key) && d.has_plan(cx))
        {
            self.notice = self
                .workspace
                .tr(
                    "Hay un borrador de Modificar. Envíalo o cierra su pestaña primero.",
                    "A Modify draft is open. Submit it or close its tab first.",
                )
                .into();
            cx.notify();
            return true;
        }
        let found = self.desk.items.iter_mut().find_map(|((key, _), d)| {
            if id.as_ref().is_some_and(|id| id != key) {
                return None;
            }
            for (files, selected) in [(&mut d.docs, &mut d.doc), (&mut d.files, &mut d.file)] {
                if let Some(ix) = files.iter().position(|v| v.dirty(cx)) {
                    *selected = None;
                    return Some((key.clone(), files.remove(ix)));
                }
            }
            None
        });
        let Some((id, mut view)) = found else {
            return false;
        };
        view.asking = true;
        let dest = self.workspace.tabs.iter().position(|p| p.borrow().id == id);
        self.switch(dest, w, cx);
        w.set_window_title(&format!("{} — Trama", name(&view.path)));
        self.dialog = Some(documents::Dialog::File(Box::new(view)));
        cx.notify();
        true
    }
    pub(super) fn editor_input(
        &mut self,
        k: &str,
        ctrl: bool,
        alt: bool,
        w: &mut Window,
        cx: &mut Context<Self>,
    ) -> Option<bool> {
        if self.terminal.is_some() && !self.bottom
            || self.current.is_none()
            || self.desk.panel().is_some()
        {
            return None;
        }
        let v = self.desk.buffer()?;
        let file = self.desk.current()?.file.is_some();
        if v.field.is_none() {
            if self.desk.tree_focus {
                return None;
            }
            if matches!(k, "escape" | "space") || ctrl && k == "w" {
                return Some(self.edit_key(k, ctrl, w, cx));
            }
            return None;
        }
        let focus = v.field.as_ref()?.read(cx).focus_handle(cx).is_focused(w);
        if self.desk.tree_focus && !focus {
            return None;
        }
        if k == "f10" && v.dirty(cx) {
            if !v.asking {
                self.edit_key("escape", false, w, cx);
            }
            return Some(true);
        }
        if k == "f10" || (ctrl && matches!(k, "t" | "o" | "pageup" | "pagedown" | "n" | "f")) || alt
        {
            return None;
        }
        if self.terminal.is_some() && !focus {
            return None;
        }
        if ctrl && (k == "s" || k == "d" && v.asking || k == "w" && file)
            || k == "escape" && (focus || file || v.asking)
        {
            return Some(self.edit_key(k, ctrl, w, cx));
        }
        if focus && !matches!(k, "f2" | "f4" | "f5" | "f7" | "f8" | "f9") {
            return Some(false);
        }
        None
    }
}

#[cfg(test)]
mod tests {
    use super::{Desks, Filter, Shell, Workspace, key};
    #[test]
    fn planning_desks_follow_their_worktrees_before_and_after_documents()
    -> trama_storage::Result<()> {
        use std::fs;
        use trama_core::catalog::Kind;
        let tmp = tempfile::tempdir()?;
        let project = tmp.path().join("project");
        let old = project.join("openspec/changes/old");
        fs::create_dir_all(&old)?;
        fs::write(old.join("proposal.md"), "# Old")?;
        let mut app = Workspace::new(
            trama_storage::Profile::open(&tmp.path().join("data"))?,
            project.clone(),
        )?;
        app.open(project.clone())?;
        let mut p = app.tabs[0].borrow_mut();
        let mut desks = Desks::default();
        let shell = |name: &str| Shell {
            name: name.into(),
            server: "test".into(),
            bottom: false,
        };
        p.catalog.search(Filter::Changes, "old".into());
        desks.record(&p, "Terminal".into(), shell("old"));
        let old_key = key(&p);

        // Dos envíos sin salida del agente, sin documentos y con la lista filtrada.
        for name in ["first", "second"] {
            let root = tmp.path().join(name);
            fs::create_dir_all(root.join("openspec/changes"))?;
            app.profile.transaction(|tx| {
                tx.execute(
                    "INSERT INTO branches (name,project,origin,folder) VALUES (?,?,'',?)",
                    rusqlite::params![format!("spec/{name}"), project.to_str(), root.to_str()],
                )?;
                Ok(())
            })?;
            assert!(p.select_plan(&root));
            assert_eq!(p.catalog.current().unwrap().kind, Kind::Draft);
            assert_eq!(key(&p), (p.id.clone(), root.clone()));
            desks.record(&p, "Nueva".into(), shell(name));
            p.reload();
            assert_eq!(p.worktree(), Some(root.as_path()));
        }
        assert_eq!(desks.items.len(), 3);
        assert_eq!(desks.items[&old_key].shells.len(), 1);
        assert_eq!(desks.items[&old_key].shells[0].1.name, "old");

        // La primera propuesta no roba el foco. La segunda cambia de clave sin perder la sesión.
        let selected = key(&p);
        for name in ["first", "second"] {
            let change = tmp.path().join(name).join("openspec/changes").join(name);
            fs::create_dir_all(&change)?;
            fs::write(change.join("proposal.md"), name)?;
            p.reload();
            assert_eq!(key(&p), selected);
            assert_eq!(desks.items[&key(&p)].shells[0].1.name, "second");
        }
        assert_eq!(p.catalog.read().unwrap().text, "second");
        for name in ["old", "first", "second"] {
            let ix = p
                .catalog
                .position(&project.join("openspec/changes").join(name))
                .unwrap();
            p.catalog.select(ix);
            assert_eq!(desks.items[&key(&p)].shells[0].1.name, name);
        }
        assert!(!p.select_plan(&tmp.path().join("missing")));
        Ok(())
    }
}
