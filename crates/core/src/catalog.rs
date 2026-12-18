use std::fs;
use std::io::{self, Read};
use std::path::{Path, PathBuf};

pub const PAGE: usize = 100;
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    Draft,
    Change,
    Archive,
    Spec,
}
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Filter {
    #[default]
    All,
    Changes,
    Specs,
    Pending,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub enum Group {
    #[default]
    All,
    Working,
    Push,
    Pr,
}
impl Group {
    pub const OPTIONS: [Self; 4] = [Self::All, Self::Working, Self::Push, Self::Pr];
    pub fn label(self, en: bool) -> &'static str {
        if en {
            ["All", "Working", "Pending push", "Create PR"][self as usize]
        } else {
            ["Todos", "Trabajando", "Pendientes de subir", "Por crear PR"][self as usize]
        }
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub enum AgentState {
    #[default]
    Idle,
    Working,
    Waiting,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub enum Publication {
    #[default]
    Unknown,
    Push,
    Pr,
}
#[derive(PartialEq, Eq)]
pub struct Document {
    pub path: PathBuf,
    pub text: String,
    pub revision: Option<String>,
}

#[derive(Clone, PartialEq, Eq)]
pub struct GitInfo {
    pub source: String,
    pub target: String,
    pub name: String,
    pub synced: bool,
    pub integrated: Option<bool>,
    pub local_merged: bool,
    pub review: Option<(u64, bool)>,
}
#[derive(PartialEq, Eq)]
pub struct Entry {
    pub kind: Kind,
    pub key: PathBuf,
    pub title: String,
    pub documents: Vec<Document>,
    pub archives: Vec<PathBuf>,
    tasks: (usize, usize),
    pub agent: AgentState,
    pub publication: Publication,
    pub git: Option<GitInfo>,
}

pub fn task_counts(markdown: &str) -> (usize, usize) {
    use pulldown_cmark::{Event, Options, Parser};
    Parser::new_ext(markdown, Options::ENABLE_TASKLISTS).fold((0, 0), |(done, total), event| {
        match event {
            Event::TaskListMarker(checked) => (done + usize::from(checked), total + 1),
            _ => (done, total),
        }
    })
}

impl Entry {
    pub fn new(key: PathBuf, kind: Kind, title: String, documents: Vec<Document>) -> Self {
        let tasks = documents
            .iter()
            .find(|doc| doc.path.ends_with("tasks.md"))
            .map_or((0, 0), |doc| task_counts(&doc.text));
        Self {
            key,
            kind,
            title,
            documents,
            archives: Vec::new(),
            tasks,
            agent: AgentState::Idle,
            publication: Publication::Unknown,
            git: None,
        }
    }
    pub fn change_names(&self) -> impl Iterator<Item = &str> {
        self.archives
            .iter()
            .filter_map(|path| path.file_name()?.to_str().map(archive_title))
    }
    pub fn tasks(&self) -> (usize, usize) {
        self.tasks
    }

    pub fn pending(&self) -> bool {
        matches!(self.kind, Kind::Change | Kind::Draft)
            && self.tasks().0 == 0
            && self.agent == AgentState::Idle
    }
}

fn children(root: &Path) -> io::Result<Vec<PathBuf>> {
    match root.symlink_metadata() {
        Ok(meta) if meta.is_dir() => (),
        Ok(_) => return Ok(vec![]),
        Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(vec![]),
        Err(e) => return Err(e),
    }
    let mut paths = Vec::new();
    for child in fs::read_dir(root)? {
        let child = child?;
        if child.file_type()?.is_dir() && !child.file_name().to_string_lossy().starts_with('.') {
            paths.push(child.path());
        }
    }
    paths.sort();
    Ok(paths)
}

fn document(path: PathBuf, docs: &mut Vec<Document>) {
    if !path.symlink_metadata().is_ok_and(|m| m.is_file()) {
        return;
    }
    let mut bytes = Vec::new();
    let limit = if path.ends_with("tasks.md") {
        u64::MAX
    } else {
        500_000
    };
    if fs::File::open(&path)
        .and_then(|f| f.take(limit).read_to_end(&mut bytes))
        .is_ok()
    {
        docs.push(Document {
            path,
            revision: None,
            text: String::from_utf8_lossy(&bytes).into_owned(),
        });
    }
}

fn specs(base: &Path, docs: &mut Vec<Document>) -> io::Result<()> {
    for folder in children(base)? {
        document(folder.join("spec.md"), docs);
        specs(&folder, docs)?;
    }
    Ok(())
}

pub(crate) fn archive_title(name: &str) -> &str {
    if name.get(..11).is_some_and(|s| {
        s.bytes().enumerate().all(|(i, b)| {
            if matches!(i, 4 | 7 | 10) {
                b == b'-'
            } else {
                b.is_ascii_digit()
            }
        })
    }) {
        &name[11..]
    } else {
        name
    }
}

/// Cuenta las carpetas activas sin cargar documentos ni recorrer el archivo.
pub fn local_counts(project: &Path) -> io::Result<(usize, usize)> {
    fn count_specs(base: &Path) -> io::Result<usize> {
        let mut count = 0;
        for path in children(base)? {
            count += usize::from(
                path.join("spec.md")
                    .symlink_metadata()
                    .is_ok_and(|m| m.is_file()),
            );
            count += count_specs(&path)?;
        }
        Ok(count)
    }
    let root = project.join("openspec");
    if !root.symlink_metadata().is_ok_and(|meta| meta.is_dir()) {
        return Ok((0, 0));
    }
    let changes = children(&root.join("changes"))?
        .into_iter()
        .filter(|p| !p.ends_with("archive"))
        .count();
    Ok((changes, count_specs(&root.join("specs"))?))
}

fn change_docs(folder: &Path) -> io::Result<Vec<Document>> {
    let mut documents = Vec::new();
    for file in ["proposal.md", "design.md", "tasks.md"] {
        document(folder.join(file), &mut documents);
    }
    specs(&folder.join("specs"), &mut documents)?;
    Ok(documents)
}

pub fn active_copy(root: &Path, origin: &Path) -> io::Result<Option<Entry>> {
    let folder = root.join("openspec").join(origin);
    if origin.parent() != Some(Path::new("changes"))
        || origin.ends_with("archive")
        || !folder.is_dir()
        || folder.canonicalize()? != folder
    {
        return Ok(None);
    }
    let Some(name) = origin
        .file_name()
        .and_then(|n| n.to_str())
        .filter(|n| !n.starts_with('.'))
    else {
        return Ok(None);
    };
    let docs = change_docs(&folder)?;
    Ok(Some(Entry::new(folder, Kind::Change, name.into(), docs)))
}

pub fn scan(project: &Path) -> io::Result<Vec<Entry>> {
    let root = project.join("openspec");
    if root
        .symlink_metadata()
        .is_err_and(|e| e.kind() == io::ErrorKind::NotFound)
        && (project.join(".git").exists()
            || project.join("objects").is_dir() && project.join("HEAD").is_file())
    {
        return match crate::git::snapshot(project, "HEAD") {
            Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(vec![]),
            result => result,
        };
    }
    if !root.symlink_metadata().is_ok_and(|meta| meta.is_dir()) {
        return Ok(vec![]);
    }
    let mut entries = Vec::new();
    let changes = root.join("changes");
    if changes.symlink_metadata().is_ok_and(|meta| meta.is_dir()) {
        for (kind, base) in [
            (Kind::Change, changes.clone()),
            (Kind::Archive, changes.join("archive")),
        ] {
            let mut paths = children(&base)?;
            if kind == Kind::Archive {
                paths.reverse()
            }
            for folder in paths {
                let name = folder.file_name().unwrap().to_string_lossy();
                if name == "archive" {
                    continue;
                }
                let title = if kind == Kind::Archive {
                    archive_title(&name).to_owned()
                } else {
                    name.into_owned()
                };
                let documents = change_docs(&folder)?;
                entries.push(Entry::new(folder, kind, title, documents));
            }
        }
    }
    // El nombre de la propuesta puede diferir de todas sus capacidades.
    let mut changes = std::collections::HashMap::<PathBuf, Vec<PathBuf>>::new();
    for archive in entries.iter().filter(|e| e.kind == Kind::Archive) {
        let deltas = archive.key.join("specs");
        for doc in &archive.documents {
            if let Ok(relative) = doc.path.strip_prefix(&deltas) {
                changes
                    .entry(relative.to_owned())
                    .or_default()
                    .push(archive.key.clone());
            }
        }
    }
    let base = root.join("specs");
    let mut docs = Vec::new();
    specs(&base, &mut docs)?;
    for doc in docs {
        let key = doc.path.parent().unwrap().to_path_buf();
        let title = key
            .strip_prefix(&base)
            .unwrap()
            .to_string_lossy()
            .into_owned();
        let archives = changes
            .remove(doc.path.strip_prefix(&base).unwrap())
            .unwrap_or_default();
        let mut spec = Entry::new(key, Kind::Spec, title, vec![doc]);
        spec.archives = archives;
        entries.push(spec);
    }
    Ok(entries)
}

#[derive(Default)]
pub struct Catalog {
    pub entries: Vec<Entry>,
    pub filter: Filter,
    pub group: Group,
    pub pinned: Option<PathBuf>,
    pub query: String,
    pub visible: Vec<usize>,
    pub selected: usize,
    pub document: usize,
}

impl Catalog {
    pub fn position(&self, key: &Path) -> Option<usize> {
        self.visible
            .iter()
            .position(|&i| self.entries[i].key == key)
    }

    /// Una posición numérica deja de identificar el documento al cambiar el orden.
    pub fn replace(&mut self, entries: Vec<Entry>) {
        let selected = self.current().map(|e| e.key.clone());
        let document = self.read().map(|d| d.path.clone());
        let doc_index = self.document;
        self.entries = entries;
        self.pinned = None;
        self.visible.clear();
        self.search(self.filter, self.query.clone());
        if let Some(key) = selected
            && self.entries.iter().any(|e| e.key == key)
        {
            if let Some(position) = self.position(&key) {
                self.select(position);
            } else if self.filter == Filter::Changes && self.group != Group::All {
                self.pinned = Some(key);
                self.document = doc_index;
            } else {
                return;
            }
            if let Some(i) = self.current().and_then(|entry| {
                entry
                    .documents
                    .iter()
                    .position(|doc| Some(&doc.path) == document.as_ref())
            }) {
                self.document = i
            } else {
                self.document = 0;
            }
        }
    }

    pub fn current(&self) -> Option<&Entry> {
        if let Some(key) = &self.pinned {
            return self.entries.iter().find(|e| &e.key == key);
        }
        self.visible.get(self.selected).map(|&i| &self.entries[i])
    }
    pub fn read(&self) -> Option<&Document> {
        self.current()?.documents.get(self.document)
    }
    pub fn change_document(&mut self, delta: isize) {
        let max = self
            .current()
            .map_or(0, |e| e.documents.len().saturating_sub(1));
        self.document = self.document.saturating_add_signed(delta).min(max);
    }
    pub fn select(&mut self, index: usize) {
        let next = index.min(self.visible.len().saturating_sub(1));
        if self.pinned.take().is_some() || self.selected != next {
            self.document = 0
        }
        self.selected = next;
    }
    pub fn page(&self) -> std::ops::Range<usize> {
        let start = self.selected / PAGE * PAGE;
        start..(start + PAGE).min(self.visible.len())
    }
    pub fn subgroup(&mut self, group: Group) {
        if self.filter != Filter::Changes {
            return;
        }
        let opened = self.current().map(|e| e.key.clone());
        let doc = self.document;
        self.group = group;
        self.search(self.filter, self.query.clone());
        if let Some(key) = opened {
            if let Some(index) = self.position(&key) {
                self.selected = index
            } else {
                self.pinned = Some(key)
            }
            self.document = doc;
        }
    }
    pub fn search(&mut self, filter: Filter, query: String) {
        self.pinned = None;
        if filter != self.filter {
            self.group = Group::All
        }
        let old = self.visible.get(self.selected).copied();
        let needle = query.trim().to_lowercase();
        let mut names = vec![];
        let mut contents = vec![];
        for (i, e) in self.entries.iter().enumerate() {
            if !(filter == Filter::Pending && e.pending())
                && !matches!(
                    (filter, e.kind),
                    (Filter::All, _)
                        | (Filter::Changes, Kind::Change | Kind::Draft)
                        | (Filter::Specs, Kind::Spec)
                )
            {
                continue;
            }
            if filter == Filter::Changes
                && !match self.group {
                    Group::All => true,
                    Group::Working => e.agent == AgentState::Working,
                    Group::Push => e.publication == Publication::Push,
                    Group::Pr => e.publication == Publication::Pr,
                }
            {
                continue;
            }
            if e.title.to_lowercase().contains(&needle)
                || (filter == Filter::Specs
                    && e.change_names()
                        .any(|name| name.to_lowercase().contains(&needle)))
            {
                names.push(i)
            } else if e
                .documents
                .iter()
                .any(|d| d.text.to_lowercase().contains(&needle))
            {
                contents.push(i)
            }
        }
        if filter == Filter::All {
            for group in [&mut names, &mut contents] {
                group.sort_by_cached_key(|&i| !self.entries[i].pending());
            }
        }
        names.extend(contents);
        self.visible = names;
        if let Some(position) = old
            .and_then(|id| self.visible.iter().position(|&i| i == id))
            .filter(|_| filter == self.filter)
        {
            self.selected = position;
        } else {
            self.selected = 0;
            self.document = 0;
        }
        self.filter = filter;
        self.query = query;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn ignore_code_tasks() {
        let doc = Document {
            path: "tasks.md".into(),
            revision: None,
            text: "- [x] A\n- [ ] B\n- [ ] C\n\n```md\n- [x] Ejemplo\n```".into(),
        };
        let entry = Entry::new("a".into(), Kind::Change, "a".into(), vec![doc]);
        assert_eq!(entry.tasks(), (1, 3));
    }

    #[test]
    fn refresh_order_and_document() -> io::Result<()> {
        let root = tempfile::tempdir()?;
        let changes = root.path().join("openspec/changes");
        for (name, tasks) in [
            ("a", "- [x] A\n- [ ] B"),
            ("b", "- [ ] A"),
            ("c", "- [X] C"),
            ("d", ""),
            ("archive/2026-01-02-b", "- [ ] A"),
        ] {
            let path = changes.join(name);
            fs::create_dir_all(&path)?;
            fs::write(path.join("tasks.md"), tasks)?;
        }
        let mut c = Catalog::default();
        c.replace(scan(root.path())?);
        assert_eq!(c.visible, [1, 3, 0, 2, 4]);
        c.search(Filter::Pending, String::new());
        assert_eq!(c.visible, [1, 3]);
        c.select(1);
        fs::write(changes.join("d/proposal.md"), "# Diseño")?;
        fs::write(changes.join("b/tasks.md"), "- [x] A")?;
        c.replace(scan(root.path())?);
        assert_eq!(c.selected, 0);
        assert_eq!(c.current().unwrap().title, "d");
        assert!(c.read().unwrap().path.ends_with("tasks.md"));
        fs::write(changes.join("d/tasks.md"), "- [x] D")?;
        c.replace(scan(root.path())?);
        assert!(c.read().is_none());
        assert!(c.visible.is_empty());
        assert_eq!(c.filter, Filter::Pending);
        Ok(())
    }

    #[test]
    fn archive_only_in_all() -> io::Result<()> {
        let root = tempfile::tempdir()?;
        for name in ["changes/archive/2026-12-18-a", "changes/b", "specs/sub/c"] {
            let path = root.path().join("openspec").join(name);
            fs::create_dir_all(&path)?;
            fs::write(
                path.join(if name.starts_with("specs") {
                    "spec.md"
                } else {
                    "tasks.md"
                }),
                "- [x] texto",
            )?;
        }
        let mut catalog = Catalog {
            entries: scan(root.path())?,
            ..Default::default()
        };
        catalog.search(Filter::All, String::new());
        assert_eq!(catalog.visible, [0, 1, 2]);
        catalog.select(1);
        assert_eq!(catalog.current().unwrap().title, "a");
        assert_eq!(catalog.read().unwrap().text, "- [x] texto");
        catalog.search(Filter::Changes, " TEXTO ".into());
        assert_eq!(catalog.visible, [0]);
        catalog.search(Filter::Specs, String::new());
        assert_eq!(catalog.current().unwrap().title, "sub/c");
        catalog.search(Filter::Changes, "inexistente".into());
        assert!(catalog.read().is_none());
        Ok(())
    }
}

#[test]
fn groups_keep_reader_and_exclude_archive() {
    let entries = || {
        let mut active = Entry::new(
            "active".into(),
            Kind::Change,
            "active".into(),
            vec![Document {
                path: "design.md".into(),
                text: "saved".into(),
                revision: None,
            }],
        );
        active.agent = AgentState::Working;
        active.publication = Publication::Push;
        let mut old = Entry::new("archive".into(), Kind::Archive, "old".into(), vec![]);
        old.agent = AgentState::Working;
        old.publication = Publication::Push;
        let mut other = Entry::new("other".into(), Kind::Change, "other".into(), vec![]);
        other.publication = Publication::Pr;
        vec![
            active,
            old,
            other,
            Entry::new("draft".into(), Kind::Draft, "draft".into(), vec![]),
        ]
    };
    let mut c = Catalog::default();
    c.replace(entries());
    c.search(Filter::Changes, String::new());
    assert_eq!(c.visible, [0, 2, 3]);
    for group in [Group::Working, Group::Push] {
        c.subgroup(group);
        assert_eq!(c.visible, [0]);
    }
    c.subgroup(Group::Working);
    let mut updated = entries();
    updated[0].agent = AgentState::Waiting;
    c.replace(updated);
    assert!(c.visible.is_empty());
    assert_eq!(c.read().unwrap().text, "saved");
    c.subgroup(Group::Pr);
    assert_eq!(c.visible, [2]);
    assert_eq!(c.read().unwrap().text, "saved");
    c.select(0);
    assert_eq!(c.current().unwrap().title, "other");
    c.search(Filter::Pending, String::new());
    assert_eq!(c.visible, [2, 3]);
    c.search(Filter::Changes, String::new());
    assert_eq!(c.group, Group::All);
    c.search(Filter::All, String::new());
    assert!(c.visible.contains(&1));
}
