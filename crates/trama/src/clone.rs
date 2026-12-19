#[cfg(feature = "gtk-reference")]
use gtk::{glib, prelude::*};
#[cfg(feature = "gtk-reference")]
use std::time::Duration;
#[cfg(feature = "gtk-reference")]
use std::{cell::RefCell, rc::Rc};
use std::{
    fs, io,
    os::unix::process::CommandExt,
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
};

fn repository(url: &str) -> Option<String> {
    if url.starts_with('-') || url.chars().any(char::is_control) {
        return None;
    }
    let path = if url.contains("://") {
        let uri = url::Url::parse(url).ok()?;
        if !matches!(
            uri.scheme(),
            "https" | "http" | "ssh" | "git" | "file" | "git+ssh" | "ssh+git"
        ) || (uri.scheme() != "file" && uri.host_str().is_none_or(|s| s.is_empty()))
            || uri.password().is_some()
            || uri.query().is_some()
            || uri.fragment().is_some()
        {
            return None;
        }
        percent_encoding::percent_decode_str(uri.path())
            .decode_utf8()
            .ok()?
            .into_owned()
    } else {
        let (host, path) = url.split_once(':')?;
        if host.is_empty() || host.contains(['/', ' ']) || path.starts_with(':') {
            return None;
        }
        path.to_owned()
    };
    let name = path.trim_end_matches('/').rsplit('/').next()?;
    let name = name.strip_suffix(".git").unwrap_or(name);
    if matches!(name, "" | "." | ".." | ".git") || name.chars().any(char::is_control) {
        return None;
    }
    Some(name.into())
}

// Validar antes de mostrar la URL en la revisión o guardarla en una solicitud.
pub fn agent_url(url: &str) -> bool {
    repository(url).is_some()
        && !url::Url::parse(url)
            .is_ok_and(|u| matches!(u.scheme(), "http" | "https") && !u.username().is_empty())
}

pub struct CloneForm {
    pub url: String,
    pub parent: String,
    pub focus_parent: bool,
    pub message: String,
    english: bool,
    running: Option<(Child, PathBuf)>,
}

impl CloneForm {
    pub fn new(parent: &Path, english: bool) -> Self {
        Self {
            url: String::new(),
            parent: parent.display().to_string(),
            focus_parent: false,
            message: String::new(),
            english,
            running: None,
        }
    }

    pub fn busy(&self) -> bool {
        self.running.is_some()
    }
    pub fn field(&mut self) -> &mut String {
        if self.focus_parent {
            &mut self.parent
        } else {
            &mut self.url
        }
    }
    pub fn destination(&self) -> Option<PathBuf> {
        let parent = self.parent.trim();
        if parent.is_empty() {
            return None;
        }
        let parent = if let Some(sub) = parent.strip_prefix("~/") {
            std::env::home_dir()?.join(sub)
        } else {
            PathBuf::from(parent)
        };
        Some(parent.join(repository(self.url.trim())?))
    }
    fn tr(&self, es: &'static str, en: &'static str) -> &'static str {
        if self.english { en } else { es }
    }
    fn spawn(&mut self) -> Result<(), &'static str> {
        let dest = self.destination().ok_or_else(|| {
            self.tr(
                "Comprueba la URL y la carpeta de destino.",
                "Check the URL and destination folder.",
            )
        })?;
        let parent = dest
            .parent()
            .and_then(|p| p.canonicalize().ok())
            .filter(|p| p.is_dir())
            .ok_or_else(|| {
                self.tr(
                    "Selecciona una carpeta existente.",
                    "Select an existing folder.",
                )
            })?;
        let dest = parent.join(dest.file_name().unwrap());
        fs::create_dir(&dest).map_err(|e| {
            if e.kind() == io::ErrorKind::AlreadyExists {
                self.tr(
                    "El destino ya existe. Elige otra carpeta.",
                    "Destination already exists. Choose another folder.",
                )
            } else {
                self.tr(
                    "No se pudo crear el destino.",
                    "Could not create destination.",
                )
            }
        })?;
        let mut cmd = Command::new("git");
        cmd.current_dir(&parent)
            .args(["clone", "--", self.url.trim()])
            .arg(&dest)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .env("GIT_TERMINAL_PROMPT", "0")
            .process_group(0);
        if std::env::var_os("GIT_ALLOW_PROTOCOL").is_none() {
            cmd.env(
                "GIT_ALLOW_PROTOCOL",
                "https:http:ssh:git:file:git+ssh:ssh+git",
            );
        }
        for key in [
            "GIT_DIR",
            "GIT_WORK_TREE",
            "GIT_COMMON_DIR",
            "GIT_INDEX_FILE",
        ] {
            cmd.env_remove(key);
        }
        match cmd.spawn() {
            Ok(child) => {
                self.running = Some((child, dest));
                Ok(())
            }
            Err(_) => {
                let _ = fs::remove_dir(dest);
                Err(self.tr("No se pudo iniciar Git.", "Unable to start Git."))
            }
        }
    }

    pub fn start(&mut self) {
        if !self.busy() {
            self.message = match self.spawn() {
                Ok(()) => self.tr("Clonando…", "Cloning…"),
                Err(e) => e,
            }
            .into();
        }
    }

    pub fn poll(&mut self) -> Option<PathBuf> {
        let (child, _) = self.running.as_mut()?;
        let status = child.try_wait();
        if matches!(status, Ok(None)) {
            return None;
        }
        let (_, dest) = self.running.take()?;
        if matches!(status,Ok(Some(s)) if s.success()) {
            return Some(dest);
        }
        let _ = fs::remove_dir(dest);
        self.message = self
            .tr(
                "No se pudo clonar. Comprueba la URL y las credenciales.",
                "Clone failed. Check URL and credentials.",
            )
            .into();
        None
    }
}

impl Drop for CloneForm {
    fn drop(&mut self) {
        if let Some((mut child, dest)) = self.running.take() {
            if matches!(child.try_wait(), Ok(None))
                && let Some(pid) = rustix::process::Pid::from_raw(child.id() as i32)
            {
                let _ = rustix::process::kill_process_group(pid, rustix::process::Signal::KILL);
                let _ = child.wait();
            }
            let _ = fs::remove_dir(dest);
        }
    }
}

#[cfg(feature = "gtk-reference")]
pub fn dialog(window: &gtk::Window, base: &Path, english: bool, launch: Rc<dyn Fn(PathBuf)>) {
    let form = Rc::new(RefCell::new(CloneForm::new(base, english)));
    let tr = move |es: &'static str, en: &'static str| if english { en } else { es };
    let dialog = gtk::Window::builder()
        .title(tr("Clonar repositorio", "Clone repository"))
        .transient_for(window)
        .modal(true)
        .destroy_with_parent(true)
        .default_width(510)
        .build();
    let content = gtk::Box::new(gtk::Orientation::Vertical, 10);
    dialog.set_child(Some(&content));
    content.set_spacing(10);
    content.set_margin_start(16);
    content.set_margin_end(16);
    content.set_margin_top(16);
    content.set_margin_bottom(16);
    let line = gtk::Box::new(gtk::Orientation::Horizontal, 6);
    let url = gtk::Entry::builder()
        .placeholder_text("https://… / git@…")
        .activates_default(true)
        .hexpand(true)
        .build();
    let paste = gtk::Button::with_label(tr("Pegar", "Paste"));
    line.append(&url);
    line.append(&paste);
    content.append(&line);
    let label = gtk::Label::new(Some(tr("Guardar en", "Save in")));
    label.set_xalign(0.);
    content.append(&label);
    let parent = gtk::Entry::builder()
        .text(base.to_string_lossy())
        .activates_default(true)
        .build();
    content.append(&parent);
    let note = gtk::Label::new(None);
    note.set_wrap(true);
    note.set_xalign(0.);
    content.append(&note);
    paste.connect_clicked({
        let url = url.downgrade();
        let note = note.clone();
        move |button| {
            let url = url.clone();
            let note = note.clone();
            button
                .clipboard()
                .read_text_async(None::<&gtk::gio::Cancellable>, move |result| {
                    if let Some(entry) = url.upgrade()
                        && entry.is_sensitive()
                    {
                        if let Ok(Some(value)) = result
                            && let Some(first) = value.trim().lines().next()
                        {
                            entry.set_text(first);
                            entry.grab_focus();
                        } else {
                            note.set_text(tr(
                                "Sin texto. Prueba Ctrl+Mayús+V.",
                                "No text. Try Ctrl+Shift+V.",
                            ))
                        }
                    }
                })
        }
    });
    for (field, is_parent) in [(&url, false), (&parent, true)] {
        let form = form.clone();
        let note = note.clone();
        field.connect_changed(move |field| {
            let mut f = form.borrow_mut();
            f.focus_parent = is_parent;
            *f.field() = field.text().to_string();
            note.set_text(
                &f.destination()
                    .map_or_else(String::new, |path| path.display().to_string()),
            );
        });
    }
    let buttons = gtk::Box::new(gtk::Orientation::Horizontal, 6);
    buttons.set_halign(gtk::Align::End);
    let cancel = gtk::Button::with_label(tr("Cancelar", "Cancel"));
    let accept = gtk::Button::with_label(tr("Clonar y abrir", "Clone and open"));
    accept.add_css_class("suggested-action");
    buttons.append(&cancel);
    buttons.append(&accept);
    content.append(&buttons);
    dialog.set_default_widget(Some(&accept));
    let weak = dialog.downgrade();
    cancel.connect_clicked(move |_| {
        if let Some(window) = weak.upgrade() {
            window.close()
        }
    });
    let keys = gtk::EventControllerKey::new();
    keys.connect_key_pressed(move |_, key, _, _| {
        if key == gtk::gdk::Key::Escape {
            cancel.emit_clicked();
            glib::Propagation::Stop
        } else {
            glib::Propagation::Proceed
        }
    });
    dialog.add_controller(keys);
    let weak = dialog.downgrade();
    accept.connect_clicked(move |accept| {
        let Some(dialog) = weak.upgrade() else { return };
        let mut f = form.borrow_mut();
        if f.busy() {
            return;
        }
        f.start();
        note.set_text(&f.message);
        if !f.busy() {
            return;
        }
        gtk::prelude::GtkWindowExt::set_focus(&dialog, None::<&gtk::Widget>);
        accept.set_sensitive(false);
        let accept = accept.downgrade();
        line.set_sensitive(false);
        parent.set_sensitive(false);
        let dialog = dialog.downgrade();
        let form = Rc::downgrade(&form);
        let launch = launch.clone();
        let note = note.clone();
        let line = line.clone();
        let parent = parent.clone();
        glib::timeout_add_local(Duration::from_millis(100), move || {
            let (Some(dialog), Some(form)) = (dialog.upgrade(), form.upgrade()) else {
                return glib::ControlFlow::Break;
            };
            let mut f = form.borrow_mut();
            if let Some(path) = f.poll() {
                dialog.destroy();
                launch(path)
            } else if f.busy() {
                return glib::ControlFlow::Continue;
            } else {
                if let Some(button) = accept.upgrade() {
                    button.set_sensitive(true)
                }
                line.set_sensitive(true);
                parent.set_sensitive(true);
                note.set_text(&f.message);
            }
            glib::ControlFlow::Break
        });
    });
    dialog.present();
    url.grab_focus();
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn addresses_and_collision() -> io::Result<()> {
        for url in [
            "git@example.org:equipo/lumbre.git",
            "https://example.org/equipo/lumbre.git",
            "ssh://git@example.org/lumbre/",
        ] {
            assert!(agent_url(url));
            assert_eq!(repository(url).as_deref(), Some("lumbre"))
        }
        for url in [
            "--upload-pack",
            "https://user:pass@example.org/x",
            "https://example.org/..",
            "ext::cmd",
        ] {
            assert!(repository(url).is_none())
        }
        assert!(!agent_url("https://secret@example.org/lumbre.git"));
        assert!(!agent_url("https://example.org/lumbre.git?token=secret"));
        let tmp = tempfile::tempdir()?;
        let mut form = CloneForm::new(tmp.path(), false);
        form.url = "https://example.org/lumbre.git".into();
        let dest = tmp.path().join("lumbre");
        fs::create_dir(&dest)?;
        fs::write(dest.join("keep"), "original")?;
        form.start();
        assert!(!form.busy());
        assert!(form.message.contains("ya existe"));
        assert_eq!(fs::read_to_string(dest.join("keep"))?, "original");
        Ok(())
    }
}
