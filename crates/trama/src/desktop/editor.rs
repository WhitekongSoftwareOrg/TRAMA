use gtk::{gdk, glib, prelude::*};
use std::rc::Rc;
use trama_core::edit::Draft;

pub fn open(parent: &gtk::Window, draft: Draft, en: bool, finished: Rc<dyn Fn()>) {
    let tr = move |es: &'static str, english: &'static str| if en { english } else { es };
    let dialog = gtk::Window::builder()
        .transient_for(parent)
        .modal(true)
        .title(tr("Editar Markdown", "Edit Markdown"))
        .default_width(760)
        .default_height(530)
        .build();
    let content = gtk::Box::new(gtk::Orientation::Vertical, 10);
    content.set_margin_top(16);
    content.set_margin_bottom(16);
    content.set_margin_start(16);
    content.set_margin_end(16);
    dialog.set_child(Some(&content));
    let path = gtk::Label::new(Some(&draft.path.to_string_lossy()));
    path.set_selectable(true);
    path.set_xalign(0.);
    path.set_wrap(true);
    path.set_wrap_mode(gtk::pango::WrapMode::Char);
    content.append(&path);
    let view = gtk::TextView::builder()
        .monospace(true)
        .wrap_mode(gtk::WrapMode::WordChar)
        .left_margin(12)
        .right_margin(12)
        .top_margin(12)
        .bottom_margin(12)
        .build();
    let buffer = view.buffer();
    buffer.set_text(&draft.original);
    buffer.place_cursor(&buffer.start_iter());
    content.append(
        &gtk::ScrolledWindow::builder()
            .vexpand(true)
            .child(&view)
            .build(),
    );
    let note = gtk::Label::new(None);
    note.set_wrap(true);
    note.set_xalign(0.);
    note.set_visible(false);
    content.append(&note);
    let controls = gtk::Box::new(gtk::Orientation::Horizontal, 8);
    controls.set_halign(gtk::Align::End);
    let cancel = gtk::Button::with_label(tr("Cancelar", "Cancel"));
    let save = gtk::Button::with_label(tr("Guardar · Ctrl+S", "Save · Ctrl+S"));
    save.add_css_class("suggested-action");
    let keep = gtk::Button::with_label(tr("Seguir editando", "Keep editing"));
    let discard = gtk::Button::with_label(tr("Descartar cambios", "Discard changes"));
    discard.add_css_class("destructive-action");
    for b in [&cancel, &save, &keep, &discard] {
        controls.append(b)
    }
    content.append(&controls);
    let confirm = Rc::new({
        let buttons = [
            cancel.downgrade(),
            save.downgrade(),
            keep.downgrade(),
            discard.downgrade(),
        ];
        let view = view.downgrade();
        let note = note.clone();
        move |ask: bool| {
            for (i, b) in buttons.iter().enumerate() {
                if let Some(b) = b.upgrade() {
                    b.set_visible(ask == (i >= 2))
                }
            }
            note.set_visible(ask);
            if let Some(view) = view.upgrade() {
                view.set_editable(!ask);
                if ask {
                    note.set_text(tr(
                        "Hay cambios sin guardar. ¿Descartar el borrador?",
                        "Unsaved changes. Discard this draft?",
                    ));
                    if let Some(button) = buttons[2].upgrade() {
                        button.grab_focus();
                    }
                } else {
                    view.grab_focus();
                }
            }
        }
    });
    let text = move || {
        buffer
            .text(&buffer.start_iter(), &buffer.end_iter(), true)
            .to_string()
    };
    let draft = Rc::new(draft);
    let weak = dialog.downgrade();
    let finish = Rc::new(move || {
        if let Some(window) = weak.upgrade() {
            window.destroy();
            finished()
        }
    });
    dialog.connect_close_request({
        let draft = draft.clone();
        let confirm = confirm.clone();
        let finish = finish.clone();
        let text = text.clone();
        move |_| {
            if text() == draft.original {
                finish()
            } else {
                confirm(true)
            }
            glib::Propagation::Stop
        }
    });
    let weak = dialog.downgrade();
    cancel.connect_clicked(move |_| {
        if let Some(d) = weak.upgrade() {
            d.close()
        }
    });
    keep.connect_clicked({
        let confirm = confirm.clone();
        move |_| confirm(false)
    });
    discard.connect_clicked({
        let finish = finish.clone();
        move |_| finish()
    });
    save.connect_clicked(move |_| match draft.save(&text()) {
        Ok(()) => finish(),
        Err(e) => {
            note.set_text(e.message(en));
            note.set_visible(true)
        }
    });
    let keys = gtk::EventControllerKey::new();
    keys.set_propagation_phase(gtk::PropagationPhase::Capture);
    keys.connect_key_pressed(move |_, key, _, mods| {
        let ctrl = mods.contains(gdk::ModifierType::CONTROL_MASK);
        let asking = discard.is_visible();
        match key {
            gdk::Key::Escape if asking => keep.emit_clicked(),
            gdk::Key::d if ctrl && asking => discard.emit_clicked(),
            gdk::Key::s if ctrl && !asking => save.emit_clicked(),
            gdk::Key::w if ctrl => cancel.emit_clicked(),
            gdk::Key::Escape | gdk::Key::F10 => cancel.emit_clicked(),
            _ => return glib::Propagation::Proceed,
        }
        glib::Propagation::Stop
    });
    dialog.add_controller(keys);
    dialog.present();
    confirm(false);
}
