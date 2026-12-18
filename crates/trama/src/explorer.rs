use crate::folders::name;
#[cfg(feature = "gtk-reference")]
use crate::workspace::Project;
#[cfg(feature = "gtk-reference")]
use gtk::prelude::*;
#[cfg(feature = "gtk-reference")]
use std::{cell::RefCell, rc::Rc};
use std::{
    collections::HashSet,
    io,
    path::{Path, PathBuf},
    process::Command,
};

#[derive(Default)]
pub struct Explorer {
    pub visible: bool,
    pub original: bool,
    pub index: usize,
    pub rows: Vec<(PathBuf, String)>,
    pub(crate) expanded: HashSet<PathBuf>,
    pub(crate) root: PathBuf,
    pub(crate) revision: u64,
    pub error: String,
}

impl Explorer {
    pub fn load(&mut self, root: &Path) {
        self.revision = self.revision.wrapping_add(1);
        if self.root != root {
            self.root = root.to_owned();
            self.index = 0;
            self.expanded.clear();
        }
        let selected = self.rows.get(self.index).map(|p| p.0.clone());
        self.rows.clear();
        self.error = self
            .visit(root, 0)
            .err()
            .map_or_else(String::new, |e| e.to_string());
        self.index = self
            .rows
            .iter()
            .position(|row| Some(&row.0) == selected.as_ref())
            .unwrap_or_default();
    }

    fn visit(&mut self, folder: &Path, depth: usize) -> io::Result<()> {
        let mut children = Vec::new();
        for entry in folder.read_dir()? {
            let entry = entry?;
            if entry.file_name() == ".git" {
                continue;
            }
            children.push((entry.file_type()?.is_dir(), entry.path()));
        }
        children.sort_by_cached_key(|(dir, path)| (!dir, name(path).to_lowercase()));
        for (dir, path) in children {
            let open = dir && self.expanded.contains(&path);
            let icon = if open {
                "▾"
            } else if dir {
                "▸"
            } else {
                " "
            };
            self.rows.push((
                path.clone(),
                format!("{}{icon} {}", "  ".repeat(depth), name(&path)),
            ));
            if open {
                self.visit(&path, depth + 1)?
            }
        }
        Ok(())
    }

    pub fn activate(&mut self, external: bool) -> io::Result<()> {
        let Some((path, _)) = self.rows.get(self.index) else {
            return Ok(());
        };
        let path = path.clone();
        let actual = path.canonicalize()?;
        if !actual.starts_with(&self.root) {
            return Err(io::ErrorKind::PermissionDenied.into());
        }
        if !external && path.symlink_metadata()?.is_dir() {
            if !self.expanded.remove(&path) {
                self.expanded.insert(path);
            }
            self.load(&self.root.clone());
        } else {
            let mut child = Command::new("xdg-open").arg(actual).spawn()?;
            std::thread::spawn(move || {
                let _ = child.wait();
            });
        }
        Ok(())
    }
}

#[cfg(feature = "gtk-reference")]
pub struct Panel {
    pub pane: gtk::Paned,
    pub refresh: Rc<dyn Fn()>,
}

#[cfg(feature = "gtk-reference")]
pub fn panel(state: &Rc<RefCell<Project>>, toggle: &gtk::Button, reader: &gtk::Box) -> Panel {
    let pane = gtk::Paned::builder()
        .orientation(gtk::Orientation::Horizontal)
        .position(250)
        .vexpand(true)
        .build();
    let files = gtk::Box::new(gtk::Orientation::Vertical, 4);
    let controls = gtk::Box::new(gtk::Orientation::Horizontal, 3);
    let model = state.borrow();
    let branch = gtk::ToggleButton::with_label(model.tr("Rama", "Branch"));
    let project = gtk::ToggleButton::with_label(model.tr("Proyecto", "Project"));
    let reload = gtk::Button::from_icon_name("view-refresh-symbolic");
    let list = gtk::ListBox::new();
    let error = gtk::Label::new(None);
    error.set_wrap(true);
    crate::desktop::translated(&branch, |b, en| {
        b.set_label(if en { "Branch" } else { "Rama" })
    });
    crate::desktop::translated(&project, |b, en| {
        b.set_label(if en { "Project" } else { "Proyecto" })
    });
    controls.append(&branch);
    controls.append(&project);
    controls.append(&reload);
    files.append(&controls);
    files.append(&error);
    files.append(
        &gtk::ScrolledWindow::builder()
            .child(&list)
            .vexpand(true)
            .build(),
    );
    files.set_visible(false);
    pane.set_start_child(Some(&files));
    pane.set_end_child(Some(reader));
    let refresh = Rc::new({
        let error = error.clone();
        let state = state.clone();
        let list = list.downgrade();
        let branch = branch.downgrade();
        let project = project.downgrade();
        move || {
            let (Some(list), Some(branch), Some(project)) =
                (list.upgrade(), branch.upgrade(), project.upgrade())
            else {
                return;
            };
            let mut p = state.borrow_mut();
            if !p.files.visible {
                return;
            }
            p.refresh_files();
            let available = p.worktree().is_some();
            branch.set_sensitive(available);
            branch.set_active(available && !p.files.original);
            project.set_active(!branch.is_active());
            while let Some(row) = list.first_child() {
                list.remove(&row)
            }
            error.set_visible(!p.files.error.is_empty());
            error.set_text(&p.files.error);
            for (path, title) in &p.files.rows {
                let label = gtk::Label::new(Some(title));
                label.set_tooltip_text(Some(&path.display().to_string()));
                label.set_ellipsize(gtk::pango::EllipsizeMode::End);
                label.set_xalign(0.);
                list.append(&label);
            }
            list.select_row(list.row_at_index(p.files.index as i32).as_ref());
        }
    });
    for (button, original) in [(project, true), (branch, false)] {
        let state = state.clone();
        let refresh = refresh.clone();
        button.connect_clicked(move |_| {
            state.borrow_mut().files.original = original;
            refresh();
        });
    }
    reload.connect_clicked({
        let refresh = refresh.clone();
        move |_| refresh()
    });
    list.connect_row_activated({
        let state = state.clone();
        let refresh = refresh.clone();
        let error = error.clone();
        move |list, row| {
            let index = row.index();
            let mut p = state.borrow_mut();
            p.files.index = index as usize;
            let result = p.files.activate(false);
            drop(p);
            if let Err(e) = result {
                error.set_text(&e.to_string());
                error.set_visible(true)
            } else {
                refresh();
                if let Some(row) = list.row_at_index(index) {
                    row.grab_focus();
                }
            }
        }
    });
    toggle.connect_clicked({
        let state = state.clone();
        let refresh = refresh.clone();
        let reader = reader.downgrade();
        move |_| {
            let show = !files.is_visible();
            state.borrow_mut().files.visible = show;
            files.set_visible(show);
            if show {
                refresh();
                list.grab_focus();
            } else if let Some(reader) = reader.upgrade() {
                reader.child_focus(gtk::DirectionType::TabForward);
            }
        }
    });
    Panel { pane, refresh }
}
