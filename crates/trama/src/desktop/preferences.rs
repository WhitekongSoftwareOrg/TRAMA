use super::State;
use crate::settings::Settings;
use gtk::{gdk, glib, prelude::*};
use std::{cell::RefCell, rc::Rc};

type Listener = Box<dyn Fn(bool) -> bool>;
thread_local! {static LANGUAGE:RefCell<Vec<Listener>>=RefCell::new(Vec::new());}

// Las vistas cerradas no deben quedar retenidas por los ajustes.
pub fn translated<T: IsA<gtk::Widget> + Clone + 'static>(
    widget: &T,
    update: impl Fn(&T, bool) + 'static,
) {
    let weak = widget.downgrade();
    LANGUAGE.with(|l| {
        l.borrow_mut().push(Box::new(move |en| {
            if let Some(w) = weak.upgrade() {
                update(&w, en);
                true
            } else {
                false
            }
        }));
    })
}
fn translate(en: bool) {
    LANGUAGE.with(|l| {
        let mut listeners = l.take();
        listeners.retain(|f| f(en));
        l.borrow_mut().extend(listeners);
    })
}

pub fn apply(css: &gtk::CssProvider, prefs: &Settings) {
    let (bg, fg, accent) = prefs.colors();
    let font = prefs
        .family()
        .map(|name| format!("font-family: \"{name}\", monospace;"))
        .unwrap_or_default();
    let size = if prefs.size > 0 {
        format!("font-size: {}pt;", prefs.size)
    } else {
        String::new()
    };
    let base = include_str!("../desktop.css").replace("#60adff", accent);
    css.load_from_data(&format!(r#"
    window, notebook, notebook > stack, list, textview, textview text, entry, scrolledwindow, viewport {{
        background-color: {bg}; color:{fg};
    }}
    button, notebook > header {{background-image:none; background-color:mix({bg},{fg},0.09); color:{fg}; border-color:alpha({fg},0.22);}}
    notebook > header tab, label {{color:inherit;}}
    button:hover, button:checked, row:selected, button.suggested-action {{background-color:mix({bg},{accent},0.28);color:{fg};}}
    button:focus-visible, entry:focus-within {{outline-color:{accent};}}
    textview, vte-terminal {{ {font} {size} }}
    {base}
    "#));
}

pub fn open(parent: &gtk::ApplicationWindow, state: &State, css: &gtk::CssProvider) {
    let saved = Settings::load(state.borrow().profile.settings());
    let draft = Rc::new(RefCell::new(saved.clone()));
    let dialog = gtk::Window::builder()
        .transient_for(parent)
        .modal(true)
        .destroy_with_parent(true)
        .title(state.borrow().tr("Ajustes", "Settings"))
        .default_width(430)
        .build();
    let content = gtk::Box::new(gtk::Orientation::Vertical, 10);
    content.set_margin_start(20);
    content.set_margin_end(20);
    content.set_margin_top(18);
    content.set_margin_bottom(18);
    dialog.set_child(Some(&content));
    let mut fields = Vec::new();
    let mut buttons = Vec::new();
    let accent = gtk::Entry::builder()
        .max_length(7)
        .text(&saved.accent)
        .build();
    let error = gtk::Label::new(None);
    error.set_wrap(true);
    let cancel = gtk::Button::new();
    let save = gtk::Button::new();
    save.add_css_class("suggested-action");
    for i in 0..6 {
        let row = gtk::Box::new(gtk::Orientation::Horizontal, 6);
        let label = gtk::Label::new(None);
        label.set_width_chars(10);
        label.set_xalign(0.);
        row.append(&label);
        let left = gtk::Button::with_label("‹");
        let right = gtk::Button::with_label("›");
        row.append(&left);
        let value = gtk::Label::new(None);
        value.set_ellipsize(gtk::pango::EllipsizeMode::End);
        if i == 1 {
            accent.set_hexpand(true);
            row.append(&accent)
        } else {
            value.set_hexpand(true);
            row.append(&value)
        }
        row.append(&right);
        fields.push((label, value));
        buttons.push((left, right));
        content.append(&row)
    }
    content.append(&error);
    let actions = gtk::Box::new(gtk::Orientation::Horizontal, 8);
    actions.set_halign(gtk::Align::End);
    actions.append(&cancel);
    actions.append(&save);
    content.append(&actions);
    let refresh = Rc::new({
        let draft = draft.clone();
        let css = css.clone();
        let cancel = cancel.downgrade();
        let save = save.downgrade();
        let accent = accent.downgrade();
        let dialog = dialog.downgrade();
        move || {
            let d = draft.borrow().clone();
            for ((label, value), (title, text)) in
                fields.iter().zip(d.labels().into_iter().zip(d.values()))
            {
                label.set_text(title);
                value.set_text(&text);
                value.set_tooltip_text(Some(&text));
            }
            if let Some(b) = cancel.upgrade() {
                b.set_label(if d.english { "Cancel" } else { "Cancelar" })
            }
            if let Some(b) = save.upgrade() {
                b.set_label(if d.english { "Save" } else { "Guardar" })
            }
            if let Some(w) = dialog.upgrade() {
                w.set_title(Some(if d.english { "Settings" } else { "Ajustes" }))
            }
            if let Some(entry) = accent.upgrade()
                && entry.text() != d.accent
            {
                entry.set_text(&d.accent)
            }
            apply(&css, &d)
        }
    });
    refresh();
    for (i, (left, right)) in buttons.iter().enumerate() {
        for (button, delta) in [(left, -1), (right, 1)] {
            let refresh = refresh.clone();
            let draft = draft.clone();
            button.connect_clicked(move |_| {
                draft.borrow_mut().cycle(i, delta);
                refresh()
            });
        }
    }
    accent.connect_changed({
        let draft = draft.clone();
        let css = css.clone();
        move |e| {
            draft.borrow_mut().accent = e.text().into();
            apply(&css, &draft.borrow())
        }
    });
    let weak = dialog.downgrade();
    cancel.connect_clicked(move |_| {
        if let Some(d) = weak.upgrade() {
            d.close()
        }
    });
    dialog.connect_close_request({
        let css = css.clone();
        move |_| {
            apply(&css, &saved);
            glib::Propagation::Proceed
        }
    });
    let weak = dialog.downgrade();
    let state = state.clone();
    save.connect_clicked(move |_| {
        let draft = draft.borrow();
        let changed = state.borrow().english != draft.english;
        let result = draft.save(&mut state.borrow_mut());
        match result {
            Ok(()) => {
                if changed {
                    translate(draft.english)
                }
                if let Some(w) = weak.upgrade() {
                    w.destroy()
                }
            }
            Err(e) => error.set_text(&e.to_string()),
        }
    });
    let keys = gtk::EventControllerKey::new();
    keys.set_propagation_phase(gtk::PropagationPhase::Capture);
    keys.connect_key_pressed(move |_, key, _, mods| {
        match key {
            gdk::Key::Escape | gdk::Key::F9 => cancel.emit_clicked(),
            gdk::Key::s if mods.contains(gdk::ModifierType::CONTROL_MASK) => save.emit_clicked(),
            _ => return glib::Propagation::Proceed,
        }
        glib::Propagation::Stop
    });
    dialog.add_controller(keys);
    dialog.present();
    buttons[0].0.grab_focus();
}
