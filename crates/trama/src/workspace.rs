use std::{
    cell::RefCell,
    path::{Path, PathBuf},
    rc::Rc,
};

use std::{
    collections::{HashMap, HashSet},
    thread::JoinHandle,
    time::{Duration, Instant},
};
pub(crate) mod graph;
type Snapshot = (Vec<catalog::Entry>, HashMap<PathBuf, PathBuf>, graph::Graph);

fn snapshot(
    path: &Path,
    database: &Path,
    server: &str,
    remote: &crate::status::Remote,
    planning: &HashSet<PathBuf>,
    resolve_graph: bool,
) -> Result<Snapshot> {
    let mut entries = catalog::scan(path)?;
    let db = rusqlite::Connection::open_with_flags(
        database,
        rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY,
    )?;
    let mut branches = HashMap::new();
    let mut graph = graph::Graph::default();
    if entries
        .iter()
        .any(|e| e.documents.iter().any(|d| d.revision.is_some()))
    {
        return Ok((entries, branches, graph));
    }
    let agents = crate::status::agents(&db, path, server)?;
    for item in &mut entries {
        if let Ok(key) = item.key.strip_prefix(path.join("openspec"))
            && let Some(state) = agents.get(key.to_string_lossy().as_ref())
        {
            item.agent = *state
        }
    }
    let managed = crate::branches::list(&db, path)?;
    let base = if managed.is_empty() {
        String::new()
    } else {
        graph::base_ref(&db, path)?
    };
    graph.base = base.clone();
    let mut states = HashMap::new();
    for branch in &managed {
        let agent = agents.get(branch.key().to_string_lossy().as_ref()).copied();
        let root = &branch.root;
        let (mut entry, specs) = match branch.catalog_entries() {
            Ok((Some(mut item), specs)) => {
                item.key = path.join(item.key.strip_prefix(root)?);
                if branch.origin.starts_with("changes/") && item.kind == catalog::Kind::Archive {
                    entries.retain(|e| e.key != path.join("openspec").join(&branch.origin));
                }
                (item, specs)
            }
            Ok((None, _))
                if branch.origin.is_empty() && agent.is_none() && !planning.contains(root) =>
            {
                continue;
            }
            _ => {
                let name = branch
                    .origin
                    .split_once('/')
                    .map_or(&*branch.name, |(_, n)| n);
                (
                    catalog::Entry::new(
                        path.join("openspec").join(branch.key()),
                        catalog::Kind::Draft,
                        name.to_owned(),
                        vec![],
                    ),
                    vec![],
                )
            }
        };
        if branches.contains_key(&entry.key) {
            continue;
        }
        if matches!(entry.kind, catalog::Kind::Change | catalog::Kind::Draft) {
            entry.agent = agent
                .or_else(|| agents.get(&branch.origin).copied())
                .unwrap_or_default();
        }
        if (resolve_graph || entry.kind != catalog::Kind::Spec)
            && let Some(local) = crate::status::LocalState::read(branch, path, database)
        {
            states.insert(branch.name.as_str(), local);
        }
        if entry.kind != catalog::Kind::Spec {
            remote.describe(
                branch,
                trama_core::git::short(&base),
                &mut entry,
                states.get(branch.name.as_str()),
            );
            if entry.kind == catalog::Kind::Archive {
                entry.publication = catalog::Publication::Unknown;
                // Una capacidad aún sin integrar pertenece a la copia que la cerró.
                // No ocultar la versión de la base ni importar otras capacidades de la rama.
                if !entries.iter().any(|e| e.key == entry.key) {
                    for mut spec in specs {
                        spec.key = path
                            .join("openspec")
                            .join(branch.key())
                            .join(spec.key.strip_prefix(root.join("openspec"))?);
                        spec.git = entry.git.clone();
                        graph.associate(spec.key.clone(), branch);
                        branches.insert(spec.key.clone(), root.clone());
                        entries.push(spec);
                    }
                }
            }
        }
        graph.associate(entry.key.clone(), branch);
        branches.insert(entry.key.clone(), root.clone());
        if let Some(old) = entries.iter_mut().find(|e| e.key == entry.key) {
            *old = entry
        } else {
            entries.push(entry)
        }
    }
    if resolve_graph && !graph.links.is_empty() {
        graph.resolve(path, &managed, remote, &states);
        if managed != crate::branches::list(&db, path)? || graph.base != graph::base_ref(&db, path)?
        {
            graph.stale = true;
        }
    }
    Ok((entries, branches, graph))
}

pub struct Project {
    pub id: String,
    pub jobs: Option<crate::jobs::view::View>,
    pub session: Option<crate::sessions::Session>,
    pub base: crate::base::Monitor,
    pub(crate) database: PathBuf,
    pub(crate) server: String,
    pub(crate) monitor: crate::status::Monitor,
    next_scan: Instant,
    loading: Option<JoinHandle<std::result::Result<Snapshot, String>>>,
    pub warning: Option<String>,
    review: Option<JoinHandle<std::result::Result<usize, String>>>,
    pub closing: Option<JoinHandle<std::result::Result<PathBuf, String>>>,
    pub outcome: Option<String>,
    pub path: PathBuf,
    pub catalog: Catalog,
    pub(crate) graph: graph::Graph,
    // La sesión puede estar en reposo antes del primer documento.
    planning: HashSet<PathBuf>,
    pub files: crate::explorer::Explorer,
    pub(crate) branches: std::collections::HashMap<PathBuf, PathBuf>,
    pub english: bool,
}

impl Project {
    pub fn is_project(&self) -> bool {
        self.session.is_none() && self.jobs.is_none()
    }
    pub fn label(&self) -> String {
        if self.jobs.is_some() {
            return self.tr("Tareas programadas", "Scheduled tasks").into();
        }
        self.session
            .as_ref()
            .map_or_else(|| crate::folders::name(&self.path), |s| s.label())
    }
    pub fn check_base(&mut self, apply: bool) -> bool {
        if !self.is_project() {
            return false;
        }
        self.base
            .poll(&self.path, &self.database, self.english, apply)
    }
    pub fn isolate(&mut self, profile: &mut trama_storage::Profile) {
        let Some(e) = self
            .catalog
            .current()
            .filter(|e| matches!(e.kind, catalog::Kind::Change | catalog::Kind::Spec))
        else {
            return;
        };
        let Ok(origin) = e.key.strip_prefix(self.path.join("openspec")) else {
            return;
        };
        let result = crate::planning::tree::open(profile, self, &origin.to_string_lossy(), "codex");
        self.outcome = Some(match result {
            Ok(b) => b.key,
            Err(e) => e.to_string(),
        });
        self.reload()
    }
    pub fn can_review(&self) -> bool {
        self.review.is_none()
            && self.closing.is_none()
            && !self
                .catalog
                .entries
                .iter()
                .any(|e| e.kind == catalog::Kind::Spec)
    }
    pub fn review(&mut self) {
        self.review_for(None)
    }
    pub fn review_for(&mut self, tx: Option<std::sync::mpsc::Sender<bool>>) {
        if !self.can_review() {
            return;
        }
        let root = self.path.clone();
        let en = self.english;
        self.outcome = None;
        match std::thread::Builder::new().spawn(move || {
            let outcome = crate::inventory::run(&root, en).map_err(|e| e.to_string());
            if let Some(tx) = tx {
                let _ = tx.send(outcome.is_ok());
            }
            outcome
        }) {
            Ok(handle) => self.review = Some(handle),
            Err(e) => self.outcome = Some(e.to_string()),
        }
    }
    pub fn complete(&mut self, request: crate::completion::Request) {
        if self.review.is_some() || self.closing.is_some() {
            return;
        }
        self.outcome = None;
        match std::thread::Builder::new().spawn(move || request.execute()) {
            Ok(job) => self.closing = Some(job),
            Err(error) => self.outcome = Some(error.to_string()),
        }
    }

    pub fn message(&self) -> Option<&str> {
        if self.review.is_some() {
            Some(self.tr(
                "Revisando con Codex en solo lectura…",
                "Reviewing with Codex in read-only mode…",
            ))
        } else if self.closing.is_some() {
            Some(self.tr("Comprobando el cambio…", "Checking change…"))
        } else {
            self.warning.as_deref().or(self.outcome.as_deref())
        }
    }

    /// Solo la pestaña visible solicita trabajo. Cada resultado vuelve a su propietario.
    pub fn poll_catalog(&mut self) -> bool {
        self.poll_snapshot(false)
    }

    #[cfg(feature = "gpui")]
    pub fn invalidate_graph(&mut self) {
        self.loading = None;
        self.next_scan = Instant::now();
        for link in self.graph.links.values_mut() {
            link.integrated = None;
            link.merged_into_origin = false;
            link.verified = false;
        }
    }

    pub(crate) fn poll_snapshot(&mut self, resolve_graph: bool) -> bool {
        if let Some(view) = &mut self.jobs {
            return view.poll(&self.database, self.english);
        }
        if !self.is_project() {
            return false;
        }
        if self.review.as_ref().is_some_and(|job| job.is_finished()) {
            let result = self
                .review
                .take()
                .unwrap()
                .join()
                .unwrap_or_else(|_| Err("Codex".into()));
            self.outcome = Some(match result {
                Ok(n) => format!(
                    "{} · {n} specs",
                    self.tr("Revisión terminada", "Review complete")
                ),
                Err(e) => format!("{} · {e}", self.tr("Revisión fallida", "Review failed")),
            });
            self.reload();
            return true;
        }
        if let Some(job) = self.closing.as_ref() {
            if !job.is_finished() {
                return false;
            }
            let result = self
                .closing
                .take()
                .unwrap()
                .join()
                .unwrap_or_else(|_| Err("OpenSpec".into()));
            self.reload();
            self.outcome = Some(match result {
                Ok(path) => {
                    self.show_completed(&path);
                    format!("{} · {}", self.tr("Archivado", "Archived"), path.display())
                }
                Err(error) => format!(
                    "{} · {error}",
                    self.tr("No se pudo completar", "Could not complete")
                ),
            });
            return true;
        }
        if self
            .monitor
            .poll(self.catalog.group, &self.path, &self.database)
        {
            self.loading = None;
            self.next_scan = Instant::now();
        }
        if self.loading.as_ref().is_some_and(|job| job.is_finished()) {
            let result = self
                .loading
                .take()
                .unwrap()
                .join()
                .unwrap_or_else(|_| Err("OpenSpec".into()));
            match result {
                Ok((entries, branches, graph)) => {
                    if graph.stale {
                        self.next_scan = Instant::now();
                        return false;
                    }
                    let recovered = self.warning.take().is_some();
                    let graph_changed = self.graph != graph;
                    self.graph = graph;
                    if self.catalog.entries == entries && self.branches == branches {
                        return recovered || graph_changed;
                    }
                    self.replace_snapshot(entries, branches);
                    if self.files.visible {
                        self.refresh_files()
                    }
                    return true;
                }
                Err(message) => {
                    let changed = self.warning.as_ref() != Some(&message);
                    self.warning = Some(message);
                    return changed;
                }
            }
        }
        if self.loading.is_none() && Instant::now() >= self.next_scan {
            self.next_scan = Instant::now() + Duration::from_secs(1);
            let path = self.path.clone();
            let db = self.database.clone();
            let server = self.server.clone();
            let remote = self.monitor.remote.clone();
            let planning = self.planning.clone();
            match std::thread::Builder::new().spawn(move || {
                snapshot(&path, &db, &server, &remote, &planning, resolve_graph)
                    .map_err(|e| e.to_string())
            }) {
                Ok(job) => self.loading = Some(job),
                Err(e) => {
                    self.warning = Some(e.to_string());
                    return true;
                }
            }
        }
        false
    }

    fn show_completed(&mut self, archive: &Path) {
        let Some(key) = self
            .catalog
            .entries
            .iter()
            .find(|e| e.archives.iter().any(|path| path == archive))
            .map(|e| e.key.clone())
        else {
            return;
        };
        self.catalog.search(Filter::Specs, String::new());
        if let Some(index) = self.catalog.position(&key) {
            self.catalog.select(index);
        }
    }

    pub fn editor_root(&self) -> &Path {
        self.worktree().unwrap_or(&self.path)
    }
    fn replace_snapshot(
        &mut self,
        entries: Vec<catalog::Entry>,
        branches: HashMap<PathBuf, PathBuf>,
    ) {
        // La clave cambia de branch/... a changes/... al aparecer la propuesta.
        // Seguir solo el borrador seleccionado, nunca el último agente iniciado.
        let selected = self
            .catalog
            .current()
            .filter(|e| e.kind == catalog::Kind::Draft)
            .and_then(|e| self.branches.get(&e.key))
            .and_then(|root| branches.iter().find(|(_, path)| *path == root))
            .map(|(key, _)| key.clone());
        self.planning.retain(|root| {
            entries
                .iter()
                .any(|e| e.kind == catalog::Kind::Draft && branches.get(&e.key) == Some(root))
        });
        self.branches = branches;
        self.catalog.replace(entries);
        if let Some(key) = selected
            && let Some(index) = self.catalog.position(&key)
        {
            self.catalog.select(index);
        }
    }

    #[cfg(feature = "gpui")]
    pub(crate) fn select_plan(&mut self, folder: &Path) -> bool {
        self.planning.insert(folder.to_owned());
        self.reload();
        let Some((key, _)) = self.branches.iter().find(|(_, path)| *path == folder) else {
            return false;
        };
        if self.catalog.position(key).is_none() {
            self.catalog.search(Filter::All, String::new());
        }
        let Some(index) = self.catalog.position(key) else {
            return false;
        };
        self.catalog.select(index);
        self.worktree() == Some(folder)
    }

    pub fn reload(&mut self) {
        if !self.is_project() {
            return;
        }
        // Una lectura iniciada antes de guardar no debe reemplazar la versión nueva.
        self.loading = None;
        self.next_scan = Instant::now() + Duration::from_secs(1);
        match snapshot(
            &self.path,
            &self.database,
            &self.server,
            &self.monitor.remote,
            &self.planning,
            false,
        ) {
            Ok((entries, branches, graph)) => {
                self.graph = graph;
                self.replace_snapshot(entries, branches);
                self.warning = None;
            }
            Err(e) => self.warning = Some(e.to_string()),
        }
    }

    pub fn git_label(&self, entry: &catalog::Entry) -> String {
        let Some(info) = &entry.git else {
            return self.tr("Sin rama propia", "No dedicated branch").into();
        };
        let mut fields = vec![info.name.clone()];
        if info.synced {
            fields.push(self.tr("Sincronizada", "Synced").into())
        } else if entry.publication == catalog::Publication::Push {
            fields.push(self.tr("Por subir", "Pending push").into())
        }
        fields.push(
            if info.local_merged {
                self.tr("Integrada localmente", "Merged locally")
            } else {
                match info.integrated {
                    Some(true) => self.tr("Integrada", "Integrated"),
                    Some(false) => self.tr("Sin integrar", "Not integrated"),
                    None => self.tr("Sin verificar", "Unverified"),
                }
            }
            .into(),
        );
        if let Some((number, conflict)) = info.review {
            fields.push(format!("PR #{number}"));
            if conflict {
                fields.push(self.tr("Conflicto", "Conflict").into())
            }
        }
        fields.join(" · ")
    }
    pub fn headers(&self) -> [&'static str; 4] {
        if self.english {
            ["Specification", "Status", "Tasks", "Git"]
        } else {
            ["Especificación", "Estado", "Tareas", "Git"]
        }
    }
    pub fn fields(&self, entry: &catalog::Entry) -> [String; 4] {
        let (done, total) = entry.tasks();
        let progress = if let Some(filled) = (6 * done).checked_div(total) {
            format!(
                "{done}/{total} {}{}",
                "█".repeat(filled),
                "░".repeat(6 - filled)
            )
        } else {
            String::new()
        };
        [
            entry.title.clone(),
            self.state_label(entry).into(),
            progress,
            self.git_label(entry),
        ]
    }
    pub fn entry_status(&self, entry: &catalog::Entry) -> String {
        let (done, total) = entry.tasks();
        let state = self.state_label(entry);
        if entry.kind == catalog::Kind::Spec {
            let mut label = state.to_owned();
            if let Some(info) = &entry.git {
                label.push_str(&format!(" · {}", info.name));
            }
            let needle = self.catalog.query.trim().to_lowercase();
            if !needle.is_empty()
                && let Some(name) = entry
                    .change_names()
                    .find(|name| name.to_lowercase().contains(&needle))
            {
                label.push_str(&format!(" · {name}"));
            }
            label
        } else if total > 0 {
            format!("{state}  {done}/{total}")
        } else {
            state.into()
        }
    }
    fn state_label(&self, entry: &catalog::Entry) -> &'static str {
        use catalog::Kind;
        let (done, total) = entry.tasks();
        match entry.kind {
            _ if entry.agent == catalog::AgentState::Working => self.tr("En curso", "In progress"),
            _ if entry.agent == catalog::AgentState::Waiting => {
                self.tr("Espera respuesta", "Awaiting input")
            }
            Kind::Change | Kind::Archive if entry.git.as_ref().is_some_and(|g| g.local_merged) => {
                self.tr("Integrada", "Integrated")
            }
            Kind::Draft => self.tr("Borrador", "Draft"),
            Kind::Archive => self.tr("Hecha", "Done"),
            Kind::Spec => self.tr("Vigente", "Current"),
            Kind::Change if total > 0 && done == total => self.tr("En revisión", "In review"),
            Kind::Change if done > 0 => self.tr("En curso", "In progress"),
            Kind::Change => self.tr("Pendiente", "Pending"),
        }
    }
    pub fn empty_message(&self) -> &'static str {
        if self.catalog.filter == Filter::Pending && self.catalog.visible.is_empty() {
            self.tr("Sin cambios pendientes.", "No pending changes.")
        } else if self.catalog.entries.is_empty() {
            self.tr(
                "Esta carpeta no contiene documentos OpenSpec. Usa Archivos para explorarla.",
                "This folder has no OpenSpec documents. Use Files to browse it.",
            )
        } else if self.catalog.visible.is_empty() {
            self.tr(
                "No hay resultados para este filtro.",
                "No results for this filter.",
            )
        } else {
            self.tr(
                "Este cambio aún no tiene documentos.",
                "This change has no documents yet.",
            )
        }
    }

    pub fn worktree(&self) -> Option<&Path> {
        self.branches
            .get(&self.catalog.current()?.key)
            .filter(|root| root.is_dir())
            .map(PathBuf::as_path)
    }
    pub fn refresh_files(&mut self) {
        let root = if self.files.original {
            &self.path
        } else {
            self.worktree().unwrap_or(&self.path)
        }
        .to_owned();
        self.files.load(&root);
    }

    pub fn tr(&self, es: &'static str, en: &'static str) -> &'static str {
        if self.english { en } else { es }
    }
}

pub fn project_root(path: &Path) -> &Path {
    for parent in path.ancestors() {
        if parent.ends_with("openspec")
            && (parent.join("changes").is_dir() || parent.join("specs").is_dir())
        {
            return parent.parent().unwrap_or(path);
        }
        if parent.join(".git").exists() || parent.join("openspec").is_dir() {
            break;
        }
    }
    path
}

use trama_core::catalog::{self, Catalog, Filter};
use trama_core::{Destination, Dispatcher, Event, Origin, Permission, Status};
use trama_storage::{Profile, Result};

pub struct Workspace {
    pub(crate) profile: Profile,
    pub cwd: PathBuf,
    pub projects: Vec<PathBuf>,
    pub tabs: Vec<Rc<RefCell<Project>>>,
    pub english: bool,
    pub dispatcher: Dispatcher,
    pub instance: String,
    sequence: u64,
}

impl Workspace {
    pub fn new(profile: Profile, cwd: PathBuf) -> Result<Self> {
        let projects = profile.projects()?;
        let english = profile
            .settings()
            .get("language")
            .is_some_and(|v| v == "en");
        let instance = uuid::Uuid::new_v4().to_string();
        let dispatcher = Dispatcher::new(instance.clone());
        Ok(Self {
            profile,
            cwd,
            projects,
            tabs: vec![],
            english,
            dispatcher,
            instance,
            sequence: 0,
        })
    }

    pub fn tr(&self, es: &'static str, en: &'static str) -> &'static str {
        if self.english { en } else { es }
    }

    pub fn recent_label(&self, path: &Path) -> String {
        let name = crate::folders::name(path);
        if path.is_dir()
            && let Ok((changes, specs)) = catalog::local_counts(path)
        {
            format!(
                "{name}  ·  {changes} {}  ·  {specs} {}\n{}",
                self.tr("cambios", "changes"),
                self.tr("vigentes", "specs"),
                path.display()
            )
        } else {
            format!(
                "{name}  ·  {}\n{}",
                self.tr("No disponible", "Unavailable"),
                path.display()
            )
        }
    }

    pub fn open(&mut self, path: PathBuf) -> Result<usize> {
        let path = path.canonicalize()?;
        if !path.is_dir() {
            return Err(self.tr("Carpeta no válida", "Invalid folder").into());
        }
        let path = project_root(&path).to_owned();
        if let Some(i) = self
            .tabs
            .iter()
            .position(|tab| tab.borrow().is_project() && tab.borrow().path == path)
        {
            return Ok(i);
        }
        let database = self.profile.home.join("trama.db");
        let (entries, branches, graph) = snapshot(
            &path,
            &database,
            &self.profile.server,
            &Default::default(),
            &HashSet::new(),
            false,
        )?;
        let mut catalog = Catalog {
            entries,
            ..Default::default()
        };
        catalog.search(Filter::All, String::new());
        self.sequence += 1;
        let target = Destination {
            tab: "home".into(),
            resource: path.to_string_lossy().into_owned(),
            revision: self.sequence,
        };
        let action = "project.open".to_string();
        self.dispatcher.register(target.clone());
        self.dispatcher.grant(
            Origin::Local,
            target.clone(),
            action.clone(),
            Permission::Allow,
        );
        let event = Event {
            instance: self.instance.clone(),
            origin: Origin::Local,
            id: self.sequence.to_string(),
            target,
            action,
        };
        if self.dispatcher.submit(event.clone()) != Ok(Status::Running) {
            return Err("project.open".into());
        }
        let result = self.profile.add(&path);
        self.dispatcher
            .finish(&event, result.is_ok())
            .map_err(|_| "project.open")?;
        self.dispatcher.remove(&event.target);
        result?;
        self.projects = self.profile.projects()?;
        let index = self.tabs.len();
        self.tabs.push(Rc::new(RefCell::new(Project {
            id: uuid::Uuid::new_v4().simple().to_string(),
            jobs: None,
            session: None,
            base: crate::base::Monitor::load(&path, &database)?,
            path,
            catalog,
            graph,
            files: Default::default(),
            branches,
            planning: HashSet::new(),
            database,
            server: self.profile.server.clone(),
            loading: None,
            monitor: Default::default(),
            next_scan: Instant::now() + Duration::from_secs(1),
            warning: None,
            review: None,
            closing: None,
            outcome: None,
            english: self.english,
        })));
        Ok(index)
    }

    pub fn add_session(&mut self, session: crate::sessions::Session) -> usize {
        self.add_independent(session.folder.clone(), Some(session))
    }
    pub fn jobs_tab(&mut self, origin: Option<usize>) -> usize {
        if let Some(i) = self.tabs.iter().position(|t| t.borrow().jobs.is_some()) {
            return i;
        }
        let folder = origin
            .map(|i| self.tabs[i].borrow().path.clone())
            .or_else(|| crate::sessions::installation().ok())
            .unwrap_or_default();
        self.add_independent(folder, None)
    }
    fn add_independent(
        &mut self,
        path: PathBuf,
        session: Option<crate::sessions::Session>,
    ) -> usize {
        let catalog = Catalog::default();
        let graph = Default::default();
        let branches = Default::default();
        let database = self.profile.home.join("trama.db");
        let index = self.tabs.len();
        self.tabs.push(Rc::new(RefCell::new(Project {
            id: uuid::Uuid::new_v4().simple().to_string(),
            jobs: session.is_none().then(Default::default),
            session,
            base: Default::default(),
            path,
            catalog,
            graph,
            files: Default::default(),
            branches,
            planning: HashSet::new(),
            database,
            server: self.profile.server.clone(),
            loading: None,
            monitor: Default::default(),
            next_scan: Instant::now() + Duration::from_secs(1),
            warning: None,
            review: None,
            closing: None,
            outcome: None,
            english: self.english,
        })));
        index
    }

    pub fn shell(&mut self, folder: &Path) -> Result<crate::shell::Shell> {
        crate::shell::Shell::open(&mut self.profile, folder)
    }
}

#[test]
fn independent_tabs() -> Result<()> {
    let tmp = tempfile::tempdir()?;
    let a = tmp.path().join("uno");
    let b = tmp.path().join("dos");
    let change = a.join("openspec/changes/azul");
    std::fs::create_dir_all(&change)?;
    std::fs::create_dir(&b)?;
    for file in ["proposal.md", "design.md"] {
        std::fs::write(change.join(file), file)?
    }
    let mut workspace = Workspace::new(Profile::open(&tmp.path().join("data"))?, a.clone())?;
    std::fs::create_dir_all(a.join("openspec/changes/archive/prueba"))?;
    std::fs::create_dir_all(a.join("openspec/specs/uno/dos"))?;
    std::fs::write(a.join("openspec/specs/uno/dos/spec.md"), "contenido")?;
    assert_eq!(catalog::local_counts(&a)?, (1, 1));
    assert_eq!(workspace.open(change)?, 0);
    {
        let mut tab = workspace.tabs[0].borrow_mut();
        tab.catalog.search(Filter::Changes, "azul".into());
        tab.catalog.change_document(1);
    }
    assert_eq!(workspace.open(b)?, 1);
    assert_eq!(workspace.tabs[1].borrow().catalog.filter, Filter::All);
    assert_eq!(workspace.open(a.join("."))?, 0);
    assert_eq!(workspace.tabs.len(), 2);
    let first = workspace.tabs[0].borrow();
    assert_eq!(first.catalog.query, "azul");
    assert_eq!(first.catalog.read().unwrap().text, "design.md");
    Ok(())
}

#[test]
fn branch_files() -> Result<()> {
    let tmp = tempfile::tempdir()?;
    let project = tmp.path().join("original");
    let branch = tmp.path().join("copy");
    for path in [&project, &branch] {
        std::fs::create_dir_all(path.join("openspec/changes/azul"))?
    }
    std::fs::write(branch.join("solo-en-rama"), "")?;
    let proposal = "openspec/changes/azul/proposal.md";
    std::fs::write(branch.join(proposal), "# Rama")?;
    std::fs::write(project.join(proposal), "# Original")?;
    let mut profile = Profile::open(&tmp.path().join("data"))?;
    profile.transaction(|tx|{
        tx.execute("INSERT INTO branches (name,project,origin,folder) VALUES ('spec/test',?,'changes/azul',?)",[project.to_str(),branch.to_str()])?;
        Ok(())
    })?;
    let mut app = Workspace::new(profile, project.clone())?;
    app.open(project)?;
    let mut tab = app.tabs[0].borrow_mut();
    assert!(!tab.files.visible);
    let draft = trama_core::edit::Draft::open(&tab.catalog, tab.editor_root()).unwrap();
    assert_eq!(draft.original, "# Rama");
    draft.save("# Butacas").unwrap();
    tab.reload();
    assert_eq!(tab.catalog.read().unwrap().text, "# Butacas");
    assert_eq!(
        std::fs::read_to_string(tab.path.join(proposal))?,
        "# Original"
    );
    assert_eq!(std::fs::read_to_string(branch.join(proposal))?, "# Butacas");
    for original in [false, true, true, false] {
        tab.files.original = original;
        tab.refresh_files();
        assert_eq!(
            tab.files
                .rows
                .iter()
                .any(|(path, _)| path.ends_with("solo-en-rama")),
            !original
        );
        tab.files.index = 0;
        tab.files.activate(false)?;
        assert!(
            tab.files
                .rows
                .iter()
                .any(|(path, _)| path.ends_with("changes"))
        );
        tab.files.activate(false)?;
    }
    Ok(())
}

#[test]
fn completed_specs_follow_the_archive() -> Result<()> {
    for managed in [false, true] {
        let tmp = tempfile::tempdir()?;
        let project = tmp.path().join("original");
        let copy = tmp.path().join("copy");
        let root = if managed { &copy } else { &project };
        let mut profile = Profile::open(&tmp.path().join("data"))?;
        let base = project.join("openspec/specs/informes");
        std::fs::create_dir_all(&base)?;
        std::fs::write(base.join("spec.md"), "Anterior")?;
        if managed {
            profile.transaction(|tx| {
                tx.execute("INSERT INTO branches (name,project,origin,folder) VALUES ('spec/test',?,'changes/exportar',?)",[project.to_str(),copy.to_str()])?;
                Ok(())
            })?;
        }
        let archive = root.join("openspec/changes/archive/2026-12-18-exportar");
        for name in ["datos/lista", "informes", "ajena"] {
            let path = root.join("openspec/specs").join(name);
            std::fs::create_dir_all(&path)?;
            std::fs::write(path.join("spec.md"), "Actual")?;
            if name != "ajena" {
                let delta = archive.join("specs").join(name);
                std::fs::create_dir_all(&delta)?;
                std::fs::write(delta.join("spec.md"), "Delta")?;
            }
        }
        std::fs::write(archive.join("tasks.md"), "- [x] Listo")?;
        let mut app = Workspace::new(profile, project.clone())?;
        app.open(project.clone())?;
        let mut tab = app.tabs[0].borrow_mut();
        tab.catalog.search(Filter::Changes, "sin resultados".into());
        tab.show_completed(&archive);
        assert_eq!(tab.catalog.filter, Filter::Specs);
        assert_eq!(tab.editor_root(), root);
        assert_eq!(tab.catalog.read().unwrap().text, "Actual");
        tab.reload();
        tab.catalog.search(Filter::Specs, "EXPORTAR".into());
        assert_eq!(tab.catalog.visible.len(), 2);
        for &i in &tab.catalog.visible {
            let e = &tab.catalog.entries[i];
            assert_eq!(e.kind, catalog::Kind::Spec);
            assert!(tab.entry_status(e).contains("exportar"));
            assert_eq!(e.documents[0].text, "Actual");
        }
        if managed {
            tab.catalog.search(Filter::Specs, "ajena".into());
            assert!(tab.catalog.visible.is_empty());
            tab.catalog.search(Filter::Specs, "Anterior".into());
            assert_eq!(tab.editor_root(), project);
        }
    }
    Ok(())
}
