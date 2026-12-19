//! Ventana en evaluación. Comparte proyectos, catálogo, perfil y sesiones con Ratatui.
mod agent_ui;
mod catalog;
mod graph;
mod home;
mod icons;
mod ribbon;
mod shortcuts;
use icons::hero;
mod desk;
mod tabs;
mod viewer;
use gpui_kit::component::{
    Selectable, Sizable,
    tab::{Tab as KitTab, TabBar},
    tree::TreeState,
};
mod documents;
mod preferences;
mod projects;
pub(crate) mod pty;
use crate::{
    Workspace,
    folders::{Folders, name},
};
use gpui_kit::{
    component::{
        Theme, ThemeMode,
        button::{Button, ButtonVariants},
        input::{Input, InputEvent, InputState},
    },
    prelude::*,
    *,
};
use std::{path::PathBuf, time::Duration};
use trama_core::catalog::Filter;
use trama_storage::Result;

const PANEL: u32 = 0x171d24;
const EDGE: u32 = 0x2a343e;

const MUTED: u32 = 0xa0afbd;
fn action_button(id: impl Into<ElementId>) -> Button {
    Button::new(id).cursor_pointer()
}

fn brand() -> impl IntoElement {
    use std::sync::{Arc, LazyLock};
    static LOGO: LazyLock<Arc<Image>> = LazyLock::new(|| {
        Arc::new(Image::from_bytes(
            ImageFormat::Svg,
            include_bytes!("../../../desktop/trama.svg").to_vec(),
        ))
    });
    img(LOGO.clone()).size(px(30.)).flex_shrink_0()
}

pub fn run(workspace: Workspace) -> Result<()> {
    gpui_kit::application()
        .with_assets(icons::Assets)
        .run(move |cx| {
            gpui_kit::init(cx);
            Theme::change(ThemeMode::Dark, None, cx);
            cx.on_window_closed(|cx, _| {
                if cx.windows().is_empty() {
                    cx.quit()
                }
            })
            .detach();
            let bounds = Bounds::centered(None, size(px(1080.), px(730.)), cx);
            let options = WindowOptions {
                window_bounds: Some(WindowBounds::Windowed(bounds)),
                titlebar: Some(TitlebarOptions {
                    title: Some("Trama".into()),
                    ..Default::default()
                }),
                app_id: Some("trama".into()),
                ..Default::default()
            };
            let open = gpui_kit::open_window(options, cx, move |window, cx| {
                cx.new(|cx| Desktop::new(workspace, window, cx))
            });
            cx.spawn(async move |cx| {
                if let Err(err) = open.await {
                    eprintln!("Trama · {err}");
                    cx.update(|cx| cx.quit())
                }
            })
            .detach();
        });
    Ok(())
}

struct Desktop {
    tree: Entity<TreeState>,
    tree_version: std::cell::RefCell<(String, u64)>,
    connections: crate::connections::Connections,
    web: Option<crate::web::Web>,
    web_request: Option<String>,
    control: Option<crate::agent::control::Control>,
    activity: std::cell::RefCell<crate::activity::Map>,
    alerts: crate::sessions::alerts::Alerts,
    services: crate::services::Panel,
    right_scroll: ScrollHandle,
    service_scroll: ScrollHandle,
    service_drag: Option<u64>,
    conversations: crate::sessions::History,
    dialog: Option<documents::Dialog>,
    free_focus: Option<FocusHandle>,
    search: Option<Entity<InputState>>,
    desk: desk::Desks,
    prefs: Option<preferences::Preferences>,
    saved: crate::settings::Settings,
    bottom: bool,
    home: home::Home,
    landscape: Option<preferences::Landscape>,
    workspace: Workspace,
    folders: Folders,
    input: Entity<InputState>,
    shortcuts: Option<FocusHandle>,
    focus: FocusHandle,
    current: Option<usize>,
    last: Option<usize>,
    clipboard: crate::planning::TerminalClipboard,
    terminal: Option<pty::Panel>,
    cloning: Option<projects::CloneDialog>,
    notice: String,
}
impl Desktop {
    fn new(workspace: Workspace, window: &mut Window, cx: &mut Context<Self>) -> Self {
        let mut workspace = workspace;
        let desk = desk::Desks::restore(&mut workspace);
        let owner = cx.weak_entity();
        window.on_window_should_close(cx, move |w, cx| {
            owner
                .update(cx, |this, cx| {
                    if this.shortcuts.is_some() {
                        this.close_shortcuts(w, cx);
                        return false;
                    }
                    if this.dialog.is_none() {
                        if this.prefs.is_some() {
                            this.pref_key("f10", false, w, cx);
                            return false;
                        }
                        return !this.pending(None, w, cx);
                    }
                    this.dialog_key("f10", false, w, cx);
                    false
                })
                .unwrap_or(true)
        });
        let mut folders = Folders::new(workspace.cwd.clone());
        let _ = folders.filter();
        let input = cx.new(|cx| {
            InputState::new(window, cx).placeholder(workspace.tr(
                "Buscar una carpeta o pegar una ruta",
                "Find a folder or paste a path",
            ))
        });
        let focus = cx.focus_handle();
        cx.subscribe_in(&input, window, |this, field, event: &InputEvent, _, cx| {
            if matches!(event, InputEvent::Change) && this.current.is_none() {
                this.folders.query = field.read(cx).value().to_string();
                this.home.reveal();
                this.filter();
                cx.notify()
            }
        })
        .detach();
        input.update(cx, |field, cx| field.focus(window, cx));
        cx.spawn(async move |weak, cx| {
            loop {
                cx.background_executor()
                    .timer(Duration::from_millis(40))
                    .await;
                if weak
                    .update(cx, |this, cx| {
                        let mut changed = (this.current.is_none() && this.landscape.as_mut().is_some_and(|s|s.tick(cx))) | this.conversations.poll() | this.home.history.poll()
                            | this.services.poll()
                            | this.alerts.tick(
                                &this.workspace,
                                this.terminal.as_ref().map(|p| p.name.as_str()),
                            );
                        changed |= this.alerts.has_action()
                            || matches!(this.dialog, Some(documents::Dialog::Connections));
                        if let Some(documents::Dialog::File(view)) = &mut this.dialog {
                            changed |= view.tick(cx)
                        }
                        if let Some(web) = &this.web {
                            let reference = web.pending();
                            changed |= this.web_request != reference || web.connected();
                            this.web_request = reference;
                        }
                        if let Some(c) = &mut this.control {
                            use documents::Dialog;
                            c.desktop = true;
                            c.sections.clear();
                            if this.desk.items.values().any(|d| d.has_drafts(cx)) {
                                c.sections.push("unsaved")
                            }
                            if this.terminal.is_some() {
                                c.sections.push("terminal")
                            }
                            if this.cloning.is_some() {
                                c.sections.push("clone")
                            }
                            if this.prefs.is_some() {
                                c.sections.push("settings")
                            }
                            if let Some(dialog) = &this.dialog {
                                c.sections.push(match dialog {
                                    Dialog::Connections => "connections",
                                    Dialog::Progress(_) => "progress",
                                    Dialog::Services => "services",
                                    Dialog::Sessions(_) => "sessions",
                                    Dialog::Free(_) => "free",
                                    Dialog::Diff(_) => "diff",
                                    Dialog::Git { .. } => "git",
                                    Dialog::Publication(_) => "publication",
                                    Dialog::Plan { .. } => "plan",
                                    _ => "dialog",
                                })
                            }
                            c.plan_files = match &this.dialog {
                                Some(Dialog::Plan {
                                    form, path: None, ..
                                }) if this.shortcuts.is_none() && this.web_request.is_none() => {
                                    Some(form.files.len())
                                }
                                _ => None,
                            };
                            c.all_ports = this.services.all;
                            changed |= c.tick(
                                &mut this.workspace,
                                this.current,
                                this.dialog.is_some()
                                    || this.shortcuts.is_some()
                                    || this.prefs.is_some()
                                    || this.cloning.is_some(),
                            );
                        }
                        for tab in &this.workspace.tabs {
                            changed |= tab.borrow_mut().check_base(false)
                        }
                        if let Some(i) = this.current {
                            let mut p = this.workspace.tabs[i].borrow_mut();
                            let searching = !p.catalog.query.is_empty();
                            changed |= p.poll_snapshot(true);
                            if searching && p.catalog.query.is_empty() {
                                this.search = None;
                            }
                            if let Some(documents::Dialog::Progress(view)) = &mut this.dialog {
                                p.monitor.tree_visible = true;
                                if changed {
                                    view.update(&p)
                                }
                            }
                        }
                        if matches!(&this.dialog,Some(documents::Dialog::Deleting(job)) if job.is_finished())
                            || matches!(&this.dialog,Some(documents::Dialog::Merging(job)) if job.is_finished()){
                            changed=true;
                        }
                        changed |= this.poll_updates();
                        changed |= this.poll_desk(cx);
                        if let Some(panel) = &mut this.terminal {
                            match panel.poll() {
                                Some(updated) => changed |= updated,
                                None => {
                                    this.terminal = None;
                                    changed = true
                                }
                            }
                        }
                        if changed || this.cloning.as_ref().is_some_and(|d| d.form.busy()) {
                            cx.notify()
                        }
                    })
                    .is_err()
                {
                    break;
                }
            }
        })
        .detach();
        let home = home::Home::new(&workspace, &input, window, cx);
        Self {
            tree: cx.new(|cx| TreeState::new(cx)),
            tree_version: Default::default(),
            connections: Default::default(),
            web: crate::web::Web::start().ok(),
            web_request: None,
            control: crate::agent::control::Control::start(&workspace).ok(),
            activity: Default::default(),
            alerts: Default::default(),
            services: Default::default(),
            right_scroll: ScrollHandle::new(),
            service_scroll: ScrollHandle::new(),
            service_drag: None,
            landscape: None,
            conversations: Default::default(),
            dialog: None,
            free_focus: None,
            search: None,
            desk,
            shortcuts: None,
            prefs: None,
            saved: crate::settings::Settings::load(workspace.profile.settings()),
            bottom: false,
            home,
            workspace,
            folders,
            input,
            focus,
            current: None,
            last: None,
            clipboard: Default::default(),
            terminal: None,
            cloning: None,
            notice: String::new(),
        }
    }
    fn jobs_tab(&mut self, w: &mut Window, cx: &mut Context<Self>) {
        let i = self.workspace.jobs_tab(self.current);
        self.switch(Some(i), w, cx)
    }
    fn schedule(&mut self, w: &mut Window, cx: &mut Context<Self>) {
        if let Some(i) = self.current {
            match crate::jobs::view::start(&mut self.workspace, i) {
                Ok(j) => self.switch(Some(j), w, cx),
                Err(e) => self.notice = e.to_string(),
            }
        }
    }
    fn filter(&mut self) {
        self.home.folders.scroll_to_item(0);
        self.notice = self
            .folders
            .filter()
            .err()
            .map(|e| e.to_string())
            .unwrap_or_default();
    }
    fn browse(&mut self, path: PathBuf, window: &mut Window, cx: &mut Context<Self>) {
        if let Err(e) = self.folders.navigate(&path) {
            self.notice = e.to_string()
        } else {
            self.notice.clear();
            self.home.folders.scroll_to_item(0);
            self.input.update(cx, |input, cx| {
                input.set_value("", window, cx);
                input.focus(window, cx)
            });
        }
        cx.notify();
    }
    fn choose(&mut self, path: PathBuf, window: &mut Window, cx: &mut Context<Self>) {
        match self.workspace.open(path) {
            Ok(i) => self.switch(Some(i), window, cx),
            Err(e) => {
                self.notice = e.to_string();
                cx.notify()
            }
        }
    }
    fn switch(&mut self, index: Option<usize>, window: &mut Window, cx: &mut Context<Self>) {
        if let Some(i) = index
            && let Some(owner) = self.owner_of(i)
        {
            if self.current != Some(owner) {
                self.switch(Some(owner), window, cx);
                self.prepare(owner, window, cx)
            }
            self.project_session(i, window, cx);
            return;
        }
        self.terminal = None;
        self.desk.active = None;
        self.desk.tree_focus = false;
        self.desk.show_side = false;
        self.notice.clear();
        self.cloning = None;
        self.search = None;
        self.desk.bases = None;

        self.current = index;
        if let Some(i) = index {
            self.last = index;
            if let Some(s) = &self.workspace.tabs[i].borrow().session {
                self.bottom = false;
                match pty::Panel::attach(&s.shell) {
                    Ok(panel) => self.terminal = Some(panel),
                    Err(e) => self.notice = e.to_string(),
                }
            }
            window.set_window_title(&format!(
                "{} — Trama",
                self.workspace.tabs[i].borrow().label()
            ));
            self.focus.focus(window, cx);
        } else {
            self.home.history.refresh(&self.workspace);
            self.home.refresh_projects(&self.workspace);
            window.set_window_title("Trama");
            self.folders.invalidate();
            self.browse(self.folders.base.clone(), window, cx);
        }
        cx.notify();
    }
    fn close(&mut self, i: usize, window: &mut Window, cx: &mut Context<Self>) {
        if self.pending(Some(i), window, cx) {
            return;
        }
        if let Err(e) = self.workspace.close_session(i) {
            self.notice = e.to_string();
            cx.notify();
            return;
        }
        self.desk.forget(&self.workspace.tabs[i].borrow().id);
        self.workspace.tabs.remove(i);
        self.after_close(i, window, cx)
    }
    fn after_close(&mut self, i: usize, window: &mut Window, cx: &mut Context<Self>) {
        let len = self.workspace.tabs.len();
        let adjust = |id: usize| {
            if len == 0 {
                None
            } else {
                Some((id - usize::from(i < id)).min(len - 1))
            }
        };
        self.last = self.last.and_then(adjust);
        self.switch(self.current.and_then(adjust), window, cx);
    }
    fn toggle(&mut self, window: &mut Window, cx: &mut Context<Self>) {
        let Some(i) = self.current else { return };
        if self.terminal.is_some() && self.desk.shell_open() {
            self.content(window, cx);
            return;
        }
        {
            let folder = self.workspace.tabs[i].borrow().editor_root().to_owned();
            match self
                .workspace
                .shell(&folder)
                .and_then(|shell| Ok((pty::Panel::attach(&shell)?, shell)))
            {
                Ok((panel, shell)) => {
                    let mut p = self.workspace.tabs[i].borrow_mut();
                    p.files.visible = false;
                    self.desk.record(&p, "Terminal".into(), shell);
                    self.notice.clear();
                    self.bottom = self.saved.bottom;
                    self.terminal = Some(panel)
                }
                Err(error) => self.notice = error.to_string(),
            }
        }
        self.focus.focus(window, cx);
        cx.notify();
    }
    fn key(&mut self, event: &KeyDownEvent, window: &mut Window, cx: &mut Context<Self>) {
        let k = &event.keystroke;
        let ctrl = k.modifiers.control;
        let key = k.key.as_str();
        if let Some(reference) = &self.web_request
            && let Some(web) = &self.web
        {
            if key == "escape" || ctrl && matches!(key, "y" | "enter") {
                web.decide(reference, key != "escape");
                cx.notify()
            }
            cx.stop_propagation();
            return;
        }
        if let Some(c) = &mut self.control
            && c.prompt(self.workspace.english).is_some()
        {
            if key == "escape" || ctrl && key == "enter" {
                c.decide(&mut self.workspace, key == "enter");
                cx.notify()
            }
            cx.stop_propagation();
            return;
        }
        if self.shortcuts.is_some() {
            if matches!(key, "escape" | "f10") {
                self.close_shortcuts(window, cx)
            }
            cx.stop_propagation();
            return;
        }
        if let Some(c) = &mut self.control
            && (c.panel.is_some()
                || ctrl
                    && key == "g"
                    && self.dialog.is_none()
                    && self.prefs.is_none()
                    && self.cloning.is_none())
        {
            c.access_view(
                &self.workspace,
                if key == "f10" { "escape" } else { key },
                false,
            );
            if c.panel.is_some() {
                window.set_window_title(self.workspace.tr("Acceso de agentes", "Agent access"));
                self.focus.focus(window, cx)
            } else if let Some(i) = self.current {
                window.set_window_title(&format!(
                    "{} — Trama",
                    self.workspace.tabs[i].borrow().label()
                ))
            } else {
                window.set_window_title("Trama");
                self.input.update(cx, |field, cx| field.focus(window, cx));
            }
            cx.stop_propagation();
            cx.notify();
            return;
        }
        if self.dialog.is_none() && self.prefs.is_none() && self.cloning.is_none() {
            if self.desk.show_side && key == "escape" {
                self.desk.show_side = false;
                self.focus.focus(window, cx);
                cx.notify();
                cx.stop_propagation();
                return;
            }
            if self
                .search
                .as_ref()
                .is_some_and(|f| f.read(cx).focus_handle(cx).is_focused(window))
                && !matches!(key, "f10" | "f9" | "f7" | "f5" | "f8" | "f4" | "f2")
                && !k.modifiers.alt
                && !(ctrl
                    && matches!(
                        key,
                        "y" | "f" | "t" | "o" | "w" | "n" | "pageup" | "pagedown"
                    ))
            {
                if matches!(key, "escape" | "enter") {
                    if key == "escape" {
                        self.search = None;
                        let mut p = self.workspace.tabs[self.current.unwrap()].borrow_mut();
                        let filter = p.catalog.filter;
                        p.catalog.search(filter, String::new())
                    }
                    self.focus.focus(window, cx);
                    cx.notify();
                    cx.stop_propagation()
                }
                return;
            }
            if key == "escape" && self.desk.bases.take().is_some() {
                cx.stop_propagation();
                cx.notify();
                return;
            }
            if ctrl && key == "w" && self.close_active(window, cx) {
                cx.stop_propagation();
                return;
            }
            if self.desk.panel().is_some()
                && !self.desk.tree_focus
                && !matches!(key, "f2" | "f7" | "f5" | "f9")
                && !(ctrl && matches!(key, "t" | "pageup" | "pagedown" | "n" | "f"))
            {
                if self.dialog_key(key, ctrl, window, cx) {
                    cx.stop_propagation()
                }
                return;
            }
            if let Some(stop) = self.editor_input(key, ctrl, k.modifiers.alt, window, cx) {
                if stop {
                    cx.stop_propagation()
                }
                return;
            }
        }
        let free = self
            .current
            .is_some_and(|i| !self.workspace.tabs[i].borrow().is_project());
        match key {
            _ if self.dialog.is_some() => {
                if !self.dialog_key(key, ctrl, window, cx) {
                    return;
                }
            }
            "g" if !free && self.prefs.is_some() && self.current.is_some() => {
                self.document_action("git", window, cx)
            }
            _ if self.prefs.is_some() => self.pref_key(key, ctrl, window, cx),
            "f9" if self.cloning.is_none() => self.preferences(window, cx),
            "f10" => {
                if self.pending(None, window, cx) {
                    cx.stop_propagation();
                    return;
                }
                self.terminal = None;
                window.remove_window()
            }
            _ if self.cloning.is_some() => match key {
                "escape" => self.dismiss_to_workspace(window, cx),
                "enter" => self.start_clone(cx),
                _ => return,
            },
            "f11" => {
                if !k.modifiers.shift
                    && let Some(id) = self.alerts.priority()
                {
                    self.open_alert(id, window, cx)
                } else {
                    self.alert_dialog(window, cx)
                }
            }
            "j" if k.modifiers.alt => self.jobs_tab(window, cx),
            "c" if k.modifiers.alt => self.connections_view(window, cx),
            "f12" => {
                self.services.show(self.workspace.english);
                self.dialog = Some(documents::Dialog::Services);
                window.set_window_title("…");
                self.focus.focus(window, cx)
            }
            "f3" => self.conversations_dialog(window, cx),
            "n" if ctrl => self.free_session(window, cx),
            "f2" | "f4" | "f5" | "f7" | "f8" if free => return,
            "o" if ctrl && k.modifiers.shift => self.clone_dialog(window, cx),
            "f4" => self.document_action("progress", window, cx),
            "f8" => self.document_action("diff", window, cx),
            "f7" => self.set_files_visible(!self.desk.tree_focus, window, cx),
            "f1" => self.switch(None, window, cx),
            "f2" => {
                self.content(window, cx);
                if let Some(i) = self.current {
                    self.workspace.tabs[i].borrow_mut().files.visible = false
                }
            }
            "f5" => self.toggle(window, cx),
            "t" | "o" if ctrl => self.switch(None, window, cx),
            "w" if ctrl && self.current.is_some() => self.close(self.current.unwrap(), window, cx),
            "pageup" | "pagedown" if ctrl && !self.workspace.tabs.is_empty() => {
                let tabs = self.global_tabs();
                let next = self
                    .current
                    .and_then(|i| tabs.iter().position(|v| *v == i))
                    .map_or_else(
                        || tabs.first().copied(),
                        |pos| {
                            let n = tabs.len();
                            Some(
                                tabs[if key == "pageup" {
                                    (pos + n - 1) % n
                                } else {
                                    (pos + 1) % n
                                }],
                            )
                        },
                    );
                self.switch(next, window, cx)
            }
            _ if self.terminal.is_some() => {
                if ctrl
                    && key.eq_ignore_ascii_case("c")
                    && self.copy_terminal(k.modifiers.shift, cx)
                {
                    cx.stop_propagation();
                    window.prevent_default();
                    return;
                }
                if ctrl && key.eq_ignore_ascii_case("v") || k.modifiers.shift && key == "insert" {
                    self.paste_terminal(cx);
                    cx.stop_propagation();
                    window.prevent_default();
                    cx.notify();
                    return;
                }
                let panel = self.terminal.as_mut().unwrap();
                let text = match key {
                    "pageup" | "pagedown"
                        if k.modifiers.shift && !panel.screen().alternate_screen() =>
                    {
                        panel.scroll(if key == "pageup" { 8 } else { -8 });
                        String::new()
                    }
                    "pageup" => "\x1b[5~".into(),
                    "pagedown" => "\x1b[6~".into(),
                    "enter" => "\r".into(),
                    "backspace" => "\x7f".into(),
                    "tab" => "\t".into(),
                    "escape" => "\x1b".into(),
                    "space" => " ".into(),
                    "delete" => "\x1b[3~".into(),
                    "up" | "down" | "left" | "right" | "home" | "end" => {
                        let prefix = if panel.screen().application_cursor() {
                            "O"
                        } else {
                            "["
                        };
                        let code = match key {
                            "up" => "A",
                            "down" => "B",
                            "left" => "D",
                            "right" => "C",
                            "home" => "H",
                            _ => "F",
                        };
                        format!("\x1b{prefix}{code}")
                    }
                    _ if ctrl && key.len() == 1 => char::from(key.as_bytes()[0] & 31).to_string(),
                    _ => k.key_char.clone().unwrap_or_default(),
                };
                if !text.is_empty() && !panel.send(&text, false) {
                    self.notice = "terminal · busy".into()
                }
            }
            "i" if ctrl && !free && self.current.is_some() => {
                self.document_action("issue", window, cx)
            }
            _ if self
                .current
                .is_some_and(|i| self.workspace.tabs[i].borrow().jobs.is_some()) =>
            {
                if ctrl && key == "s" {
                    self.schedule(window, cx)
                } else if let Some(j) =
                    &mut self.workspace.tabs[self.current.unwrap()].borrow_mut().jobs
                {
                    match key {
                        "backspace" => j.input(None),
                        "escape" => {
                            j.query.clear();
                            j.input(None)
                        }
                        _ if !ctrl && !k.modifiers.alt => {
                            if let Some(c) = k.key_char.as_deref() {
                                j.input(Some(c))
                            }
                        }
                        _ => (),
                    }
                }
            }
            _ if free => return,
            "f" if ctrl && self.current.is_some() => {
                self.find(window, cx);
                if let Some(field) = &self.search {
                    field.update(cx, |field, cx| field.select_all(window, cx));
                }
                self.desk.show_side = window.viewport_size().width < px(760.);
            }
            "e" | "delete" | "k" if ctrl && self.current.is_some() => {
                self.document_action(key, window, cx)
            }
            _ if self.current.is_none() && self.home_key(key, window, cx) => (),
            _ if self.current.is_none()
                && !self.input.read(cx).focus_handle(cx).is_focused(window)
                && key != "escape" =>
            {
                return;
            }
            _ if self.current.is_none() => match key {
                "enter" => {
                    if let Some(path) = self.folders.choice() {
                        self.choose(path, window, cx)
                    }
                }
                "up" if k.modifiers.alt => self.browse(self.folders.base.join(".."), window, cx),
                "up" | "down" => {
                    self.folders.step(if key == "up" { -1 } else { 1 });
                    self.home.folders.scroll_to_item(self.folders.selected);
                }
                "right" => {
                    if let Some(path) = self.folders.choice() {
                        self.browse(path, window, cx)
                    }
                }
                "left" if self.folders.query.is_empty() => {
                    self.browse(self.folders.base.join(".."), window, cx)
                }
                "h" if ctrl => {
                    self.folders.hidden = !self.folders.hidden;
                    self.filter()
                }
                "escape" => self.switch(self.last, window, cx),
                _ => return,
            },
            _ => {
                let mut tab = self.workspace.tabs[self.current.unwrap()].borrow_mut();
                if tab.files.visible && self.desk.tree_focus {
                    let action = match (k.modifiers.alt, key) {
                        (true, "1") => "branch",
                        (true, "2") => "project",
                        _ => key,
                    };
                    if action == "enter" {
                        let i = self.current.unwrap();
                        let index = tab.files.index;
                        drop(tab);
                        self.open_entry(i, index, k.modifiers.alt, window, cx)
                    } else {
                        Self::file_action(&mut tab, action);
                        self.desk.tree_focus = tab.files.visible
                    }
                    cx.stop_propagation();
                    cx.notify();
                    return;
                }
                if matches!(key, "n" | "m" | "u" | "d")
                    && !ctrl
                    && self
                        .search
                        .as_ref()
                        .is_none_or(|f| !f.read(cx).focus_handle(cx).is_focused(window))
                {
                    drop(tab);
                    self.document_action(
                        match key {
                            "d" => "d",
                            "u" => "publish",
                            "n" => "n",
                            _ => "p",
                        },
                        window,
                        cx,
                    );
                    return;
                }
                if ((key == "b" && !ctrl) || (key == "u" && ctrl))
                    && self
                        .search
                        .as_ref()
                        .is_none_or(|f| !f.read(cx).focus_handle(cx).is_focused(window))
                {
                    if key == "b" {
                        tab.isolate(&mut self.workspace.profile)
                    } else {
                        tab.check_base(true);
                    }
                    cx.notify();
                    return;
                }
                if key == "r"
                    && !ctrl
                    && self
                        .search
                        .as_ref()
                        .is_none_or(|f| !f.read(cx).focus_handle(cx).is_focused(window))
                {
                    tab.review();
                    cx.notify();
                    return;
                }
                let c = &mut tab.catalog;
                match key {
                    "escape" | "enter" if self.search.is_some() => {
                        if key == "escape" {
                            c.search(c.filter, String::new());
                            self.search = None
                        }
                        self.focus.focus(window, cx)
                    }
                    "1" | "2" | "3" | "4" if k.modifiers.alt => {
                        let id = (key.as_bytes()[0] - b'1') as usize;
                        if ctrl {
                            if let Some(&group) = catalog::CHANGE_GROUPS.get(id) {
                                c.subgroup(group)
                            }
                        } else {
                            c.search(
                                [Filter::All, Filter::Changes, Filter::Specs, Filter::Pending][id],
                                c.query.clone(),
                            )
                        }
                    }
                    "pageup" | "pagedown" => {
                        let n = trama_core::catalog::PAGE as isize;
                        c.select(c.selected.saturating_add_signed(if key == "pageup" {
                            -n
                        } else {
                            n
                        }))
                    }
                    "up" | "down" => {
                        c.select(
                            c.selected
                                .saturating_add_signed(if key == "up" { -1 } else { 1 }),
                        )
                    }
                    "left" | "right" => c.change_document(if key == "left" { -1 } else { 1 }),
                    "y" if ctrl => {
                        if let Some(doc) = c.read() {
                            cx.write_to_clipboard(ClipboardItem::new_string(doc.text.clone()))
                        }
                    }
                    _ => return,
                }
            }
        }
        cx.stop_propagation();
        window.prevent_default();
        cx.notify();
    }
    fn select_entry(&mut self, i: usize, pos: usize, w: &mut Window, cx: &mut Context<Self>) {
        self.workspace.tabs[i].borrow_mut().catalog.select(pos);
        self.desk.show_side = false;
        if self.project_session_active() {
            // The previous entry may still have the same desk key.
            self.content(w, cx);
        } else {
            self.focus.focus(w, cx);
            cx.notify();
        }
    }
    fn sidebar(&self, i: usize, session_active: bool, cx: &mut Context<Self>) -> Div {
        let project = self.workspace.tabs[i].borrow();
        let c = &project.catalog;
        let options = [Filter::All, Filter::Changes, Filter::Specs, Filter::Pending];
        let filters = div().w_full().child(
            TabBar::new("activity-filters")
                .segmented()
                .xsmall()
                .children(
                    [
                        project.tr("Todas", "All"),
                        project.tr("Cambios", "Changes"),
                        project.tr("Vigentes", "Current"),
                        project.tr("Pendientes", "Pending"),
                    ]
                    .map(|label| KitTab::new().label(label).cursor_pointer()),
                )
                .selected_index(
                    options
                        .iter()
                        .position(|f| *f == c.filter)
                        .unwrap_or_default(),
                )
                .on_click(cx.listener(move |this, index: &usize, window, cx| {
                    let c = &mut this.workspace.tabs[i].borrow_mut().catalog;
                    c.search(options[*index], c.query.clone());
                    this.desk.show_side = false;
                    this.focus.focus(window, cx);
                    cx.notify();
                })),
        );
        let mut list = col()
            .id(("catalog", i))
            .role(Role::ListBox)
            .flex_1()
            .min_h_0()
            .bg(rgb(PANEL))
            .p_2()
            .overflow_y_scroll();
        for segment in graph::page(c, &project.graph) {
            let pos = segment.pos;
            let entry = segment.entry;
            let status = project.entry_status(entry);
            let agents = self.alerts.tools_for(&project, Some(entry));
            let names = agents
                .iter()
                .map(|t| crate::clients::name(t))
                .collect::<Vec<_>>()
                .join(", ");
            let copy = project.tr("Copiar nombre", "Copy name");
            let description = segment.description(project.english, &project.graph.base);
            let selected = !session_active && c.pinned.is_none() && c.selected == pos;
            list = list.child(
                row()
                    .id(("entry", pos))
                    .role(Role::ListBoxOption)
                    .aria_label(entry.title.clone())
                    .aria_description(format!("{status} · {description} {names}"))
                    .aria_selected(selected)
                    .cursor_pointer()
                    .flex_shrink_0()
                    .rounded_md()
                    .gap_1()
                    .when(!session_active && c.selected == pos, |s| {
                        s.bg(self.selection())
                    })
                    .hover(|s| s.bg(rgb(EDGE)))
                    .child(
                        div()
                            .id(("branch-graph", pos))
                            .flex()
                            .self_stretch()
                            .flex_shrink_0()
                            .child(segment.margin())
                            .tooltip(move |w, cx| {
                                component::tooltip::Tooltip::new(description.clone()).build(w, cx)
                            }),
                    )
                    .child(
                        col()
                            .flex_1()
                            .min_w_0()
                            .py_3()
                            .pr_3()
                            .gap_1()
                            .child(
                                div()
                                    .text_sm()
                                    .line_height(rems(1.25))
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .child(entry.title.clone()),
                            )
                            .child(
                                row()
                                    .gap_1()
                                    .when(!agents.is_empty(), |r| {
                                        r.child(
                                            row()
                                                .gap_1()
                                                .id(("agents", pos))
                                                .children(
                                                    agents.into_iter().filter_map(icons::agent),
                                                )
                                                .tooltip(move |w, cx| {
                                                    component::tooltip::Tooltip::new(names.clone())
                                                        .build(w, cx)
                                                }),
                                        )
                                    })
                                    .child(kicker(status))
                                    .when(
                                        entry.agent == trama_core::catalog::AgentState::Working,
                                        |r| {
                                            r.child(
                                                component::spinner::Spinner::new()
                                                    .small()
                                                    .color(rgb(0xf9b151).into()),
                                            )
                                        },
                                    ),
                            ),
                    )
                    .child(
                        component::clipboard::Clipboard::new(format!(
                            "copy-name-{}",
                            entry.key.display()
                        ))
                        .value(entry.title.clone())
                        .tooltip(copy)
                        .accessibility_label(format!("{copy} · {}", entry.title)),
                    )
                    .when_some(
                        self.validate_button(&project, entry, ("validate-row", pos), true, cx),
                        |row, b| row.child(b),
                    )
                    .on_click(cx.listener(move |this, _, w, cx| this.select_entry(i, pos, w, cx))),
            );
        }
        col()
            .w(px(self.desk.widths.left))
            .h_full()
            .flex_shrink_0()
            .bg(rgb(PANEL))
            .border_r_1()
            .border_color(rgb(EDGE))
            .child(self.query_bar(i, &project, filters, session_active, cx))
            .child(list)
            .child(self.activity_map(i, &project, session_active, cx))
    }
    fn activity_map(
        &self,
        i: usize,
        project: &crate::workspace::Project,
        session_active: bool,
        cx: &mut Context<Self>,
    ) -> Div {
        let collapsed = crate::settings::activity_map_collapsed(&self.workspace.profile);
        let panel = col()
            .flex_shrink_0()
            .border_t_1()
            .border_color(rgb(EDGE))
            .items_center()
            .child(
                action_button("toggle-activity-map")
                    .small()
                    .ghost()
                    .w_full()
                    .icon(hero(if collapsed {
                        "chevron-right"
                    } else {
                        "chevron-down"
                    }))
                    .label(project.tr("Mapa de actividad", "Activity map"))
                    .accessibility_label(if collapsed {
                        project.tr("Mostrar mapa de actividad", "Show activity map")
                    } else {
                        project.tr("Minimizar mapa de actividad", "Collapse activity map")
                    })
                    .on_click(cx.listener(|this, _, _, cx| {
                        if let Err(e) =
                            crate::settings::toggle_activity_map(&mut this.workspace.profile)
                        {
                            this.notice = e.to_string();
                        }
                        cx.notify();
                    })),
            );
        if collapsed {
            return panel;
        }
        let c = &project.catalog;
        let mut map = self.activity.borrow_mut();
        map.layout(c, 14, 5);
        let mut grid = col()
            .gap_1()
            .flex_shrink_0()
            .id("map")
            .on_scroll(cx.listener(|this, e: &ScrollEvent, _, cx| {
                let dy = f32::from(e.delta.pixel_delta(px(16.)).y);
                if dy != 0. {
                    this.activity
                        .borrow_mut()
                        .scroll(if dy > 0. { -1 } else { 1 });
                    cx.stop_propagation();
                    cx.notify()
                }
            }));
        for y in 0..map.rows() {
            let mut line = row().gap_1();
            for x in 0..14 {
                let Some(pos) = map.at(x, y) else { break };
                let (r, g, b) = crate::activity::rgb(&c.entries[c.visible[pos]]);
                line = line.child(
                    div()
                        .id(("cell", pos))
                        .cursor_pointer()
                        .size(px(14.))
                        .rounded_sm()
                        .bg(rgb(u32::from_be_bytes([0, r, g, b])))
                        .when(
                            !session_active && c.pinned.is_none() && pos == c.selected,
                            |s| s.border_2().border_color(rgb(0xffffff)),
                        )
                        .on_click(
                            cx.listener(move |this, _, w, cx| this.select_entry(i, pos, w, cx)),
                        ),
                );
            }
            grid = grid.child(line)
        }
        panel.pb_3().child(grid)
    }
    fn project(&self, i: usize, w: &mut Window, cx: &mut Context<Self>) -> Div {
        let project = self.workspace.tabs[i].borrow();
        let c = &project.catalog;
        if self.desk.compact && self.desk.files_expanded(&project) {
            return self.explorer(i, &project, cx);
        }
        if let Some(panel) = self.desk.panel() {
            return self.dialog_view(panel, w, cx);
        }
        if self.desk.current().is_some_and(|d| d.file.is_some()) {
            return self.file_pane(cx);
        }
        let mut reader = col().flex_1().min_w_0().h_full().p_3().gap_2();
        if c.current().is_some() {
            let widths = &self.desk.widths;
            let activity = if self.desk.compact { 0. } else { widths.left };
            let files = if self.desk.files_expanded(&project) {
                widths.files
            } else {
                28.
            };
            let available =
                f32::from(w.viewport_size().width) - activity - files - widths.right - 24.;
            reader = reader.child(self.selection_actions(&project, available, cx))
        }
        if let Some(entry) = c.current() {
            let nav = TabBar::new("docnav")
                .folder()
                .small()
                .children(
                    entry
                        .documents
                        .iter()
                        .map(|doc| KitTab::new().label(name(&doc.path)).cursor_pointer()),
                )
                .selected_index(c.document)
                .on_click(cx.listener(move |this, index: &usize, w, cx| {
                    this.workspace.tabs[i].borrow_mut().catalog.document = *index;
                    this.focus.focus(w, cx);
                    cx.notify()
                }));
            reader = reader.child(div().w_full().child(nav));
        }
        if let Some(v) = self.desk.document() {
            reader = reader.child(self.buffer(v, cx));
        } else {
            reader = reader.child(kicker(project.empty_message()))
        }
        let mut body = row().flex_1().min_h_0().child(reader.min_w(px(315.)));
        if let Some(entry) = c.current() {
            let mut progress = crate::activity::Progress::default();
            progress.update(&project);
            let mut steps = col()
                .id(("steps", c.selected))
                .track_scroll(&self.right_scroll)
                .flex_1()
                .min_h_0()
                .overflow_y_scroll()
                .gap_3();
            if progress.lines.is_empty() {
                steps = steps
                    .child(entry.title.clone())
                    .child(kicker(project.entry_status(entry)))
            }
            for (index, line) in progress.lines.iter().enumerate().skip(1) {
                if progress
                    .links
                    .first()
                    .is_some_and(|(_, detail)| index >= *detail)
                {
                    break;
                }
                let done = line.contains('✓');
                let task = progress
                    .links
                    .iter()
                    .find(|(pos, _)| *pos == index)
                    .map(|(_, detail)| *detail);
                let text = line
                    .trim_start_matches([' ', '│', '└'])
                    .trim_end_matches(" · ")
                    .to_owned();
                steps = steps.child(
                    div()
                        .id(("step", index))
                        .text_sm()
                        .flex_shrink_0()
                        .when(done, |s| s.text_color(rgb(0x71d6ad)))
                        .when_some(task, |s, detail| {
                            s.pl_3()
                                .cursor_pointer()
                                .hover(|s| s.bg(rgb(EDGE)))
                                .on_click(cx.listener(move |this, _, w, cx| {
                                    this.document_action("progress", w, cx);
                                    if let Some(documents::Dialog::Progress(view)) =
                                        &mut this.dialog
                                    {
                                        view.selected = detail
                                    }
                                }))
                        })
                        .child(icons::progress(&text)),
                );
            }
            let (done, total) = entry.tasks();
            let side = col()
                .h_full()
                .flex_shrink_0()
                .w(px(self.desk.widths.right))
                .bg(rgb(PANEL))
                .border_l_1()
                .border_color(rgb(EDGE))
                .p_3()
                .gap_3()
                .child(
                    row()
                        .child(
                            div()
                                .font_weight(FontWeight::SEMIBOLD)
                                .child(project.tr("Sigue la trama", "Follow the trama")),
                        )
                        .child(div().flex_1())
                        .child(
                            action_button("progress")
                                .ghost()
                                .compact()
                                .icon(hero("arrows-pointing-out"))
                                .accessibility_label(
                                    project.tr("Ampliar progreso", "Expand progress"),
                                )
                                .on_click(cx.listener(|this, _, w, cx| {
                                    this.document_action("progress", w, cx)
                                })),
                        ),
                )
                .when(total > 0, |s| {
                    s.child(
                        col()
                            .gap_1()
                            .child(kicker(format!(
                                "{}   {done} / {total}",
                                project.tr("Tareas", "Tasks")
                            )))
                            .child(
                                div().h(px(5.)).rounded_md().bg(rgb(EDGE)).child(
                                    div()
                                        .h_full()
                                        .rounded_md()
                                        .bg(rgb(0x64cea9))
                                        .w(relative(done as f32 / total as f32)),
                                ),
                            ),
                    )
                })
                .when_some(
                    self.validate_button(&project, entry, "validate-side", false, cx),
                    |s, b| s.child(b),
                )
                .child(steps);
            body = body.child(side.relative().child(self.edge(tabs::Edge::Progress)))
        }
        col()
            .flex_1()
            .min_h_0()
            .when_some(project.message(), |s, t| {
                s.child(kicker(t.to_owned()).px_3())
            })
            .child(body.id("project-layout").overflow_x_scroll())
    }
}
fn row() -> Div {
    div().flex().flex_row().items_center()
}
fn col() -> Div {
    div().flex().flex_col()
}
fn kicker(label: impl Into<SharedString>) -> Div {
    div().text_xs().text_color(rgb(MUTED)).child(label.into())
}

impl Render for Desktop {
    fn render(&mut self, window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        self.apply_accent(cx);
        if let Some(reference) = &self.web_request {
            self.focus.focus(window, cx);
            let decision = |allow: bool| {
                let key = reference.clone();
                cx.listener(move |this: &mut Self, _: &ClickEvent, _, cx| {
                    if let Some(web) = &this.web {
                        web.decide(&key, allow)
                    }
                    cx.notify()
                })
            };
            return col()
                .size_full()
                .p_6()
                .track_focus(&self.focus)
                .capture_key_down(cx.listener(Self::key))
                .bg(rgb(PANEL))
                .text_color(rgb(0xffffff))
                .child(format!(
                    "{}  {reference}",
                    self.workspace
                        .tr("¿Permitir acceso web?", "Allow browser access?")
                ))
                .child(
                    row()
                        .gap_3()
                        .child(
                            action_button("deny-web")
                                .primary()
                                .label(self.workspace.tr("Denegar", "Deny"))
                                .on_click(decision(false)),
                        )
                        .child(
                            action_button("allow-web")
                                .label(self.workspace.tr("Permitir", "Allow"))
                                .on_click(decision(true)),
                        ),
                );
        }
        if let Some(request) = self
            .control
            .as_mut()
            .and_then(|c| c.take_ui(&self.workspace, self.current))
        {
            let data = match request.action() {
                Some((action, args)) => self.agent_ui(action, args, window, cx),
                None => Err("changed"),
            };
            let review = self.publication_ready();
            if let Some(control) = &mut self.control {
                control.finish_ui(&mut self.workspace, request, data, review);
            }
        }
        if let Some(c) = &mut self.control {
            if let Some(text) = &c.panel {
                return col()
                    .size_full()
                    .p_6()
                    .gap_4()
                    .track_focus(&self.focus)
                    .capture_key_down(cx.listener(Self::key))
                    .bg(rgb(PANEL))
                    .text_color(rgb(0xffffff))
                    .child(col().id("access").overflow_y_scroll().child(text.clone()));
            }
            if let Some(text) = c.prompt(self.workspace.english) {
                self.focus.focus(window, cx);
                let decide = |allow: bool| {
                    cx.listener(move |this: &mut Self, _: &ClickEvent, _, cx| {
                        if let Some(c) = &mut this.control {
                            c.decide(&mut this.workspace, allow)
                        }
                        cx.notify()
                    })
                };
                return col()
                    .size_full()
                    .p_6()
                    .gap_4()
                    .track_focus(&self.focus)
                    .capture_key_down(cx.listener(Self::key))
                    .bg(rgb(PANEL))
                    .text_color(rgb(0xffffff))
                    .child(self.workspace.tr("Solicitud del agente", "Agent request"))
                    .child(
                        text.rsplit_once('\n')
                            .map_or(text.as_str(), |(s, _)| s)
                            .to_owned(),
                    )
                    .child(
                        row()
                            .gap_2()
                            .child(
                                action_button("deny")
                                    .primary()
                                    .label(self.workspace.tr("Denegar", "Deny"))
                                    .on_click(decide(false)),
                            )
                            .child(
                                action_button("allow")
                                    .label(self.workspace.tr("Permitir una vez", "Allow once"))
                                    .on_click(decide(true)),
                            ),
                    );
            }
            use crate::agent::control::Effect;
            use gpui_kit::component::input::TextareaState;
            let effect = c.effect.take();
            if let Some(
                Effect::Progress(i, _)
                | Effect::Editor(i, _)
                | Effect::Plan(i, _)
                | Effect::Services(i, _)
                | Effect::Diff(i, _),
            ) = &effect
            {
                self.workspace.tabs[*i].borrow_mut().files.visible = false;
                self.switch(Some(*i), window, cx);
            }
            match effect {
                Some(Effect::Resize(key, cols)) => {
                    self.desk.widths.set(&key, cols);
                }
                Some(Effect::EditPlan(edit)) => {
                    if let Some(documents::Dialog::Plan { form, field, .. }) = &mut self.dialog {
                        if let Some(text) = edit.apply(form) {
                            field.update(cx, |f, cx| f.set_value(text, window, cx));
                        }
                        field.update(cx, |f, cx| f.focus(window, cx));
                    }
                }
                Some(Effect::Created(i, shell, label)) => {
                    self.switch(Some(i), window, cx);
                    self.prepare(i, window, cx);
                    match pty::Panel::attach(&shell) {
                        Ok(panel) => {
                            self.bottom = false;
                            self.desk
                                .record(&self.workspace.tabs[i].borrow(), label, shell);
                            self.terminal = Some(panel);
                        }
                        Err(e) => self.notice = e.to_string(),
                    }
                }
                Some(Effect::Background(scene)) => {
                    if let Some(view) = &mut self.landscape {
                        view.replace(scene, cx);
                    } else {
                        self.landscape = Some(preferences::Landscape::from_scene(scene));
                    }
                }
                Some(Effect::Quit) => {
                    if !self.pending(None, window, cx) {
                        self.terminal = None;
                        window.remove_window();
                    }
                }
                Some(Effect::Progress(i, view)) => {
                    let mut project = self.workspace.tabs[i].borrow_mut();
                    project.monitor.tree_visible = true;
                    window.set_window_title(project.tr("Progreso", "Progress"));
                    self.dialog = Some(documents::Dialog::Progress(view));
                    self.focus.focus(window, cx);
                }
                Some(Effect::Connections) => {
                    self.connections_view(window, cx);
                    self.connections.generate()
                }
                Some(Effect::Services(_, all)) => {
                    self.services.show(self.workspace.english);
                    if let Some(all) = all {
                        self.services.all = all
                    }
                    self.dialog = Some(documents::Dialog::Services);
                    window.set_window_title("…");
                }
                Some(Effect::Editor(_, draft)) => {
                    let field = cx.new(|cx| {
                        TextareaState::new(window, cx).default_value(draft.original.clone())
                    });
                    field.update(cx, |field, cx| field.focus(window, cx));
                    window.set_window_title(self.workspace.tr("Editar Markdown", "Edit Markdown"));
                    self.dialog = Some(documents::Dialog::Edit {
                        draft: *draft,
                        field,
                        asking: false,
                    })
                }
                Some(Effect::Plan(i, form)) => {
                    self.prepare(i, window, cx);
                    let field = viewer::markdown(String::new(), window, cx);
                    field.update(cx, |field, cx| field.focus(window, cx));
                    window.set_window_title(form.title());
                    self.dialog = Some(documents::Dialog::Plan {
                        form: *form,
                        field,
                        path: None,
                    })
                }
                Some(Effect::Diff(_, v)) => {
                    self.dialog = Some(documents::Dialog::Diff(v));
                    window.set_window_title(self.workspace.tr("Diferencias", "Differences"))
                }

                Some(crate::agent::control::Effect::Removed(i)) => {
                    self.workspace.tabs.remove(i);
                    self.after_close(i, window, cx)
                }
                Some(crate::agent::control::Effect::Preferences) => {
                    self.saved = crate::settings::Settings::load(self.workspace.profile.settings())
                }
                Some(crate::agent::control::Effect::Shell(i, shell)) => {
                    self.switch(Some(i), window, cx);
                    match pty::Panel::attach(&shell) {
                        Ok(panel) => {
                            self.bottom = shell.bottom;
                            self.desk.record(
                                &self.workspace.tabs[i].borrow(),
                                "Terminal".into(),
                                shell,
                            );
                            self.terminal = Some(panel)
                        }
                        Err(e) => self.notice = e.to_string(),
                    }
                }
                Some(crate::agent::control::Effect::Switch(i)) => self.switch(i, window, cx),
                None => (),
            }
        }
        if self.web.as_ref().is_some_and(|web| web.connected()) {
            self.browser(window, cx)
        }
        if matches!(&self.dialog,Some(documents::Dialog::Merging(job)) if job.is_finished())
            && let Some(documents::Dialog::Merging(job)) = self.dialog.take()
            && let Some(i) = self.current
        {
            use crate::integration::Outcome;
            let mut p = self.workspace.tabs[i].borrow_mut();
            p.reload();
            match job.join().unwrap_or_else(|_| {
                Err(p
                    .tr("Operación interrumpida", "Operation interrupted")
                    .into())
            }) {
                Ok(Outcome::Done(message)) => p.outcome = Some(message),
                Ok(Outcome::Conflicts(conflict)) => {
                    self.dialog = Some(documents::Dialog::Conflicts(Box::new(conflict)))
                }
                Err(message) => self.dialog = Some(documents::Dialog::MergeError(message)),
            }
            window.set_window_title(&format!("{} — Trama", name(&p.path)));
            self.focus.focus(window, cx);
        }
        if matches!(&self.dialog,Some(documents::Dialog::Deleting(job)) if job.is_finished())
            && let Some(documents::Dialog::Deleting(job)) = self.dialog.take()
            && let Some(i) = self.current
        {
            let mut p = self.workspace.tabs[i].borrow_mut();
            p.reload();
            match job.join().unwrap_or_else(|_| {
                Err(p
                    .tr("Operación interrumpida", "Operation interrupted")
                    .into())
            }) {
                Ok(message) => p.outcome = Some(message),
                Err(message) => self.dialog = Some(documents::Dialog::DeleteBlocked(message)),
            }
            window.set_window_title(&format!("{} — Trama", name(&p.path)));
            self.focus.focus(window, cx);
        }
        if let Some(d) = &self.dialog
            && !matches!(
                d,
                documents::Dialog::Plan { .. }
                    | documents::Dialog::Services
                    | documents::Dialog::Free(_)
                    | documents::Dialog::Alerts(..)
                    | documents::Dialog::Connections
            )
        {
            return self.dialog_view(d, window, cx);
        }
        if self.shortcuts.is_none()
            && self.prefs.is_none()
            && self.cloning.is_none()
            && self.dialog.is_none()
            && let Some(id) = self.alerts.action()
        {
            self.open_alert(id, window, cx)
        }
        let (bg, fg, accent) = self.palette();
        if let Some(path) = self.cloning.as_mut().and_then(|d| d.form.poll()) {
            self.cloning = None;
            self.choose(path, window, cx)
        }
        if let Some(dialog) = &self.cloning {
            return col()
                .size_full()
                .bg(rgb(bg))
                .text_color(rgb(fg))
                .track_focus(&self.focus)
                .capture_key_down(cx.listener(Self::key))
                .child(self.clone_view(dialog, cx));
        }
        let mut tabs = row().h(px(48.)).gap_2().px_2();
        for i in self.global_tabs() {
            tabs = tabs.child(self.global_tab(i, cx));
        }
        tabs = tabs.child(
            action_button("add")
                .icon(hero("plus"))
                .accessibility_label(self.workspace.tr("Abrir proyecto", "Open project"))
                .on_click(cx.listener(|this, _, w, cx| this.switch(None, w, cx))),
        );
        let top = row()
            .w_full()
            .bg(rgb(PANEL))
            .border_b_1()
            .border_color(rgb(EDGE))
            .flex_shrink_0()
            .child(
                row()
                    .flex_shrink_0()
                    .pl_3()
                    .pr_2()
                    .gap_2()
                    .child(brand())
                    .child(
                        div()
                            .font_weight(FontWeight::BOLD)
                            .text_color(rgb(accent))
                            .child("Trama"),
                    ),
            )
            .child(tabs.id("tabs").flex_1().min_w_0().overflow_x_scroll());
        let tabs = row()
            .flex_shrink_0()
            .gap_1()
            .px_2()
            .child(
                action_button("jobs")
                    .ghost()
                    .icon(hero("calendar-days"))
                    .label(self.workspace.tr("Tareas", "Jobs"))
                    .on_click(cx.listener(|this, _, w, cx| this.jobs_tab(w, cx))),
            )
            .child(
                action_button("connections")
                    .ghost()
                    .icon(hero("link"))
                    .accessibility_label(self.workspace.tr("Conexiones", "Connections"))
                    .when(window.viewport_size().width >= px(800.), |b| {
                        b.label(self.workspace.tr("Conexiones", "Connections"))
                    })
                    .on_click(cx.listener(|this, _, w, cx| this.connections_view(w, cx))),
            );
        let project = self
            .current
            .filter(|i| self.workspace.tabs[*i].borrow().is_project());
        if let Some(i) = project {
            self.prepare(i, window, cx)
        }
        self.desk
            .widths
            .fit(f32::from(window.viewport_size().width));
        let viewport = f32::from(window.viewport_size().width);
        let services_open = matches!(self.dialog, Some(documents::Dialog::Services));
        if let Some(c) = &mut self.control {
            c.widths.clear();
            let dims = &self.desk.widths;
            if services_open && viewport >= 820. && self.services.prompt().is_none() {
                c.widths.insert(
                    "services",
                    (
                        22,
                        (tabs::Widths::service_limit(viewport) / 12.) as u64,
                        (dims.service_width(viewport) / 12.).round() as u64,
                    ),
                );
            } else if let Some(i) = project
                && self.dialog.is_none()
                && viewport >= 760.
            {
                c.widths.insert(
                    "left",
                    (
                        28,
                        ((viewport - 515.) / 10.).max(28.) as u64,
                        (dims.left / 10.).round() as u64,
                    ),
                );
                if self.workspace.tabs[i].borrow().files.visible {
                    c.widths.insert(
                        "files",
                        (
                            20,
                            ((viewport - dims.left - 290.) / 10.).max(20.) as u64,
                            (dims.files / 10.).round() as u64,
                        ),
                    );
                }
                if viewport - dims.left >= 500. {
                    c.widths.insert(
                        "right",
                        (
                            18,
                            ((viewport - dims.left - 321.) / 10.).max(18.) as u64,
                            (dims.right / 10.).round() as u64,
                        ),
                    );
                }
            }
        }
        let session_active = self.project_session_active();
        let sidebar = project.map(|i| self.sidebar(i, session_active, cx));
        let compact = window.viewport_size().width < px(760.);
        self.desk.compact = compact;
        let header = top.child(
            tabs.id("global-actions")
                .max_w(relative(0.55))
                .overflow_x_scroll(),
        );
        let project_bar = project.and_then(|i| self.project_bar(i, cx));
        let mut root = col().flex_1().min_w_0().h_full().overflow_hidden();
        if let Some(i) = project.filter(|_| !session_active) {
            root = root.child(self.inner_bar(i, project_bar.is_some(), cx))
        } else if self.current.is_none() {
            root = root.relative();
            root = if let Some(scene) = &self.landscape {
                root.child(scene.banner())
            } else {
                root.child(self.home.ribbon.clone())
            };
            root = root.child(
                row().px_3().child(
                    action_button("free")
                        .ghost()
                        .icon(hero("plus"))
                        .label(self.workspace.tr("Sesión libre", "Free session"))
                        .on_click(cx.listener(|this, _, w, cx| this.free_session(w, cx))),
                ),
            )
        }
        if self.terminal.is_none() || self.bottom {
            root = root.child(if let Some(i) = self.current {
                if let Some(j) = &self.workspace.tabs[i].borrow().jobs {
                    col()
                        .flex_1()
                        .min_h_0()
                        .p_4()
                        .gap_3()
                        .child(
                            action_button("schedule")
                                .icon(hero("calendar-days"))
                                .label(self.workspace.tr("Programar", "Schedule"))
                                .on_click(cx.listener(|this, _, w, cx| this.schedule(w, cx))),
                        )
                        .child(
                            row()
                                .gap_1()
                                .child(hero("magnifying-glass"))
                                .child(kicker(format!("{}▏ {}", j.query, j.error))),
                        )
                        .child(
                            col()
                                .id("jobs-list")
                                .flex_1()
                                .overflow_y_scroll()
                                .gap_3()
                                .children(j.rows.iter().cloned().map(|text| div().child(text))),
                        )
                } else if self.workspace.tabs[i].borrow().session.is_some() {
                    col()
                        .flex_1()
                        .p_4()
                        .child(self.workspace.tr("Sesión finalizada", "Session ended"))
                } else {
                    let center = self.project(i, window, cx);
                    let p = self.workspace.tabs[i].borrow();
                    if !compact && p.files.visible {
                        row()
                            .flex_1()
                            .min_h_0()
                            .child(
                                self.explorer(i, &p, cx)
                                    .flex_none()
                                    .h_full()
                                    .w(px(self.desk.widths.files))
                                    .relative()
                                    .child(self.edge(tabs::Edge::Files)),
                            )
                            .child(center.h_full().min_w_0())
                    } else if p.catalog.current().is_some() && !self.desk.files_expanded(&p) {
                        row()
                            .flex_1()
                            .min_h_0()
                            .child(
                                col()
                                    .h_full()
                                    .flex_shrink_0()
                                    .pt_2()
                                    .child(self.files_toggle(&p, cx)),
                            )
                            .child(center.h_full().min_w_0())
                    } else {
                        center
                    }
                }
            } else {
                self.home(window.viewport_size(), cx)
            });
        }
        if let Some(panel) = &self.terminal {
            let settings = &self.saved;
            let family = settings.family().unwrap_or("DejaVu Sans Mono").to_owned();
            let font_size = if settings.size == 0 {
                14.
            } else {
                f32::from(settings.size) * 4. / 3.
            };
            let line_height = (font_size * 1.28).ceil();
            let text = cx.text_system();
            let face = text.resolve_font(&font(family.clone()));
            let advance = text
                .ch_width(face, px(font_size))
                .map(f32::from)
                .unwrap_or(font_size * 0.6)
                .max(1.);
            let screen = panel.screen();
            let (rows, cols) = screen.size();
            let terminal = col()
                .min_h_0()
                .when(self.bottom, |panel| panel.h(relative(0.40)))
                .when(!self.bottom, |panel| panel.flex_1())
                .pb(px(5.))
                .bg(rgb(0x0b0f13))
                .border_t_1()
                .border_color(rgb(EDGE))
                .px(px(12.))
                .overflow_hidden()
                .child(
                    row()
                        .h(px(30.))
                        .flex_shrink_0()
                        .gap_3()
                        .child(hero("command-line"))
                        .child(div().text_xs().text_color(rgb(accent)).child("Terminal"))
                        .child(kicker(format!("pty    {cols} × {rows}")))
                        .child(div().flex_1())
                        .child(
                            action_button("copy-terminal")
                                .ghost()
                                .small()
                                .label(if panel.has_selection() {
                                    self.workspace.tr("Copiar", "Copy")
                                } else {
                                    self.workspace.tr("Copiar vista", "Copy view")
                                })
                                .tooltip("Ctrl+Shift+C")
                                .on_click(cx.listener(|this, _, w, cx| {
                                    this.copy_terminal(true, cx);
                                    this.focus.focus(w, cx);
                                })),
                        )
                        .child(
                            action_button("paste-terminal")
                                .ghost()
                                .small()
                                .label(self.workspace.tr("Pegar", "Paste"))
                                .tooltip("Ctrl+Shift+V")
                                .on_click(cx.listener(|this, _, w, cx| {
                                    this.paste_terminal(cx);
                                    this.focus.focus(w, cx);
                                    cx.notify();
                                })),
                        ),
                );
            let body =
                self.terminal_grid(panel, family, font_size, (advance, line_height), accent, cx);
            root = root.child(terminal.child(body));
        }
        let label = self
            .current
            .map(|i| self.workspace.tabs[i].borrow().path.display().to_string())
            .unwrap_or_default();
        if let Some((id, text)) = self.alerts.toast() {
            root = root.child(
                div()
                    .id("toast")
                    .cursor_pointer()
                    .p_2()
                    .bg(rgb(if self.alerts.question() {
                        0x18588e
                    } else {
                        PANEL
                    }))
                    .child(text)
                    .on_click(cx.listener(move |this, _, w, cx| this.open_alert(id, w, cx))),
            )
        }
        let page = col()
            .size_full()
            .overflow_hidden()
            .track_focus(&self.focus)
            .bg(rgb(bg))
            .text_color(rgb(fg))
            .capture_key_down(cx.listener(Self::key))
            .child(header)
            .children(project_bar);
        let mut content = row().flex_1().min_h_0().w_full().overflow_hidden();
        if let Some(side) = sidebar {
            if !compact {
                self.desk.show_side = false;
                content = content.child(side.relative().child(self.edge(tabs::Edge::Activity)))
            } else if self.desk.show_side
                && self.dialog.is_none()
                && self.prefs.is_none()
                && self.shortcuts.is_none()
            {
                root = side.w_full();
            }
        }
        let page = page
            .relative()
            .child(content.child(root))
            .on_drag_move(cx.listener(Self::resize_side));
        let mut page = page.child(
            row()
                .w_full()
                .border_t_1()
                .border_color(rgb(EDGE))
                .flex_shrink_0()
                .h(px(28.))
                .bg(rgb(PANEL))
                .px_3()
                .gap_2()
                .when_some(project, |bar, i| {
                    bar.child(self.base_indicator(i, &self.workspace.tabs[i].borrow(), cx))
                })
                .child(
                    kicker(if self.notice.is_empty() {
                        label
                    } else {
                        self.notice.clone()
                    })
                    .flex_1()
                    .truncate(),
                )
                .when(self.web.is_none(), |s| {
                    s.child(kicker(
                        self.workspace.tr("Web no disponible", "Web unavailable"),
                    ))
                })
                .when_some(self.web.as_ref(), |s, web| {
                    s.child(
                        div()
                            .id("browser")
                            .cursor_pointer()
                            .text_xs()
                            .flex()
                            .items_center()
                            .gap_1()
                            .child(hero("arrow-top-right-on-square").small())
                            .child(web.url.trim_start_matches("http://").to_owned())
                            .on_click(cx.listener(|this, _, _, _| {
                                if let Some(w) = &this.web {
                                    w.launch()
                                }
                            })),
                    )
                })
                .child(
                    div()
                        .id("alerts")
                        .cursor_pointer()
                        .text_color(rgb(if self.alerts.question() {
                            accent
                        } else {
                            MUTED
                        }))
                        .flex()
                        .items_center()
                        .gap_1()
                        .child(hero("bell").small())
                        .child(self.alerts.pending_count().to_string())
                        .on_click(cx.listener(|this, _, w, cx| this.alert_dialog(w, cx))),
                )
                .child(
                    action_button("settings")
                        .ghost()
                        .small()
                        .icon(hero("cog-6-tooth"))
                        .label(self.workspace.tr("Ajustes", "Settings"))
                        .on_click(cx.listener(|this, _, w, cx| this.preferences(w, cx))),
                )
                .child(
                    action_button("shortcuts")
                        .small()
                        .ghost()
                        .icon(hero("key"))
                        .label(self.workspace.tr("Atajos", "Shortcuts"))
                        .on_mouse_down(MouseButton::Left, |_, w, _| w.prevent_default())
                        .on_click(cx.listener(|this, _, w, cx| {
                            this.shortcuts =
                                Some(w.focused(cx).unwrap_or_else(|| this.focus.clone()));
                            this.focus.focus(w, cx);
                            cx.notify()
                        })),
                ),
        );
        if services_open {
            let width = self.desk.widths.service_width(viewport);
            let drawer = div()
                .relative()
                .h_full()
                .w(px(width))
                .flex_shrink_0()
                .border_l_1()
                .border_color(rgb(EDGE))
                .shadow_lg()
                .child(self.dialog_view(&documents::Dialog::Services, window, cx))
                .when(viewport >= 820., |s| {
                    s.child(self.edge(tabs::Edge::Services))
                });
            let overlay = div()
                .absolute()
                .inset_0()
                .flex()
                .justify_end()
                .bg(rgba(0x00000055))
                .occlude()
                .child(drawer)
                .capture_any_mouse_up(cx.listener(|this, _, _, _| {
                    if let Some(width) = this.service_drag.take() {
                        let mut data = this.workspace.profile.settings().clone();
                        data.insert("services".into(), width.into());
                        if let Err(e) = this.workspace.profile.save(data) {
                            this.notice = e.to_string();
                        }
                    }
                }));
            return page.child(deferred(overlay).with_priority(5));
        }
        let modal = if self.shortcuts.is_some() {
            Some((650., 585., self.shortcut_view(cx)))
        } else if let Some(p) = &self.prefs {
            Some((780., 545., self.pref_view(p, cx)))
        } else if let Some(
            d @ (documents::Dialog::Plan { .. }
            | documents::Dialog::Free(_)
            | documents::Dialog::Alerts(..)
            | documents::Dialog::Connections),
        ) = &self.dialog
        {
            let (width, height) = match d {
                documents::Dialog::Alerts(..) => (720., 480.),
                documents::Dialog::Connections => {
                    let lines = self
                        .connections
                        .text(self.workspace.english)
                        .lines()
                        .map(|line| line.chars().count().div_ceil(48).max(1))
                        .sum::<usize>();
                    (470., 145. + lines.min(8) as f32 * 22.)
                }
                documents::Dialog::Free(picker) => (
                    480.,
                    156. + picker.folders.len() as f32 * 58.
                        + if picker.error.is_empty() { 0. } else { 40. },
                ),
                _ => (840., 600.),
            };
            Some((width, height, self.dialog_view(d, window, cx)))
        } else {
            None
        };
        if let Some((width, height, body)) = modal {
            let overlay = div()
                .absolute()
                .inset_0()
                .flex()
                .items_center()
                .justify_center()
                .bg(rgba(0x000000a6))
                .occlude()
                .child(
                    div()
                        .w(px(width))
                        .max_w(relative(0.94))
                        .h(px(height))
                        .max_h(relative(0.94))
                        .rounded_xl()
                        .border_1()
                        .border_color(rgb(EDGE))
                        .overflow_hidden()
                        .child(body),
                );
            page = page.child(deferred(overlay).with_priority(5));
        }
        div().size_full().child(page)
    }
}

impl Desktop {
    fn browser(&mut self, window: &mut Window, cx: &mut Context<Self>) {
        use crossterm::event::{Event, KeyCode, KeyModifiers, MouseButton, MouseEventKind};
        let Some(web) = &self.web else { return };
        let mut lines = vec!["Trama".to_string()];
        for (i, p) in self.workspace.tabs.iter().enumerate() {
            lines.push(format!(
                "{} {}",
                if self.current == Some(i) { "▸" } else { " " },
                p.borrow().label()
            ))
        }
        let offset = lines.len();
        if matches!(self.dialog, Some(documents::Dialog::Connections)) {
            return;
        }
        let modal = self.shortcuts.is_some()
            || self.dialog.is_some()
            || self.prefs.is_some()
            || self.cloning.is_some();
        if modal {
            lines.push(
                self.workspace
                    .tr("Panel local abierto", "Local panel open")
                    .into(),
            );
        } else if let Some(panel) = &self.terminal {
            lines.extend(panel.screen().contents().lines().map(str::to_string))
        } else if let Some(i) = self.current {
            let p = self.workspace.tabs[i].borrow();
            if let Some(j) = &p.jobs {
                lines.push(format!("❯ {}▏", j.query));
                lines.extend(j.rows.iter().flat_map(|r| r.lines().map(str::to_string)));
            } else if p.files.visible && self.desk.tree_focus {
                lines.extend(p.files.rows.iter().map(|(_, label)| label.clone()))
            } else {
                let c = &p.catalog;
                for pos in c.page() {
                    let e = &c.entries[c.visible[pos]];
                    lines.push(format!(
                        "{} {}   {}",
                        if pos == c.selected { "▸" } else { " " },
                        e.title,
                        p.entry_status(e)
                    ))
                }
                if let Some(doc) = c.read() {
                    lines.push(String::new());
                    lines.extend(
                        doc.text
                            .lines()
                            .take(400)
                            .map(|s| s.chars().take(180).collect::<String>()),
                    )
                }
            }
        } else {
            lines.extend(self.folders.matches.iter().map(|p| p.display().to_string()))
        }
        let height = lines.len().min(1024);
        lines.truncate(height);
        web.draw(lines, 180, (0, height));
        let Some(event) = web.event(180, height as u16) else {
            return;
        };
        match event {
            Event::Mouse(m) if m.kind == MouseEventKind::Down(MouseButton::Left) && !modal => {
                let y = m.row as usize;
                if y > 0 && y < offset {
                    self.switch(Some(y - 1), window, cx)
                } else if y >= offset && self.terminal.is_none() {
                    if let Some(i) = self.current {
                        let mut p = self.workspace.tabs[i].borrow_mut();
                        if (p.files.visible && self.desk.tree_focus) || !p.is_project() {
                            return;
                        }
                        let c = &mut p.catalog;
                        if let Some(pos) = c.page().nth(y - offset) {
                            c.select(pos);
                            cx.notify()
                        }
                    } else if let Some(path) = self.folders.matches.get(y - offset).cloned() {
                        self.choose(path, window, cx)
                    }
                }
            }
            Event::Key(k) => {
                if k.modifiers.contains(KeyModifiers::CONTROL) && k.code == KeyCode::Char('g')
                    || k.modifiers.contains(KeyModifiers::ALT) && k.code == KeyCode::Char('c')
                {
                    return;
                }
                if modal && k.code != KeyCode::Esc {
                    return;
                }
                let mut ch = None;
                let key = match k.code {
                    KeyCode::Char(c) => {
                        ch = Some(c.to_string());
                        c.to_lowercase().to_string()
                    }
                    KeyCode::F(n) => format!("f{n}"),
                    KeyCode::Esc => "escape".into(),
                    other => format!("{other:?}").to_lowercase(),
                };
                let modifiers = Modifiers {
                    control: k.modifiers.contains(KeyModifiers::CONTROL),
                    alt: k.modifiers.contains(KeyModifiers::ALT),
                    shift: k.modifiers.contains(KeyModifiers::SHIFT),
                    ..Default::default()
                };
                if self.current.is_none()
                    && !modal
                    && !modifiers.control
                    && !modifiers.alt
                    && (ch.is_some() || k.code == KeyCode::Backspace)
                {
                    let mut text = self.input.read(cx).value().to_string();
                    if let Some(c) = ch {
                        text.push_str(&c)
                    } else {
                        text.pop();
                    }
                    self.input
                        .update(cx, |field, cx| field.set_value(text, window, cx));
                    return;
                }
                let event = KeyDownEvent {
                    keystroke: Keystroke {
                        modifiers,
                        key,
                        key_char: ch,
                    },
                    is_held: false,
                    prefer_character_input: false,
                };
                self.key(&event, window, cx)
            }
            _ => (),
        }
    }
}
