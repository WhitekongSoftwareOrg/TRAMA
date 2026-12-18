pub(crate) mod editor;
mod preferences;
use crate::{
    Workspace,
    folders::{Folders, name},
};
use gtk::{gdk, gio, glib, prelude::*};
pub(crate) use preferences::translated;
use std::{
    cell::{Cell, RefCell},
    path::PathBuf,
    rc::Rc,
};
use trama_storage::Result;
use vte4::prelude::*;

type State = Rc<RefCell<Workspace>>;

fn project_view(state: &State, index: usize) -> gtk::Box {
    let project = state.borrow().tabs[index].clone();
    let folder = project.borrow().path.clone();
    let layout = gtk::Box::new(gtk::Orientation::Vertical, 8);
    let picker = gtk::Box::new(gtk::Orientation::Horizontal, 8);
    let status = gtk::Label::new(Some(&folder.to_string_lossy()));
    status.set_tooltip_text(Some(&folder.to_string_lossy()));
    status.set_hexpand(true);
    status.set_xalign(0.);
    status.set_ellipsize(gtk::pango::EllipsizeMode::Middle);
    let toggle = gtk::Button::with_label("F5 Terminal");
    picker.append(&status);
    let files = gtk::Button::with_label(project.borrow().tr("F7 Archivos", "F7 Files"));
    translated(&files, |w, en| {
        w.set_label(if en { "F7 Files" } else { "F7 Archivos" })
    });
    let delete = gtk::Button::builder()
        .icon_name("user-trash-symbolic")
        .build();
    picker.append(&delete);
    picker.append(&files);
    picker.append(&toggle);
    layout.append(&picker);
    let split = gtk::Paned::builder()
        .orientation(gtk::Orientation::Vertical)
        .vexpand(true)
        .position(280)
        .build();
    let edit = gtk::Button::with_label(project.borrow().tr("Editar", "Edit"));
    translated(&edit, |b, en| {
        b.set_label(if en { "Edit" } else { "Editar" })
    });
    edit.set_tooltip_text(Some("Ctrl+E"));
    let tree = gtk::ToggleButton::new();
    tree.set_tooltip_text(Some("Ctrl+G"));
    split.set_start_child(Some(&crate::reader::new(
        &project, &files, &edit, &delete, &tree, &layout,
    )));
    layout.append(&split);
    let hide = {
        let split = split.downgrade();
        move || {
            if let Some(split) = split.upgrade() {
                split.set_end_child(None::<&gtk::Widget>);
                if let Some(start) = split.start_child() {
                    start.set_visible(true)
                }
            }
        }
    };
    toggle.connect_clicked({
        let state = state.clone();
        let split = split.downgrade();
        let hide = hide.clone();
        let status = status.clone();
        move |_| {
            let Some(split) = split.upgrade() else { return };
            if split.end_child().is_some() {
                hide();
                return;
            }
            let shell = match state.borrow_mut().shell(&folder) {
                Ok(shell) => shell,
                Err(e) => {
                    status.set_text(&e.to_string());
                    return;
                }
            };
            let term = vte4::Terminal::new();
            let prefs = crate::settings::Settings::load(state.borrow().profile.settings());
            if prefs.family().is_some() || prefs.size != 0 {
                let mut font = gtk::pango::FontDescription::new();
                font.set_family(prefs.family().unwrap_or("monospace"));
                if prefs.size != 0 {
                    font.set_size(i32::from(prefs.size) * gtk::pango::SCALE)
                }
                term.set_font(Some(&font));
            }
            term.set_hexpand(true);
            term.set_vexpand(true);
            let hide = hide.clone();
            let weak = split.downgrade();
            term.connect_child_exited(move |view, _| {
                if weak.upgrade().and_then(|s| s.end_child()).as_ref() == Some(view.upcast_ref()) {
                    hide()
                }
            });
            let keys = gtk::EventControllerKey::new();
            keys.set_propagation_phase(gtk::PropagationPhase::Capture);
            let weak = term.downgrade();
            keys.connect_key_pressed(move |_, key, _, mods| {
                if mods.contains(gdk::ModifierType::CONTROL_MASK)
                    && let Some(view) = weak.upgrade()
                {
                    match key {
                        gdk::Key::v | gdk::Key::V => view.paste_clipboard(),
                        gdk::Key::c | gdk::Key::C if view.has_selection() => {
                            view.copy_clipboard_format(vte4::Format::Text)
                        }
                        _ => return glib::Propagation::Proceed,
                    }
                    return glib::Propagation::Stop;
                }
                glib::Propagation::Proceed
            });
            term.add_controller(keys);
            split.set_end_child(Some(&term));
            split.start_child().unwrap().set_visible(shell.bottom);
            shell.attach(&term);
            term.grab_focus();
        }
    });
    let keys = gtk::EventControllerKey::new();
    keys.set_propagation_phase(gtk::PropagationPhase::Capture);
    let weak = layout.downgrade();
    keys.connect_key_pressed(move |_, key, _, mods| {
        let focus = weak
            .upgrade()
            .and_then(|w| w.root())
            .and_then(|r| r.focus());
        let terminal_focused = focus.as_ref().is_some_and(|w| w.is::<vte4::Terminal>());
        if terminal_focused && !matches!(key, gdk::Key::F2 | gdk::Key::F5) {
            return glib::Propagation::Proceed;
        }
        if key == gdk::Key::Delete
            && mods.contains(gdk::ModifierType::CONTROL_MASK)
            && !focus.is_some_and(|w| w.is::<gtk::Text>())
            && !project.borrow().files.visible
            && delete.is_visible()
            && delete.is_sensitive()
        {
            delete.emit_clicked();
            return glib::Propagation::Stop;
        }
        if key == gdk::Key::g
            && mods.contains(gdk::ModifierType::CONTROL_MASK)
            && !project.borrow().files.visible
        {
            tree.set_active(!tree.is_active());
            return glib::Propagation::Stop;
        }
        if key == gdk::Key::e && mods.contains(gdk::ModifierType::CONTROL_MASK) {
            if edit.is_sensitive() {
                edit.emit_clicked()
            }
            glib::Propagation::Stop
        } else if key == gdk::Key::y && mods.contains(gdk::ModifierType::CONTROL_MASK) {
            if let Some(layout) = weak.upgrade()
                && let Some(doc) = project.borrow().catalog.read()
            {
                layout.clipboard().set_text(&doc.text)
            }
            glib::Propagation::Stop
        } else if key == gdk::Key::F2 {
            hide();
            if project.borrow().files.visible {
                files.emit_clicked()
            }
            glib::Propagation::Stop
        } else if key == gdk::Key::F7 || (key == gdk::Key::Escape && project.borrow().files.visible)
        {
            files.emit_clicked();
            glib::Propagation::Stop
        } else if key == gdk::Key::F5 {
            toggle.emit_clicked();
            glib::Propagation::Stop
        } else {
            glib::Propagation::Proceed
        }
    });
    layout.add_controller(keys);
    layout
}

fn add_tab(book: &gtk::Notebook, state: &State, index: usize) {
    let folder = state.borrow().tabs[index].borrow().path.clone();
    let page = project_view(state, index);
    let tab = gtk::Box::new(gtk::Orientation::Horizontal, 6);
    let label = gtk::Label::new(Some(&name(&folder)));
    label.set_width_chars(name(&folder).chars().count().clamp(7, 21) as i32);
    label.set_max_width_chars(21);
    label.set_ellipsize(gtk::pango::EllipsizeMode::Middle);
    let close = gtk::Button::builder()
        .icon_name("window-close-symbolic")
        .has_frame(false)
        .valign(gtk::Align::Center)
        .build();
    translated(&close, |w, en| {
        w.set_tooltip_text(Some(if en { "Close tab" } else { "Cerrar pestaña" }))
    });
    close.set_tooltip_text(Some(state.borrow().tr("Cerrar pestaña", "Close tab")));
    tab.set_tooltip_text(Some(&folder.to_string_lossy()));
    tab.append(&label);
    tab.append(&close);
    book.append_page(&page, Some(&tab));
    let remove = {
        let book = book.downgrade();
        let page = page.downgrade();
        move || {
            if let (Some(book), Some(page)) = (book.upgrade(), page.upgrade())
                && let Some(n) = book.page_num(&page)
            {
                book.remove_page(Some(n))
            }
        }
    };
    close.connect_clicked({
        let remove = remove.clone();
        move |_| remove()
    });
    let middle = gtk::GestureClick::new();
    middle.set_button(2);
    middle.connect_released(move |_, _, _, _| remove());
    tab.add_controller(middle);
}

fn home(state: &State, book: &gtk::Notebook) -> (gtk::Box, gtk::Entry, Rc<dyn Fn()>) {
    let app = state.borrow();
    let layout = gtk::Box::new(gtk::Orientation::Vertical, 12);
    let title = gtk::Label::new(Some(app.tr("Abrir proyecto", "Open project")));
    translated(&title, |w, en| {
        w.set_text(if en { "Open project" } else { "Abrir proyecto" })
    });
    title.add_css_class("title-1");
    title.set_xalign(0.);
    layout.append(&crate::scenes::banner(&title));
    let toolbar = gtk::Box::new(gtk::Orientation::Horizontal, 6);
    let up = gtk::Button::from_icon_name("go-up-symbolic");
    translated(&up, |w, en| {
        w.set_tooltip_text(Some(if en {
            "Parent folder · Alt+↑"
        } else {
            "Subir carpeta · Alt+↑"
        }))
    });
    up.set_tooltip_text(Some(
        app.tr("Subir carpeta · Alt+↑", "Parent folder · Alt+↑"),
    ));
    let root = gtk::Button::from_icon_name("user-home-symbolic");
    translated(&root, |w, en| {
        w.set_tooltip_text(Some(if en {
            "Home folder"
        } else {
            "Carpeta personal"
        }))
    });
    root.set_tooltip_text(Some(app.tr("Carpeta personal", "Home folder")));
    let location = gtk::Label::new(None);
    location.set_ellipsize(gtk::pango::EllipsizeMode::Start);
    location.set_selectable(true);
    location.set_hexpand(true);
    location.set_xalign(0.);
    let hidden = gtk::CheckButton::with_label(app.tr("Ocultas", "Hidden"));
    translated(&hidden, |w, en| {
        w.set_label(Some(if en { "Hidden" } else { "Ocultas" }))
    });
    toolbar.append(&up);
    toolbar.append(&root);
    toolbar.append(&location);
    toolbar.append(&hidden);
    layout.append(&toolbar);
    let input = gtk::Box::new(gtk::Orientation::Horizontal, 6);
    let search = gtk::Entry::builder()
        .hexpand(true)
        .primary_icon_name("system-search-symbolic")
        .placeholder_text(app.tr("Buscar carpeta o pegar ruta…", "Find folder or paste path…"))
        .build();
    let open = gtk::Button::with_label(app.tr("Abrir", "Open"));
    translated(&open, |w, en| {
        w.set_label(if en { "Open" } else { "Abrir" })
    });
    open.add_css_class("suggested-action");
    input.append(&search);
    input.append(&open);
    layout.append(&input);
    let list = gtk::ListBox::new();
    list.add_css_class("boxed-list");
    let scroll = gtk::ScrolledWindow::builder()
        .child(&list)
        .vexpand(true)
        .build();
    layout.append(&scroll);
    let hint = gtk::Label::new(Some(app.tr(
        "↑ ↓ Seleccionar     → Explorar     Intro Abrir     Esc Volver",
        "↑ ↓ Select     → Browse     Enter Open     Esc Back",
    )));
    translated(&hint, |w, en| {
        w.set_text(if en {
            "↑ ↓ Select     → Browse     Enter Open     Esc Back"
        } else {
            "↑ ↓ Seleccionar     → Explorar     Intro Abrir     Esc Volver"
        })
    });
    hint.set_wrap(true);
    hint.add_css_class("dim-label");
    layout.append(&hint);
    let recent = gtk::Box::new(gtk::Orientation::Vertical, 4);
    let heading = gtk::Label::new(Some(app.tr("Proyectos recientes", "Recent projects")));
    translated(&heading, |w, en| {
        w.set_text(if en {
            "Recent projects"
        } else {
            "Proyectos recientes"
        })
    });
    heading.add_css_class("heading");
    heading.set_xalign(0.);
    let shortcuts = gtk::Box::new(gtk::Orientation::Horizontal, 6);
    recent.append(&heading);
    recent.append(
        &gtk::ScrolledWindow::builder()
            .child(&shortcuts)
            .vscrollbar_policy(gtk::PolicyType::Never)
            .build(),
    );
    layout.append(&recent);
    let folders = Rc::new(RefCell::new(Folders::new(app.cwd.clone())));
    let error = gtk::Label::new(None);
    error.add_css_class("error");
    error.set_wrap(true);
    error.set_visible(false);
    layout.append(&error);
    let launch = Rc::new({
        let state = state.clone();
        let book = book.downgrade();
        let error = error.clone();
        move |path: PathBuf| {
            let Some(book) = book.upgrade() else { return };
            let result = state.borrow_mut().open(path);
            match result {
                Ok(index) => {
                    let number = index as u32 + 1;
                    if number == book.n_pages() {
                        add_tab(&book, &state, index)
                    }
                    book.set_current_page(Some(number));
                    if let Some(page) = book.nth_page(Some(number)) {
                        page.child_focus(gtk::DirectionType::TabForward);
                    }
                }
                Err(e) => {
                    error.set_text(&e.to_string());
                    error.set_visible(true)
                }
            }
        }
    });
    let clone = gtk::Button::with_label(app.tr("Clonar URL", "Clone URL"));
    translated(&clone, |w, en| {
        w.set_label(if en { "Clone URL" } else { "Clonar URL" })
    });
    clone.set_tooltip_text(Some("Ctrl+Shift+O"));
    input.append(&clone);
    clone.connect_clicked({
        let launch = launch.clone();
        let folders = folders.clone();
        let state = state.clone();
        move |b| {
            if let Some(window) = b
                .root()
                .and_then(|root| root.downcast::<gtk::Window>().ok())
            {
                crate::clone::dialog(
                    &window,
                    &folders.borrow().base,
                    state.borrow().english,
                    launch.clone(),
                );
            }
        }
    });
    let refresh = Rc::new({
        let list = list.downgrade();
        let folders = folders.clone();
        let state = state.clone();
        let open = open.downgrade();
        move || {
            let app = state.borrow();
            let empty = app.tr("No hay carpetas que coincidan", "No matching folders");
            let here = app.tr("Abrir esta carpeta", "Open this folder");
            let browse = app.tr("Explorar carpeta", "Browse folder");
            let Some(list) = list.upgrade() else { return };
            while let Some(row) = list.first_child() {
                list.remove(&row)
            }
            let mut f = folders.borrow_mut();
            location.set_text(&f.base.display().to_string());
            let failure = f.filter().err();
            if let Some(button) = open.upgrade() {
                button.set_sensitive(!f.matches.is_empty())
            }
            error.set_visible(f.matches.is_empty());
            error.set_text(&failure.map_or_else(|| empty.to_string(), |e| e.to_string()));
            for path in &f.matches {
                let row = gtk::Box::new(gtk::Orientation::Horizontal, 10);
                row.set_margin_start(10);
                row.set_margin_end(6);
                row.set_margin_top(3);
                row.set_margin_bottom(3);
                let current = path == &f.base;
                row.append(&gtk::Image::from_icon_name(if current {
                    "folder-open-symbolic"
                } else {
                    "folder-symbolic"
                }));
                let title = if current {
                    format!("{}  ·  {}", name(path), here)
                } else {
                    name(path)
                };
                let label = gtk::Label::new(Some(&title));
                label.set_hexpand(true);
                label.set_xalign(0.);
                label.set_ellipsize(gtk::pango::EllipsizeMode::Middle);
                row.append(&label);
                row.set_tooltip_text(Some(&path.to_string_lossy()));
                let next = gtk::Button::builder()
                    .icon_name("go-next-symbolic")
                    .has_frame(false)
                    .build();
                next.set_tooltip_text(Some(browse));
                next.set_sensitive(!current);
                next.connect_clicked({
                    let list = list.downgrade();
                    move |b| {
                        if let Some(list) = list.upgrade()
                            && let Some(row) = b
                                .ancestor(gtk::ListBoxRow::static_type())
                                .and_then(|w| w.downcast::<gtk::ListBoxRow>().ok())
                        {
                            list.select_row(Some(&row));
                            row.activate();
                        }
                    }
                });
                row.append(&next);
                list.append(&row);
            }
            list.select_row(list.row_at_index(0).as_ref());
        }
    });
    let navigate = Rc::new({
        let folders = folders.clone();
        let refresh = refresh.clone();
        let search = search.downgrade();
        move |path: PathBuf| {
            let Some(search) = search.upgrade() else {
                return;
            };
            if folders.borrow_mut().navigate(&path).is_ok() {
                if search.text().is_empty() {
                    refresh()
                } else {
                    search.set_text("")
                }
            } else {
                search.set_text(&format!("{}/", path.display()));
            }
            search.grab_focus();
        }
    });
    let choose = Rc::new({
        let list = list.downgrade();
        let launch = launch.clone();
        let folders = folders.clone();
        move || {
            let Some(row) = list.upgrade().and_then(|l| l.selected_row()) else {
                return;
            };
            let path = folders.borrow().matches.get(row.index() as usize).cloned();
            if let Some(path) = path {
                launch(path)
            }
        }
    });
    open.connect_clicked({
        let choose = choose.clone();
        move |_| choose()
    });
    search.connect_activate(move |_| choose());
    list.connect_row_activated({
        let folders = folders.clone();
        let navigate = navigate.clone();
        let launch = launch.clone();
        move |_, row| {
            let path = folders.borrow().matches.get(row.index() as usize).cloned();
            if let Some(path) = path {
                if path == folders.borrow().base {
                    launch(path)
                } else {
                    navigate(path)
                }
            }
        }
    });
    up.connect_clicked({
        let folders = folders.clone();
        let navigate = navigate.clone();
        move |_| {
            let parent = folders.borrow().base.parent().map(PathBuf::from);
            if let Some(path) = parent {
                navigate(path)
            }
        }
    });
    root.connect_clicked(move |_| {
        if let Some(path) = std::env::home_dir() {
            navigate(path)
        }
    });
    hidden.connect_toggled({
        let folders = folders.clone();
        let refresh = refresh.clone();
        move |b| {
            folders.borrow_mut().hidden = b.is_active();
            refresh()
        }
    });
    search.connect_changed({
        let folders = folders.clone();
        let refresh = refresh.clone();
        move |s| {
            folders.borrow_mut().query = s.text().into();
            refresh()
        }
    });
    let keys = gtk::EventControllerKey::new();
    keys.set_propagation_phase(gtk::PropagationPhase::Capture);
    let input = search.downgrade();
    let choices = folders.clone();
    keys.connect_key_pressed(move |_, key, _, mods| {
        let index = list.selected_row().map_or(0, |r| r.index());
        match key {
            gdk::Key::O | gdk::Key::o
                if mods
                    .contains(gdk::ModifierType::CONTROL_MASK | gdk::ModifierType::SHIFT_MASK) =>
            {
                clone.emit_clicked()
            }
            gdk::Key::Up if mods.contains(gdk::ModifierType::ALT_MASK) => up.emit_clicked(),
            gdk::Key::Up | gdk::Key::Down => {
                if let Some(row) =
                    list.row_at_index(index + if key == gdk::Key::Up { -1 } else { 1 })
                {
                    list.select_row(Some(&row));
                    let adj = scroll.vadjustment();
                    let rect = row.allocation();
                    adj.clamp_page(rect.y() as f64, (rect.y() + rect.height()) as f64);
                }
            }
            gdk::Key::Right
                if mods.contains(gdk::ModifierType::ALT_MASK)
                    || input.upgrade().is_some_and(|s| {
                        s.position() == choices.borrow().query.chars().count() as i32
                    }) =>
            {
                if let Some(row) = list.selected_row() {
                    row.activate();
                }
            }
            _ => return glib::Propagation::Proceed,
        }
        glib::Propagation::Stop
    });
    search.add_controller(keys);
    translated(&search, {
        let refresh = refresh.clone();
        move |s, en| {
            s.set_placeholder_text(Some(if en {
                "Find folder or paste path…"
            } else {
                "Buscar carpeta o pegar ruta…"
            }));
            refresh()
        }
    });
    let reset = Rc::new({
        let state = state.clone();
        let search = search.downgrade();
        move || {
            let Some(search) = search.upgrade() else {
                return;
            };
            folders.borrow_mut().invalidate();
            search.set_text("");
            refresh();
            while let Some(item) = shortcuts.first_child() {
                shortcuts.remove(&item)
            }
            let model = state.borrow();
            recent.set_visible(!model.projects.is_empty());
            for path in &model.projects {
                let label = gtk::Label::new(Some(&model.recent_label(path)));
                label.set_max_width_chars(38);
                label.set_ellipsize(gtk::pango::EllipsizeMode::Middle);
                let button = gtk::Button::builder().child(&label).build();
                button.set_tooltip_text(Some(&path.display().to_string()));
                let path = path.clone();
                let launch = launch.clone();
                button.connect_clicked(move |_| launch(path.clone()));
                shortcuts.append(&button);
            }
            search.grab_focus();
        }
    });
    (layout, search, reset)
}

pub fn run(workspace: Workspace) -> Result<()> {
    let app = gtk::Application::builder()
        .application_id("io.trama.Desktop")
        .flags(gio::ApplicationFlags::NON_UNIQUE)
        .build();
    let state = Rc::new(RefCell::new(workspace));
    app.connect_activate(move |app| build_window(app, &state));
    if app.run_with_args(&["trama"]) != glib::ExitCode::SUCCESS {
        return Err("GTK".into());
    }
    Ok(())
}

fn build_window(app: &gtk::Application, state: &State) {
    let window = gtk::ApplicationWindow::builder()
        .application(app)
        .title("Trama")
        .default_width(960)
        .default_height(660)
        .build();
    let book = gtk::Notebook::builder()
        .scrollable(true)
        .show_border(false)
        .build();
    let css = gtk::CssProvider::new();
    preferences::apply(
        &css,
        &crate::settings::Settings::load(state.borrow().profile.settings()),
    );
    let (chooser, search, reset) = home(state, &book);
    let start = gtk::Label::new(Some(state.borrow().tr("Inicio", "Home")));
    translated(&start, |w, en| {
        w.set_text(if en { "Home" } else { "Inicio" })
    });
    book.append_page(&chooser, Some(&start));
    let plus = gtk::Button::builder()
        .icon_name("list-add-symbolic")
        .has_frame(false)
        .build();
    translated(&plus, |w, en| {
        w.set_tooltip_text(Some(if en {
            "Open project · Ctrl+T"
        } else {
            "Abrir proyecto · Ctrl+T"
        }))
    });
    plus.set_tooltip_text(Some(
        state
            .borrow()
            .tr("Abrir proyecto · Ctrl+T", "Open project · Ctrl+T"),
    ));
    let actions = gtk::Box::new(gtk::Orientation::Horizontal, 4);
    let prefs = gtk::Button::builder()
        .icon_name("emblem-system-symbolic")
        .has_frame(false)
        .build();
    prefs.set_tooltip_text(Some(state.borrow().tr("F9 Ajustes", "F9 Settings")));
    translated(&prefs, |b, en| {
        b.set_tooltip_text(Some(if en { "F9 Settings" } else { "F9 Ajustes" }))
    });
    prefs.connect_clicked({
        let window = window.downgrade();
        let state = state.clone();
        let css = css.clone();
        move |_| {
            if let Some(window) = window.upgrade() {
                preferences::open(&window, &state, &css)
            }
        }
    });
    actions.append(&prefs);
    actions.append(&plus);
    book.set_action_widget(&actions, gtk::PackType::End);
    let last = Rc::new(Cell::new(0u32));
    book.connect_switch_page({
        let last = last.clone();
        let reset = reset.clone();
        let window = window.downgrade();
        move |book, page, n| {
            let Some(window) = window.upgrade() else {
                return;
            };
            if n == 0 {
                window.set_title(Some("Trama"));
                reset();
            } else {
                last.set(n);
                if let Some(path) = book.tab_label(page).and_then(|label| label.tooltip_text()) {
                    window.set_title(Some(&format!(
                        "{} — Trama",
                        name(std::path::Path::new(path.as_str()))
                    )));
                }
            }
        }
    });
    book.connect_page_removed({
        let state = state.clone();
        let last = last.clone();
        move |book, _, n| {
            if n > 0 {
                state.borrow_mut().tabs.remove(n as usize - 1);
                let prev = last.get();
                last.set(book.current_page().filter(|n| *n > 0).unwrap_or_else(|| {
                    if prev > n {
                        prev - 1
                    } else {
                        prev.min(book.n_pages().saturating_sub(1))
                    }
                }));
            }
        }
    });
    plus.connect_clicked({
        let book = book.downgrade();
        let search = search.clone();
        move |_| {
            if let Some(book) = book.upgrade() {
                if book.current_page() == Some(0) {
                    search.grab_focus();
                    search.select_region(0, -1);
                } else {
                    book.set_current_page(Some(0));
                    search.grab_focus();
                }
            }
        }
    });
    let keys = gtk::EventControllerKey::new();
    keys.set_propagation_phase(gtk::PropagationPhase::Capture);
    let weak = window.downgrade();
    let tabs = book.clone();
    keys.connect_key_pressed(move |_, key, _, mods| {
        let ctrl = mods.contains(gdk::ModifierType::CONTROL_MASK);
        let current = tabs.current_page().unwrap_or(0);
        let count = tabs.n_pages() - 1;
        match key {
            gdk::Key::F10 => {
                if let Some(window) = weak.upgrade() {
                    window.close()
                }
            }
            gdk::Key::F9 => prefs.emit_clicked(),
            gdk::Key::F1 => plus.emit_clicked(),
            gdk::Key::t | gdk::Key::o if ctrl && !mods.contains(gdk::ModifierType::SHIFT_MASK) => {
                plus.emit_clicked()
            }
            gdk::Key::w if ctrl && current > 0 => tabs.remove_page(Some(current)),
            gdk::Key::Escape | gdk::Key::w
                if current == 0 && count > 0 && (ctrl || key == gdk::Key::Escape) =>
            {
                tabs.set_current_page(Some(last.get().clamp(1, count)))
            }
            gdk::Key::Page_Up | gdk::Key::Page_Down if ctrl && count > 0 => {
                let n = if key == gdk::Key::Page_Up {
                    if current <= 1 { count } else { current - 1 }
                } else {
                    current % count + 1
                };
                tabs.set_current_page(Some(n))
            }
            _ => return glib::Propagation::Proceed,
        }
        glib::Propagation::Stop
    });
    window.add_controller(keys);

    gtk::style_context_add_provider_for_display(
        &gtk::prelude::WidgetExt::display(&window),
        &css,
        gtk::STYLE_PROVIDER_PRIORITY_APPLICATION,
    );
    window.set_child(Some(&book));
    reset();
    window.present();
    search.grab_focus();
}
