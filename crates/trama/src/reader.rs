use crate::workspace::Project;
use gtk::prelude::*;
use std::{
    cell::{Cell, RefCell},
    rc::Rc,
};
use trama_core::catalog::{Filter, Group};

fn table_row(fields: [String; 4], wide: bool, header: bool) -> gtk::Box {
    let row = gtk::Box::new(
        if wide {
            gtk::Orientation::Horizontal
        } else {
            gtk::Orientation::Vertical
        },
        4,
    );
    row.set_homogeneous(wide);
    row.set_margin_top(5);
    for (i, text) in fields.into_iter().enumerate() {
        if !wide && text.is_empty() {
            continue;
        }
        let field = gtk::Label::builder()
            .label(&text)
            .wrap(true)
            .wrap_mode(gtk::pango::WrapMode::WordChar)
            .xalign(0.)
            .yalign(0.)
            .hexpand(true)
            .build();
        field.add_css_class(if i == 0 || header {
            "heading"
        } else {
            "dim-label"
        });
        row.append(&field);
    }
    row
}

pub fn new(
    state: &Rc<RefCell<Project>>,
    files: &gtk::Button,
    edit: &gtk::Button,
    delete: &gtk::Button,
    tree: &gtk::ToggleButton,
    project_view: &gtk::Box,
) -> gtk::Paned {
    let layout = gtk::Box::new(gtk::Orientation::Vertical, 8);
    let bar = gtk::Box::new(gtk::Orientation::Horizontal, 4);
    let tools = gtk::Box::new(gtk::Orientation::Horizontal, 4);

    crate::desktop::translated(tree, |b, en| {
        b.set_label(match (en, b.is_active()) {
            (false, false) => "Árbol Git",
            (true, false) => "Git tree",
            (false, true) => "Especificaciones",
            (true, true) => "Specifications",
        })
    });
    tree.set_label(state.borrow().tr("Árbol Git", "Git tree"));
    tools.append(tree);
    tools.append(&bar);
    layout.append(
        &gtk::ScrolledWindow::builder()
            .child(&tools)
            .vscrollbar_policy(gtk::PolicyType::Never)
            .build(),
    );

    let groups = gtk::FlowBox::builder()
        .selection_mode(gtk::SelectionMode::None)
        .min_children_per_line(1)
        .max_children_per_line(4)
        .halign(gtk::Align::Start)
        .visible(false)
        .build();
    layout.append(&groups);
    let complete = gtk::Button::new();
    complete.set_halign(gtk::Align::Start);
    complete.add_css_class("suggested-action");
    layout.append(&complete);
    let warning = gtk::Label::new(None);
    warning.add_css_class("error");
    warning.set_wrap(true);
    warning.set_wrap_mode(gtk::pango::WrapMode::Char);
    warning.set_lines(3);
    warning.set_ellipsize(gtk::pango::EllipsizeMode::End);
    warning.set_visible(false);
    layout.append(&warning);
    let list = gtk::ListBox::new();
    let text = gtk::TextView::builder()
        .editable(false)
        .left_margin(18)
        .right_margin(18)
        .top_margin(12)
        .bottom_margin(12)
        .wrap_mode(gtk::WrapMode::WordChar)
        .build();
    let pane = gtk::Paned::builder()
        .orientation(gtk::Orientation::Horizontal)
        .vexpand(true)
        .position(280)
        .build();
    let side = gtk::Stack::new();
    let column = gtk::Box::new(gtk::Orientation::Vertical, 6);
    let header = gtk::Box::new(gtk::Orientation::Vertical, 0);
    column.append(&header);
    let list_scroll = gtk::ScrolledWindow::builder()
        .hscrollbar_policy(gtk::PolicyType::Never)
        .child(&list)
        .vexpand(true)
        .build();
    let map = gtk::DrawingArea::new();
    map.set_content_height(18);
    column.append(&list_scroll);
    column.append(&map);
    side.add_named(&column, Some("list"));
    let graph = gtk::TextView::builder()
        .monospace(true)
        .editable(false)
        .wrap_mode(gtk::WrapMode::Char)
        .build();
    side.add_named(
        &gtk::ScrolledWindow::builder().child(&graph).build(),
        Some("graph"),
    );
    pane.set_start_child(Some(&side));
    let history = Rc::new(RefCell::new(crate::history::View::default()));
    let compare = gtk::Button::with_label(state.borrow().tr("Otra base", "Next base"));
    let documents = gtk::ToggleButton::with_label(state.borrow().tr("Leer base", "Read base"));
    crate::desktop::translated(&compare, |b, en| {
        b.set_label(if en { "Next base" } else { "Otra base" })
    });
    crate::desktop::translated(&documents, |b, en| {
        b.set_label(if en { "Read base" } else { "Leer base" })
    });
    let choices = gtk::Box::new(gtk::Orientation::Horizontal, 4);
    choices.append(&compare);
    choices.append(&documents);
    choices.set_visible(false);
    tools.append(&choices);
    compare.connect_clicked({
        let history = history.clone();
        let buffer = graph.buffer();
        move |_| {
            history.borrow_mut().cycle();
            buffer.set_text("…")
        }
    });
    documents.connect_toggled({
        let history = history.clone();
        let buffer = graph.buffer();
        move |_| {
            history.borrow_mut().toggle_documents();
            buffer.set_text("…")
        }
    });
    let previous = gtk::Button::with_label("←");
    let next = gtk::Button::with_label("→");
    for (button, delta) in [(&previous, -1), (&next, 1)] {
        button.set_visible(false);
        choices.append(button);
        let history = history.clone();
        let buffer = graph.buffer();
        button.connect_clicked(move |_| {
            history.borrow_mut().step(delta);
            buffer.set_text("…");
        });
        let weak = button.downgrade();
        documents.connect_toggled(move |b| {
            if let Some(button) = weak.upgrade() {
                button.set_visible(b.is_active())
            }
        });
    }
    let keys = gtk::EventControllerKey::new();
    keys.set_propagation_phase(gtk::PropagationPhase::Capture);
    keys.connect_key_pressed(move |_, key, _, mods| {
        if documents.is_active() && matches!(key, gtk::gdk::Key::Left | gtk::gdk::Key::Right) {
            if key == gtk::gdk::Key::Left {
                previous.emit_clicked()
            } else {
                next.emit_clicked()
            }
            return gtk::glib::Propagation::Stop;
        }
        if mods.contains(gtk::gdk::ModifierType::CONTROL_MASK) {
            match key {
                gtk::gdk::Key::b => compare.emit_clicked(),
                gtk::gdk::Key::r => documents.set_active(!documents.is_active()),
                _ => return gtk::glib::Propagation::Proceed,
            }
            return gtk::glib::Propagation::Stop;
        }
        gtk::glib::Propagation::Proceed
    });
    graph.add_controller(keys);
    tree.connect_toggled({
        let graph = graph.clone();
        let groups = groups.clone();
        let delete = delete.downgrade();
        let state = state.clone();
        let bar = bar.downgrade();
        let history = history.clone();
        let buffer = graph.buffer();
        move |toggle| {
            let mut model = state.borrow_mut();
            let open = toggle.is_active();
            choices.set_visible(open);
            groups.set_visible(!open && model.catalog.filter == Filter::Changes);
            if let Some(b) = delete.upgrade() {
                b.set_visible(!open)
            }
            if let Some(bar) = bar.upgrade() {
                bar.set_visible(!open)
            }
            history.borrow_mut().reset();
            if open {
                toggle.set_label(model.tr("Especificaciones", "Specifications"));
                buffer.set_text("…");
                history.borrow_mut().poll(&mut model);
                side.set_visible_child_name("graph");
                graph.grab_focus();
            } else {
                toggle.set_label(model.tr("Árbol Git", "Git tree"));
                side.set_visible_child_name("list");
            }
        }
    });
    let scroll = gtk::ScrolledWindow::builder().child(&text).build();
    pane.set_end_child(Some(&scroll));
    layout.append(&pane);
    let explorer = crate::explorer::panel(state, files, &layout);
    let copy = gtk::Button::with_label(state.borrow().tr("Copiar", "Copy"));
    crate::desktop::translated(&copy, |b, en| {
        b.set_label(if en { "Copy" } else { "Copiar" })
    });
    copy.connect_clicked({
        let state = state.clone();
        move |b| {
            if let Some(doc) = state.borrow().catalog.read() {
                b.clipboard().set_text(&doc.text)
            }
        }
    });
    let read = Rc::new({
        let delete = delete.downgrade();
        let complete = complete.downgrade();
        let copy = copy.clone();
        let edit = edit.downgrade();
        let refresh_files = explorer.refresh;
        let text = text.downgrade();
        let displayed = RefCell::new(None);
        let adjustment = scroll.vadjustment();
        let state = state.clone();
        move || {
            refresh_files();
            if let Some(view) = text.upgrade() {
                let model = state.borrow();
                let doc = model.catalog.read();
                copy.set_sensitive(doc.is_some());
                if let Some(b) = delete.upgrade() {
                    b.set_tooltip_text(Some(
                        model.tr("Borrar (Ctrl+Supr)", "Delete (Ctrl+Delete)"),
                    ));
                    b.set_sensitive(crate::deletion::available(&model))
                }
                if let Some(b) = complete.upgrade() {
                    b.set_label(model.tr("Marcar como completada", "Mark as completed"));
                    b.set_visible(
                        model.closing.is_none()
                            && crate::completion::Request::from_project(&model).is_some(),
                    );
                }
                if let Some(b) = edit.upgrade() {
                    b.set_sensitive(
                        model.closing.is_none()
                            && trama_core::edit::Draft::target(&model.catalog, model.editor_root())
                                .is_some(),
                    )
                }
                if let Some(doc) = doc {
                    let identity = (doc.path.clone(), doc.text.clone());
                    let previous = displayed.replace(Some(identity));
                    if previous
                        .as_ref()
                        .is_some_and(|(path, text)| path == &doc.path && text == &doc.text)
                    {
                        return;
                    }
                    let same = previous.is_some_and(|(path, _)| path == doc.path);
                    let value = if same { adjustment.value() } else { 0. };
                    crate::preview::display(&view, &doc.text);
                    let adjustment = adjustment.clone();
                    gtk::glib::idle_add_local_once(move || adjustment.set_value(value));
                } else {
                    displayed.take();
                    view.buffer().set_text(model.empty_message())
                }
            }
        }
    });
    let wide = Rc::new(Cell::new(false));
    let refresh = Rc::new({
        let wide = wide.clone();
        let map = map.downgrade();
        let scroll = list_scroll.vadjustment();
        let list = list.downgrade();
        let state = state.clone();
        let read = read.clone();
        move || {
            if let Some(list) = list.upgrade() {
                while let Some(row) = list.first_child() {
                    list.remove(&row)
                }
                let model = state.borrow();
                warning.set_visible(model.message().is_some());
                warning.set_text(model.message().unwrap_or_default());
                let c = &model.catalog;
                let page = c.page();
                if let Some(old) = header.first_child() {
                    header.remove(&old)
                }
                header.set_visible(wide.get() && !c.visible.is_empty());
                if wide.get() {
                    header.append(&table_row(model.headers().map(str::to_owned), true, true))
                }
                if let Some(map) = map.upgrade() {
                    map.set_visible(!c.visible.is_empty());
                    if map.content_height() == 0 {
                        map.set_content_height(18)
                    }
                    map.queue_draw();
                }
                if page.start > 0 {
                    list.append(&gtk::Label::new(Some(model.tr("Anterior", "Previous"))))
                }
                if c.visible.is_empty() {
                    let empty = gtk::Label::new(Some(model.tr("Sin resultados", "No results")));
                    let placeholder = gtk::ListBoxRow::builder()
                        .child(&empty)
                        .activatable(false)
                        .selectable(false)
                        .focusable(false)
                        .build();
                    list.append(&placeholder);
                }
                for i in page.clone() {
                    let mut fields = model.fields(&c.entries[c.visible[i]]);
                    if c.selected == i && c.pinned.is_none() {
                        fields[0].insert_str(0, "▌ ")
                    }
                    let row = gtk::Box::new(gtk::Orientation::Vertical, 4);
                    row.append(&table_row(fields, wide.get(), false));
                    row.append(&gtk::Separator::new(gtk::Orientation::Horizontal));
                    list.append(&row);
                    if c.selected == i && c.pinned.is_none() {
                        list.select_row(
                            list.row_at_index(
                                (i - page.start + usize::from(page.start > 0)) as i32,
                            )
                            .as_ref(),
                        )
                    }
                }
                if page.end < c.visible.len() {
                    list.append(&gtk::Label::new(Some(model.tr("Siguiente", "Next"))))
                }
                drop(model);
                if let Some(row) = list.selected_row() {
                    let scroll = scroll.clone();
                    row.add_tick_callback(move |row, _| {
                        let bounds = row.allocation();
                        if bounds.height() < 1 {
                            return gtk::glib::ControlFlow::Continue;
                        }
                        scroll.clamp_page(bounds.y() as f64, (bounds.y() + bounds.height()) as f64);
                        gtk::glib::ControlFlow::Break
                    });
                }
                read();
            }
        }
    });
    complete.connect_clicked({
        let state = state.clone();
        let refresh = refresh.clone();
        move |_| {
            let mut p = state.borrow_mut();
            if let Some(request) = crate::completion::Request::from_project(&p) {
                p.complete(request)
            }
            drop(p);
            refresh()
        }
    });
    crate::activity::desktop(state, &map, refresh.clone());
    list.connect_row_activated({
        let state = state.clone();
        let refresh = refresh.clone();
        move |list, row| {
            let mut model = state.borrow_mut();
            let c = &mut model.catalog;
            if c.visible.is_empty() {
                return;
            }
            let start = c.page().start;
            let index = row.index() as usize;
            c.select(start + index - usize::from(start > 0));
            drop(model);
            refresh();
            if let Some(selected) = list.selected_row() {
                selected.grab_focus();
            }
        }
    });
    let model = state.borrow();
    let first = gtk::ToggleButton::new();
    first.set_active(true);
    let mut group_keys = vec![];
    for group in Group::OPTIONS {
        let button = if group == Group::All {
            first.clone()
        } else {
            let button = gtk::ToggleButton::new();
            button.set_group(Some(&first));
            button
        };
        button.set_label(group.label(model.english));
        crate::desktop::translated(&button, move |b, en| b.set_label(group.label(en)));
        groups.insert(&button, -1);
        group_keys.push(button.downgrade());
        let state = state.clone();
        let refresh = refresh.clone();
        button.connect_toggled(move |b| {
            if b.is_active() {
                state.borrow_mut().catalog.subgroup(group);
                refresh();
            }
        });
    }
    let all = gtk::ToggleButton::with_label(model.tr("Todas", "All"));
    all.set_active(true);
    let mut filter_keys = vec![];
    for (button, filter) in [
        (all.clone(), Filter::All),
        (
            gtk::ToggleButton::with_label(model.tr("Cambios", "Changes")),
            Filter::Changes,
        ),
        (
            gtk::ToggleButton::with_label(model.tr("Vigentes", "Current")),
            Filter::Specs,
        ),
        (
            gtk::ToggleButton::with_label(model.tr("Pendientes", "Pending")),
            Filter::Pending,
        ),
    ] {
        if button != all {
            button.set_group(Some(&all))
        }
        crate::desktop::translated(&button, move |b, en| {
            b.set_label(
                if en {
                    ["All", "Changes", "Current", "Pending"]
                } else {
                    ["Todas", "Cambios", "Vigentes", "Pendientes"]
                }[filter as usize],
            )
        });
        bar.append(&button);
        filter_keys.push(button.downgrade());
        let state = state.clone();
        let refresh = refresh.clone();
        let groups = groups.clone();
        let first = first.clone();
        button.connect_toggled(move |b| {
            if b.is_active() {
                let mut model = state.borrow_mut();
                let query = model.catalog.query.clone();
                model.catalog.search(filter, query);
                drop(model);
                groups.set_visible(filter == Filter::Changes);
                if filter == Filter::Changes {
                    first.set_active(true)
                }
                refresh()
            }
        });
    }
    let search = gtk::SearchEntry::new();
    search.set_text(&model.catalog.query);
    bar.append(&search);
    let shortcuts = gtk::EventControllerKey::new();
    shortcuts.set_propagation_phase(gtk::PropagationPhase::Capture);
    shortcuts.connect_key_pressed({
        use gtk::gdk::{Key, ModifierType};
        let search = search.downgrade();
        let tree = tree.downgrade();
        let state = state.clone();
        move |controller, key, _, mods| {
            use gtk::glib::Propagation::{Proceed, Stop};
            if state.borrow().files.visible
                || controller
                    .widget()
                    .and_then(|w| w.root())
                    .and_then(|r| r.focus())
                    .is_some_and(|w| w.is::<vte4::Terminal>())
            {
                return Proceed;
            }
            let Some(tree) = tree.upgrade() else {
                return Proceed;
            };
            if key == Key::f && mods.contains(ModifierType::CONTROL_MASK) {
                tree.set_active(false);
                if let Some(s) = search.upgrade() {
                    s.grab_focus();
                    s.select_region(0, -1);
                }
                return Stop;
            }
            if !mods.contains(ModifierType::ALT_MASK) {
                return Proceed;
            }
            let Some(n) = key
                .to_unicode()
                .and_then(|ch| ch.to_digit(10))
                .filter(|n| (1..=4).contains(n))
            else {
                return Proceed;
            };
            tree.set_active(false);
            if mods.contains(ModifierType::CONTROL_MASK) {
                if let Some(btn) = filter_keys[1].upgrade() {
                    btn.set_active(true)
                }
                if let Some(btn) = group_keys[n as usize - 1].upgrade() {
                    btn.set_active(true)
                }
            } else if let Some(btn) = filter_keys[n as usize - 1].upgrade() {
                btn.set_active(true)
            }
            Stop
        }
    });
    project_view.add_controller(shortcuts);
    search.connect_search_changed({
        let state = state.clone();
        let refresh = refresh.clone();
        move |s| {
            let mut model = state.borrow_mut();
            let filter = model.catalog.filter;
            model.catalog.search(filter, s.text().to_string());
            drop(model);
            refresh();
        }
    });
    for (label, delta) in [("←", -1), ("→", 1)] {
        let button = gtk::Button::with_label(label);
        bar.append(&button);
        let state = state.clone();
        let read = read.clone();
        button.connect_clicked(move |_| {
            state.borrow_mut().catalog.change_document(delta);
            read();
        });
    }
    copy.set_tooltip_text(Some("Ctrl+Y"));
    bar.append(&copy);
    bar.append(edit);

    delete.connect_clicked({
        let state = state.clone();
        let refresh = refresh.clone();
        move |button| {
            let Some(parent) = button.root().and_then(|w| w.downcast::<gtk::Window>().ok()) else {
                return;
            };
            let p = state.borrow();
            let request = crate::deletion::Request::prepare(&p);
            let alert = gtk::AlertDialog::builder()
                .message(p.tr("Confirmar borrado", "Confirm deletion"))
                .buttons([
                    p.tr("Cancelar", "Cancel"),
                    request.as_ref().map_or("", |r| r.label()),
                ])
                .default_button(0)
                .cancel_button(0)
                .modal(true)
                .build();
            drop(p);
            let request = match request {
                Ok(req) => req,
                Err(e) => {
                    state.borrow_mut().outcome = Some(e.to_string());
                    refresh();
                    return;
                }
            };
            alert.set_detail(&request.detail);
            let state = state.clone();
            let refresh = refresh.clone();
            alert.choose(
                Some(&parent),
                None::<&gtk::gio::Cancellable>,
                move |answer| {
                    if matches!(answer, Ok(1)) {
                        request.confirm(&mut state.borrow_mut());
                        refresh();
                    }
                },
            );
        }
    });
    edit.connect_clicked({
        let state = state.clone();
        let refresh = refresh.clone();
        move |button| {
            let Some(parent) = button.root().and_then(|w| w.downcast::<gtk::Window>().ok()) else {
                return;
            };
            let model = state.borrow();
            let result = trama_core::edit::Draft::open(&model.catalog, model.editor_root());
            let en = model.english;
            drop(model);
            match result {
                Ok(draft) => {
                    let state = state.clone();
                    let refresh = refresh.clone();
                    crate::desktop::editor::open(
                        &parent,
                        draft,
                        en,
                        Rc::new(move || {
                            state.borrow_mut().reload();
                            refresh()
                        }),
                    )
                }
                Err(e) => {
                    state.borrow_mut().warning = Some(e.message(en).into());
                    refresh()
                }
            }
        }
    });
    crate::desktop::translated(&layout, {
        let refresh = refresh.clone();
        move |_, _| refresh()
    });
    drop(model);
    refresh();
    let tree = tree.clone();
    let weak = layout.downgrade();
    let state = state.clone();
    gtk::glib::timeout_add_local(std::time::Duration::from_millis(200), move || {
        let Some(layout) = weak.upgrade() else {
            return gtk::glib::ControlFlow::Break;
        };
        if layout.is_mapped() {
            let expanded = list_scroll.width() >= 620;
            if state.borrow_mut().poll_catalog() | (wide.replace(expanded) != expanded) {
                refresh()
            }
            if tree.is_active() && history.borrow_mut().poll(&mut state.borrow_mut()) {
                graph.buffer().set_text(history.borrow().text());
            }
        }
        gtk::glib::ControlFlow::Continue
    });
    explorer.pane
}
