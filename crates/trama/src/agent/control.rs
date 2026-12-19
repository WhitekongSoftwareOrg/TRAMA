use super::*;
use crate::{Workspace, services::Request as StopRequest, settings::Settings};
use rusqlite::{Connection, OpenFlags};
use std::{
    collections::HashMap,
    os::unix::{
        fs::{DirBuilderExt, PermissionsExt},
        net::UnixListener,
    },
    path::PathBuf,
    sync::{
        LazyLock,
        mpsc::{self, Receiver, SyncSender},
    },
    thread,
};
use trama_core::{Destination, Event, Origin, Permission, Status};
use trama_storage::Result as Local;
mod actions;
mod schedule;
static PROTOCOL: LazyLock<Value> =
    LazyLock::new(|| serde_json::from_str(include_str!("../protocol.json")).unwrap());
fn id() -> String {
    uuid::Uuid::new_v4().simple().to_string()
}
fn result(status: &str, reference: &str, target: Value) -> Value {
    json!({"version":1,"id":reference,"status":status,"target":target})
}
fn diagnostic(code: &str, en: bool) -> Value {
    json!({"code":code,"message":PROTOCOL["errors"][code][usize::from(en)]})
}
fn fail(code: &str, en: bool) -> Value {
    let mut value = result("failed", &id(), Value::Null);
    value["error"] = diagnostic(code, en);
    value
}
fn process(pid: u32) -> Option<(u32, String)> {
    let stat = fs::read_to_string(format!("/proc/{pid}/stat")).ok()?;
    let fields = stat
        .rsplit_once(") ")?
        .1
        .split_whitespace()
        .collect::<Vec<_>>();
    if fields.first()? == &"Z" {
        return None;
    }
    Some((fields.get(1)?.parse().ok()?, fields.get(19)?.to_string()))
}
fn descendant(mut pid: u32, root: u32, stamp: &str) -> bool {
    for _ in 0..256 {
        let Some((parent, created)) = process(pid) else {
            return false;
        };
        if pid == root {
            return created == stamp;
        }
        if parent == 0 {
            return false;
        }
        pid = parent
    }
    false
}
pub fn path(home: &Path, name: &str) -> PathBuf {
    home.join("control").join(name)
}
#[derive(Clone, PartialEq)]
struct Scope {
    session: String,
    project: Option<PathBuf>,
    folder: PathBuf,
    key: String,
    phase: String,
    pid: u32,
    stamp: String,
}
impl Scope {
    fn read(db: &Connection, server: &str, n: &str) -> Local<Self> {
        let (phase,folder,key,project,pid,stamp):(String,String,String,String,u32,String)=db.query_row("SELECT phase,folder,spec,project,pid,stamp FROM agent_origins JOIN agents USING(name) WHERE name=? AND mode=phase AND phase IN ('free','create','edit','develop','resolve')",[n],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?,r.get(4)?,r.get(5)?)))?;
        let folder = PathBuf::from(folder);
        let project = PathBuf::from(project);
        if !crate::clients::alive(db, server, n)?
            || !folder.is_dir()
            || !project.is_dir()
            || folder.canonicalize()? != folder
            || project.canonicalize()? != project
        {
            return Err("scope".into());
        }
        let project = if phase == "free" {
            if !key.is_empty() || project != folder {
                return Err("scope".into());
            }
            (folder != crate::sessions::installation()?).then_some(project)
        } else {
            if !crate::branches::list(db, &project)?
                .iter()
                .any(|b| b.root == folder && b.key() == Path::new(&key))
            {
                return Err("scope".into());
            }
            Some(project)
        };
        Ok(Self {
            session: n.into(),
            project,
            folder,
            key,
            phase,
            pid,
            stamp,
        })
    }
}
struct Binding {
    scope: Scope,
    path: PathBuf,
    content: String,
    origin: Origin,
}
impl Binding {
    fn valid(&self, app: &Workspace) -> bool {
        private(&self.path, false).is_ok()
            && fs::read_to_string(&self.path).is_ok_and(|s| s == self.content)
            && Connection::open_with_flags(
                app.profile.home.join("trama.db"),
                OpenFlags::SQLITE_OPEN_READ_ONLY,
            )
            .is_ok_and(|db| {
                Scope::read(&db, &app.profile.server, &self.scope.session)
                    .is_ok_and(|s| s == self.scope)
            })
    }
}
impl Drop for Binding {
    fn drop(&mut self) {
        let Ok(guard) = fs::File::open(self.path.parent().unwrap()) else {
            return;
        };
        if guard.lock().is_ok() && fs::read_to_string(&self.path).is_ok_and(|s| s == self.content) {
            let _ = fs::remove_file(&self.path);
        }
    }
}
struct Packet {
    pid: u32,
    request: Value,
    reply: SyncSender<Value>,
}
fn receive(mut socket: UnixStream, sender: SyncSender<Packet>) -> Local<()> {
    let creds = rustix::net::sockopt::socket_peercred(&socket)?;
    if creds.uid != rustix::process::getuid() {
        return Ok(());
    }
    socket.set_read_timeout(Some(Duration::from_secs(3)))?;
    socket.set_write_timeout(Some(Duration::from_secs(3)))?;
    let mut line = String::new();
    BufReader::new((&socket).take(LIMIT + 1)).read_line(&mut line)?;
    if !line.ends_with('\n') || line.len() as u64 > LIMIT {
        return Ok(());
    }
    let request = serde_json::from_str(&line)?;
    let (tx, rx) = mpsc::sync_channel(1);
    sender.try_send(Packet {
        pid: creds.pid.as_raw_pid() as u32,
        request,
        reply: tx,
    })?;
    let value = rx.recv_timeout(Duration::from_secs(6))?;
    writeln!(socket, "{value}")?;
    Ok(())
}
struct StopLookup {
    pending: Pending,
    worker: thread::JoinHandle<Option<StopRequest>>,
}
struct Pending {
    stop: Option<Box<StopRequest>>,
    current: Option<usize>,
    event: Event,
    args: Value,
    token: String,
    snapshot: Value,
}
#[cfg(feature = "gpui")]
pub struct UiRequest {
    pending: Pending,
    valid: bool,
}
#[cfg(feature = "gpui")]
impl UiRequest {
    pub fn action(&self) -> Option<(&str, &Value)> {
        self.valid
            .then_some((&self.pending.event.action, &self.pending.args))
    }
}
pub enum PlanEdit {
    Draft(String),
    Attach(PathBuf),
    Detach(usize),
}
impl PlanEdit {
    pub fn apply(self, form: &mut crate::planning::Plan) -> Option<String> {
        form.error.clear();
        match self {
            Self::Draft(text) => return Some(text),
            Self::Attach(path) => form.files.push(crate::planning::Attachment::File(path)),
            Self::Detach(index) if index < form.files.len() => {
                form.files.remove(index);
            }
            Self::Detach(_) => return None,
        }
        None
    }
}
pub enum Effect {
    Resize(String, u64),
    EditPlan(PlanEdit),
    Created(usize, crate::shell::Shell, String),
    Background(crate::scenes::Scene),
    Quit,
    Progress(usize, crate::activity::Progress),
    Diff(usize, Box<crate::differences::View>),
    Services(usize, Option<bool>),
    Plan(usize, Box<crate::planning::Plan>),
    Editor(usize, Box<trama_core::edit::Draft>),
    Connections,

    Removed(usize),
    Switch(Option<usize>),
    Shell(usize, crate::shell::Shell),
    Preferences,
}
enum Operation {
    Worker(Receiver<bool>),
    Clone {
        form: Box<crate::clone::CloneForm>,
        current: Option<usize>,
        snapshot: Value,
    },
}
struct Running {
    event: Event,
    token: String,
    operation: Operation,
    data: Value,
}
fn desktop_action(name: &str) -> bool {
    matches!(
        name,
        "history.search"
            | "history.filter"
            | "session.resume"
            | "alert.open"
            | "terminal.input"
            | "terminal.focus"
            | "terminal.scroll"
            | "clipboard.copy"
            | "clipboard.paste"
            | "field.select"
            | "settings.preview"
            | "folder.browse"
            | "view.scroll"
            | "pr.open"
            | "conflict.check"
            | "conflict.resolve"
            | "git.upload"
            | "pr.create"
    )
}
pub struct Control {
    pub desktop: bool,
    ui: Option<Pending>,
    #[cfg(feature = "gpui")]
    publication: Option<Pending>,
    pub sections: Vec<&'static str>,
    pub all_ports: bool,
    // Visible panels only. Limits and actual widths are expressed in CLI columns.
    pub widths: HashMap<&'static str, (u64, u64, u64)>,
    pub plan_files: Option<usize>,
    running: Vec<Running>,
    _root: tempfile::TempDir,
    address: PathBuf,
    links: HashMap<String, Binding>,
    pub panel: Option<String>,
    origins: Vec<Scope>,
    index: usize,
    listener: UnixListener,
    rx: Receiver<Packet>,
    tx: SyncSender<Packet>,
    workers: Vec<thread::JoinHandle<()>>,
    results: HashMap<(String, String), Value>,
    pending: Option<Pending>,
    lookup: Option<StopLookup>,
    pub effect: Option<Effect>,
    database: PathBuf,
    instance: String,
    next: std::time::Instant,
}
impl Control {
    pub fn start(app: &Workspace) -> Local<Self> {
        let dir = app.profile.home.join("control");
        if !dir.exists() {
            fs::DirBuilder::new().mode(0o700).create(&dir)?
        }
        let m = dir.symlink_metadata()?;
        if !m.is_dir()
            || m.uid() != rustix::process::getuid().as_raw()
            || m.mode() & 0o7777 != 0o700
        {
            return Err("control".into());
        }
        let root = tempfile::Builder::new()
            .prefix("trama-")
            .permissions(fs::Permissions::from_mode(0o700))
            .tempdir_in(if dir.as_os_str().len() < 74 {
                dir.as_path()
            } else {
                Path::new("/tmp")
            })?;
        let address = root.path().join("control");
        let listener = UnixListener::bind(&address)?;
        fs::set_permissions(&address, fs::Permissions::from_mode(0o600))?;
        listener.set_nonblocking(true)?;
        let (tx, rx) = mpsc::sync_channel(16);
        let database = app.profile.home.join("trama.db");
        let c = Self {
            sections: vec![],
            all_ports: false,
            widths: HashMap::new(),
            plan_files: None,
            running: Vec::new(),
            _root: root,
            address,
            listener,
            tx,
            rx,
            links: HashMap::new(),
            panel: None,
            origins: vec![],
            index: 0,
            workers: vec![],
            results: HashMap::new(),
            pending: None,
            desktop: false,
            ui: None,
            #[cfg(feature = "gpui")]
            publication: None,
            lookup: None,
            effect: None,
            database,
            instance: app.instance.clone(),
            next: std::time::Instant::now(),
        };
        c.recover()?;
        // Solo una sesión iniciada aquí recibe autorización inicial. Tras reiniciar
        // se exige una decisión local para volver a vincular el proceso superviviente.
        Ok(c)
    }
    pub fn access(&mut self, app: &Workspace, key: &str) {
        self.access_view(app, key, true)
    }
    pub fn access_view(&mut self, app: &Workspace, key: &str, hints: bool) {
        if key == "escape" {
            self.panel = None;
            self.origins.clear();
            return;
        }
        let title = app.tr("Acceso de agentes", "Agent access");
        let Ok(db) = Connection::open_with_flags(&self.database, OpenFlags::SQLITE_OPEN_READ_ONLY)
        else {
            self.panel = Some(format!("{title} · SQLite"));
            return;
        };
        if self.panel.is_none() {
            self.index = 0;
            self.origins = crate::shell::tmux(&app.profile.server)
                .args(["list-sessions", "-F", "#{session_name}"])
                .output()
                .ok()
                .map(|o| {
                    String::from_utf8_lossy(&o.stdout)
                        .lines()
                        .filter_map(|n| Scope::read(&db, &app.profile.server, n).ok())
                        .collect()
                })
                .unwrap_or_default();
        }
        self.index = match key {
            "up" => self.index.saturating_sub(1),
            "down" => (self.index + 1).min(self.origins.len().saturating_sub(1)),
            _ => self.index,
        };
        let mut text = if hints {
            format!(
                "{title}   ↑ ↓   {}   Esc",
                app.tr("Intro · Revocar o vincular", "Enter · Revoke or link")
            )
        } else {
            format!(
                "{title} · {}",
                app.tr("Revocar o vincular", "Revoke or link")
            )
        };
        if self.origins.is_empty() {
            text.push_str(app.tr("\nSin sesiones disponibles", "\nNo available sessions"))
        }
        if key == "enter"
            && let Some(origin) = self.origins.get(self.index).cloned()
        {
            if let Some(token) = self
                .links
                .iter()
                .find_map(|(t, b)| (b.scope == origin).then(|| t.clone()))
            {
                self.links.remove(&token);
                self.results.retain(|(t, _), _| t != &token);
            } else if Scope::read(&db, &app.profile.server, &origin.session)
                .is_ok_and(|new| new == origin)
            {
                let _ = self.bind(app, &db, &origin.session);
            }
        }
        for (i, s) in self.origins.iter().enumerate() {
            let state = if self.links.values().any(|b| b.scope == *s && b.valid(app)) {
                app.tr("Vinculado", "Linked")
            } else {
                app.tr("Sin acceso aquí", "No access here")
            };
            text.push_str(&format!(
                "\n{} {state} · {} · {} · {}",
                if i == self.index { "▸" } else { " " },
                s.session,
                s.phase,
                s.folder.display()
            ))
        }
        self.panel = Some(text)
    }
    fn bind(&mut self, app: &Workspace, db: &Connection, name: &str) -> Local<()> {
        let scope = Scope::read(db, &app.profile.server, name)?;
        let path = path(&app.profile.home, name);
        let guard = fs::File::open(path.parent().unwrap())?;
        guard.lock()?;
        if path.try_exists()? {
            private(&path, false)?;
        }
        if let Ok(previous) = fs::read_to_string(&path)
            && let Some(address) = previous.lines().next()
            && Path::new(address).exists()
            && UnixStream::connect(address).is_ok()
        {
            return Ok(());
        }
        let token = format!("{}{}", id(), id());
        let content = format!("{}\n{token}\n", self.address.display());
        let mut temp = tempfile::NamedTempFile::new_in(path.parent().unwrap())?;
        temp.write_all(content.as_bytes())?;
        if path.exists() {
            fs::remove_file(&path)?
        }
        temp.persist_noclobber(&path)?;
        let origin = Origin::Agent {
            session: name.into(),
            phase: scope.phase.clone(),
            generation: id(),
        };
        self.links.insert(
            token,
            Binding {
                scope,
                path,
                content,
                origin,
            },
        );
        Ok(())
    }
    pub fn prompt(&self, en: bool) -> Option<String> {
        let p = self.pending.as_ref()?;
        let l = self.links.get(&p.token)?;
        Some(format!(
            "{} · {} · {}\n{}\n{}\n{}",
            l.scope.session,
            l.scope.phase,
            l.scope.folder.display(),
            PROTOCOL["policy"][&p.event.action]["labels"][usize::from(en)].as_str()?,
            p.stop.as_ref().map_or_else(
                || p.args.to_string(),
                |stop| format!("{} · {}\n{}", p.event.id, p.args, stop.description(en))
            ),
            if en {
                "Ctrl+Enter Allow once    Esc Deny"
            } else {
                "Ctrl+Intro Permitir una vez    Esc Denegar"
            }
        ))
    }
    fn poll_stop(&mut self, app: &mut Workspace, busy: bool) -> bool {
        if !self
            .lookup
            .as_ref()
            .is_some_and(|job| job.worker.is_finished())
        {
            return false;
        }
        let StopLookup {
            mut pending,
            worker,
        } = self.lookup.take().unwrap();
        let key = (pending.token.clone(), pending.event.id.clone());
        let target = json!({"instance":self.instance});
        let valid = !busy
            && self.pending.is_none()
            && self.links.get(&pending.token).is_some_and(|b| b.valid(app))
            && snapshot(app) == pending.snapshot;
        let reply = if let Some(stop) = worker.join().ok().flatten()
            && valid
        {
            pending.stop = Some(Box::new(stop));
            self.pending = Some(pending);
            result("awaiting_user", &key.1, target)
        } else {
            let _ = app.dispatcher.decide(&Origin::Local, &pending.event, false);
            app.dispatcher.remove(&pending.event.target);
            let mut reply = result("failed", &key.1, target);
            reply["error"] = diagnostic(if valid { "target" } else { "changed" }, app.english);
            reply
        };
        if let Some(old) = self.results.get_mut(&key) {
            *old = reply;
        }
        true
    }
    pub fn tick(&mut self, app: &mut Workspace, current: Option<usize>, busy: bool) -> bool {
        let busy = busy || self.panel.is_some();
        if self.effect.is_some() || self.ui.is_some() {
            return true;
        }
        let mut changed = self.poll_stop(app, busy);
        self.running.retain_mut(|r| {
            let ok = match &mut r.operation {
                Operation::Clone {
                    form,
                    current: origin,
                    snapshot: previous,
                } => {
                    if !self.links.get(&r.token).is_some_and(|b| b.valid(app)) {
                        false
                    } else if let Some(path) = form.poll() {
                        let activate = !busy
                            && self.pending.is_none()
                            && self.effect.is_none()
                            && current == *origin
                            && snapshot(app) == *previous;
                        path.canonicalize().as_ref().ok() == Some(&path)
                            && crate::workspace::project_root(&path) == path
                            && app.open(path).is_ok_and(|i| {
                                r.data = json!({"tab":app.tabs[i].borrow().id});
                                if activate {
                                    self.effect = Some(Effect::Switch(Some(i)));
                                }
                                true
                            })
                    } else if form.busy() {
                        return true;
                    } else {
                        false
                    }
                }
                Operation::Worker(answer) => match answer.try_recv() {
                    Ok(v) => v,
                    Err(mpsc::TryRecvError::Disconnected) => false,
                    Err(mpsc::TryRecvError::Empty) => return true,
                },
            };
            let _ = app.dispatcher.finish(&r.event, ok);
            app.dispatcher.remove(&r.event.target);
            if self.links.contains_key(&r.token) {
                let mut reply = result(
                    if ok { "succeeded" } else { "failed" },
                    &r.event.id,
                    json!({"instance":self.instance}),
                );
                if ok {
                    reply["data"] = r.data.clone()
                } else {
                    reply["error"] = diagnostic("failed", app.english)
                }
                self.results
                    .insert((r.token.clone(), r.event.id.clone()), reply);
            }
            changed = true;
            false
        });
        let new = NEW.take();
        if !new.is_empty()
            && let Ok(db) =
                Connection::open_with_flags(&self.database, OpenFlags::SQLITE_OPEN_READ_ONLY)
        {
            for name in new {
                let _ = self.bind(app, &db, &name);
            }
        }
        self.workers.retain(|w| !w.is_finished());
        if self.workers.len() < 16
            && let Ok((socket, _)) = self.listener.accept()
        {
            let tx = self.tx.clone();
            self.workers.push(thread::spawn(move || {
                let _ = receive(socket, tx);
            }));
        }
        if self.next <= std::time::Instant::now() {
            self.next = std::time::Instant::now() + Duration::from_secs(1);
            if self
                .pending
                .as_ref()
                .is_some_and(|p| !self.links.get(&p.token).is_some_and(|b| b.valid(app)))
            {
                self.decide(app, false);
                changed = true
            }
            if !busy && self.pending.is_none() && self.lookup.is_none() {
                changed |= self.due(app, current)
            }
        }
        if self.effect.is_none()
            && let Ok(packet) = self.rx.try_recv()
        {
            let token = packet.request[0].as_str().unwrap_or("");
            let reply = if packet.request.as_array().is_some_and(|a| a.len() == 2)
                && self.links.get(token).is_some_and(|b| {
                    descendant(packet.pid, b.scope.pid, &b.scope.stamp) && b.valid(app)
                }) {
                self.handle(app, current, token, &packet.request[1], busy)
            } else {
                fail("denied", app.english)
            };
            let _ = packet.reply.send(reply);
            changed = true;
        }
        changed
    }
}
thread_local! {static NEW:std::cell::Cell<Vec<String>>=const{std::cell::Cell::new(Vec::new())};}
pub fn launched(n: String) {
    let mut pending = NEW.take();
    pending.push(n);
    NEW.set(pending)
}
fn available(scope: &Scope, name: &str, desktop: bool) -> std::result::Result<(), &'static str> {
    let rule = &PROTOCOL["policy"][name];
    if rule.is_null() {
        return Err("action");
    }
    if rule["local"] == true {
        return Err("local");
    }
    if scope.phase != "free" && rule["restricted"] == true {
        return Err("denied");
    }
    if desktop_action(name) {
        return if desktop { Ok(()) } else { Err("unavailable") };
    }
    if !matches!(
        name,
        "git.configure"
            | "targets.list"
            | "background.show"
            | "app.quit"
            | "project.clone"
            | "progress.jump"
            | "theme.list"
            | "theme.set"
            | "documents.list"
            | "document.open"
            | "settings.list"
            | "settings.save"
            | "tab.close"
            | "session.close"
            | "session.start"
            | "diff.show"
            | "editor.open"
            | "issue.open"
            | "plan.edit"
            | "plan.create"
            | "plan.attach"
            | "plan.draft"
            | "services.request_stop"
            | "layout.resize"
            | "services.filter"
            | "services.refresh"
            | "connections.generate"
            | "files.list"
            | "files.expand"
            | "files.root"
            | "file.open"
            | "tab.select"
            | "home.open"
            | "jobs.open"
            | "development.start"
            | "sections.list"
            | "section.open"
            | "section.close"
            | "tab.open"
            | "project.open"
            | "catalog.filter"
            | "entry.select"
            | "baseline.start"
            | "branch.create"
            | "base.list"
            | "base.select"
            | "base.update"
    ) {
        return Err("unavailable");
    }
    Ok(())
}
fn target(
    app: &Workspace,
    scope: &Scope,
    args: &Value,
) -> std::result::Result<Option<usize>, &'static str> {
    if !scope.key.is_empty() && args.get("entry").is_some_and(|e| e != &scope.key) {
        return Err("denied");
    }
    if let Some(section) = args["section"].as_str() {
        if args.get("decision").is_some() || args.get("entry").is_some() {
            return Err("invalid");
        }
        if scope.phase != "free" && section == "terminal" {
            return Err("denied");
        }
        if !matches!(section, "files" | "terminal" | "specs") {
            return Err("unavailable");
        }
    }
    let Some(tab) = args["tab"].as_str() else {
        return Ok(None);
    };
    let i = app
        .tabs
        .iter()
        .position(|t| t.borrow().id == tab)
        .ok_or("target")?;
    let p = app.tabs[i].borrow();
    if scope.phase != "free" && (scope.project.as_ref() != Some(&p.path) || !p.is_project()) {
        return Err("denied");
    }
    if args.get("section").is_some() && !p.is_project() {
        return Err("project");
    }
    if args["section"] == "files"
        && !scope.key.is_empty()
        && (p.files.original || p.worktree() != Some(&scope.folder))
    {
        return Err("denied");
    }
    if args.get("root").is_some()
        && scope.phase != "free"
        && (args["root"] == "project" || p.worktree() != Some(&scope.folder))
    {
        return Err("denied");
    }
    if !p.path.is_dir() {
        return Err("target");
    }
    Ok(Some(i))
}
fn snapshot(app: &Workspace) -> Value {
    json!([
        app.projects,
        app.tabs
            .iter()
            .map(|t| {
                let p = t.borrow();
                json!([
                    p.id,
                    p.path,
                    p.catalog.current().map(|e| &e.key),
                    p.catalog.read().map(|d| &d.path)
                ])
            })
            .collect::<Vec<_>>()
    ])
}
fn discovery(
    app: &Workspace,
    b: &Binding,
    current: Option<usize>,
    actions: bool,
    desktop: bool,
) -> Value {
    let s = &b.scope;
    if !actions {
        let tab = app
            .tabs
            .iter()
            .find(|t| {
                t.borrow()
                    .session
                    .as_ref()
                    .is_some_and(|f| Some(&f.shell.name) == Some(&s.session))
            })
            .or_else(|| {
                app.tabs.iter().find(|t| {
                    let p = t.borrow();
                    p.is_project() && Some(&p.path) == s.project.as_ref()
                })
            });
        let entry = tab.and_then(|t| {
            let p = t.borrow();
            let e = p.catalog.current()?;
            if s.key.is_empty() {
                Some(
                    e.key
                        .strip_prefix(p.path.join("openspec"))
                        .ok()?
                        .to_string_lossy()
                        .to_string(),
                )
            } else if p.worktree() == Some(s.folder.as_path()) {
                Some(s.key.clone())
            } else {
                None
            }
        });
        return json!({"instance":app.instance,"session":s.session,"phase":s.phase,"scope":if s.phase=="free"{"application"}else{"worktree"},"project":s.project,"folder":s.folder,"tab":tab.map(|t|t.borrow().id.clone()),"entry":entry,"language":if app.english{"en"}else{"es"}});
    }
    Value::Array(PROTOCOL["policy"].as_object().unwrap().iter().map(|(name,rule)|{
 let schema=&PROTOCOL["actions"][name];
 let tab=schema["required"].as_array().unwrap().iter().any(|v|v=="tab");
 let reason=available(s,name,desktop).err().or_else(||(tab&&current.is_none()&&name!="tab.select").then_some("project"));
 let label=&rule["labels"][usize::from(app.english)];
 json!({"id":name,"description":label,"effect":label,"schema":schema,"available":reason.is_none(),"reason":reason.map(|code|diagnostic(code,app.english)),"review":if rule["review"]==true{json!(true)}else if tab||name=="targets.list"{json!("conditional")}else{json!(false)},"schedulable":rule["schedule"]})
 }).collect())
}
impl Control {
    fn handle(
        &mut self,
        app: &mut Workspace,
        current: Option<usize>,
        token: &str,
        r: &Value,
        busy: bool,
    ) -> Value {
        let en = app.english;
        if r["version"] != 1 {
            return fail("version", en);
        }
        let b = &self.links[token];
        let cmd = r["command"].as_str().unwrap_or("");
        let fields: &[&str] = match cmd {
            "context" | "actions" | "schedule.list" => &[],
            "status" | "schedule.cancel" | "schedule.show" => &["id"],
            "run" => &["action", "args"],
            "schedule.create" => &["action", "args", "key", "at"],
            _ => return fail("action", en),
        };
        if r.as_object().is_none_or(|o| o.len() != fields.len() + 2)
            || fields.iter().any(|f| {
                if *f == "args" {
                    !r[f].is_object()
                } else {
                    !r[f]
                        .as_str()
                        .is_some_and(|v| !v.is_empty() && !v.contains('\0'))
                }
            })
        {
            return fail("invalid", en);
        }
        if cmd == "status" {
            return self
                .results
                .get(&(token.into(), r["id"].as_str().unwrap().into()))
                .cloned()
                .unwrap_or_else(|| fail("target", en));
        }
        if matches!(cmd, "context" | "actions") {
            let mut reply = result("succeeded", &id(), json!({"instance":self.instance}));
            reply["data"] = discovery(app, b, current, cmd == "actions", self.desktop);
            return reply;
        }
        if let Some(name) = r["action"].as_str() {
            let schema = &PROTOCOL["actions"][name];
            if schema.is_null() {
                return fail("action", en);
            }
            if validate(schema, &r["args"]).is_err() {
                return fail("invalid", en);
            }
        }
        if cmd.starts_with("schedule.") {
            return self.schedule(app, token, r);
        }
        let edit_plan = self.plan_files.is_some()
            && self.panel.is_none()
            && matches!(r["action"].as_str(), Some("plan.attach" | "plan.draft"));
        let service_panel = self.sections.contains(&"services")
            && self.panel.is_none()
            && matches!(
                r["action"].as_str(),
                Some("layout.resize" | "sections.list")
            );
        let action = r["action"].as_str().unwrap_or_default();
        let in_dialog = self.desktop
            && self.panel.is_none()
            && match action {
                "settings.preview" => self.sections.contains(&"settings"),
                "history.search" | "session.resume" => self.sections.contains(&"sessions"),
                "view.scroll" => {
                    self.sections.contains(&"services") && r["args"]["area"] == "service-list"
                }
                "conflict.resolve" | "pr.open" | "conflict.check" => {
                    self.sections.contains(&"publication")
                }
                "field.select" | "clipboard.paste" if r["args"].get("field").is_some() => self
                    .sections
                    .iter()
                    .any(|s| matches!(*s, "plan" | "clone" | "sessions" | "git")),
                _ => false,
            };
        if (busy && !edit_plan && !service_panel && !in_dialog)
            || self.pending.is_some()
            || self.lookup.is_some()
        {
            return fail("dialog", en);
        }
        self.dispatch(app, current, token, r, id())
    }
    fn dispatch(
        &mut self,
        app: &mut Workspace,
        current: Option<usize>,
        token: &str,
        r: &Value,
        reference: String,
    ) -> Value {
        let name = r["action"].as_str().unwrap_or("");
        let args = &r["args"];
        let b = &self.links[token];
        let s = &b.scope;
        let tab = match available(s, name, self.desktop).and_then(|_| target(app, s, args)) {
            Ok(i) => i,
            Err(code) => return fail(code, app.english),
        };
        if matches!(name, "plan.draft" | "plan.attach")
            && (self.plan_files.is_none() || tab.is_none() || tab != current)
        {
            return fail("unavailable", app.english);
        }
        if name == "layout.resize"
            && (tab != current
                || !self
                    .widths
                    .contains_key(args["panel"].as_str().unwrap_or_default()))
        {
            return fail("unavailable", app.english);
        }
        if name == "git.configure"
            && args["url"]
                .as_str()
                .is_some_and(|url| !crate::clone::agent_url(url) && !Path::new(url).is_absolute())
        {
            return fail("invalid", app.english);
        }
        if name == "project.clone"
            && !args["url"]
                .as_str()
                .is_some_and(|url| crate::clone::agent_url(url.trim()))
        {
            return fail("unavailable", app.english);
        }
        let review = PROTOCOL["policy"][name]["review"] == true
            || (name == "section.open" && args["section"] == "terminal")
            || name == "targets.list"
                && s.phase == "free"
                && app.projects.iter().any(|p| Some(p) != s.project.as_ref())
            || tab.is_some_and(|i| {
                let p = app.tabs[i].borrow();
                p.session.as_ref().map_or_else(
                    || Some(&p.path) != s.project.as_ref(),
                    |t| t.shell.name != s.session,
                )
            });
        let target = Destination {
            tab: args["tab"].as_str().unwrap_or("home").into(),
            resource: reference.clone(),
            revision: 0,
        };
        let event = Event {
            origin: b.origin.clone(),
            instance: self.instance.clone(),
            target: target.clone(),
            id: reference.clone(),
            action: name.into(),
        };
        app.dispatcher.register(target.clone());
        app.dispatcher.grant(
            event.origin.clone(),
            target,
            event.action.clone(),
            if review {
                Permission::Review
            } else {
                Permission::Allow
            },
        );
        let status = app.dispatcher.submit(event.clone());
        let pending = Pending {
            stop: None,
            current,
            token: token.into(),
            event,
            args: args.clone(),
            snapshot: snapshot(app),
        };
        let reply = match status {
            Ok(Status::Review) if name == "services.request_stop" => {
                let service = args["service"].as_str().unwrap_or_default().to_owned();
                self.lookup = Some(StopLookup {
                    pending,
                    worker: thread::spawn(move || StopRequest::resolve(&service)),
                });
                result("pending", &reference, json!({"instance":self.instance}))
            }
            Ok(Status::Review) => {
                self.pending = Some(pending);
                result(
                    "awaiting_user",
                    &reference,
                    json!({"instance":self.instance}),
                )
            }
            Ok(Status::Running) => self.execute(app, current, pending),
            _ => fail("denied", app.english),
        };
        self.results
            .insert((token.into(), reference), reply.clone());
        reply
    }
    pub fn decide(&mut self, app: &mut Workspace, allow: bool) {
        let Some(p) = self.pending.take() else { return };
        let key = (p.token.clone(), p.event.id.clone());
        let valid =
            self.links.get(&p.token).is_some_and(|b| b.valid(app)) && snapshot(app) == p.snapshot;
        let decision = app
            .dispatcher
            .decide(&Origin::Local, &p.event, allow && valid);
        let reply = if decision.is_ok() && allow && valid {
            self.execute(app, p.current, p)
        } else {
            app.dispatcher.remove(&p.event.target);
            let mut v = result(
                if allow { "failed" } else { "cancelled" },
                &p.event.id,
                json!({"instance":self.instance}),
            );
            if allow {
                v["error"] = diagnostic("changed", app.english)
            }
            v
        };
        self.record(&key.1, &reply);
        self.results.insert(key, reply);
    }
    #[cfg(feature = "gpui")]
    pub fn take_ui(&mut self, app: &Workspace, current: Option<usize>) -> Option<UiRequest> {
        let p = self.ui.take()?;
        let valid = self.links.get(&p.token).is_some_and(|b| {
            b.valid(app)
                && p.current == current
                && p.snapshot == snapshot(app)
                && target(app, &b.scope, &p.args).is_ok_and(|tab| tab.is_none() || tab == current)
        });
        Some(UiRequest { pending: p, valid })
    }
    #[cfg(feature = "gpui")]
    pub fn finish_ui(
        &mut self,
        app: &mut Workspace,
        request: UiRequest,
        data: std::result::Result<Value, &'static str>,
        review: bool,
    ) {
        let p = request.pending;
        if data.is_ok() && matches!(p.event.action.as_str(), "git.upload" | "pr.create") && review {
            let mut reply = result(
                "awaiting_user",
                &p.event.id,
                json!({"instance":self.instance}),
            );
            reply["data"] = json!({"step":"git"});
            self.results
                .insert((p.token.clone(), p.event.id.clone()), reply);
            self.publication = Some(p);
            return;
        }

        let _ = app.dispatcher.finish(&p.event, data.is_ok());
        app.dispatcher.remove(&p.event.target);
        let mut reply = result(
            if data.is_ok() { "succeeded" } else { "failed" },
            &p.event.id,
            json!({"instance":self.instance}),
        );
        match data {
            Ok(v) => reply["data"] = v,
            Err(e) => reply["error"] = diagnostic(e, app.english),
        }
        self.record(&p.event.id, &reply);
        self.results.insert((p.token, p.event.id), reply);
    }
    #[cfg(feature = "gpui")]
    pub fn publication_allowed(&self, app: &Workspace, current: Option<usize>) -> bool {
        self.publication.as_ref().is_none_or(|p| {
            p.current == current
                && snapshot(app) == p.snapshot
                && self.links.get(&p.token).is_some_and(|b| b.valid(app))
        })
    }
    #[cfg(feature = "gpui")]
    pub fn publication_finished(&mut self, app: &mut Workspace, outcome: Option<bool>) {
        let Some(p) = self.publication.take() else {
            return;
        };
        let _ = app.dispatcher.finish(&p.event, outcome == Some(true));
        app.dispatcher.remove(&p.event.target);
        let mut reply = result(
            match outcome {
                Some(true) => "succeeded",
                Some(false) => "failed",
                None => "cancelled",
            },
            &p.event.id,
            json!({"instance":self.instance}),
        );
        if outcome == Some(false) {
            reply["error"] = diagnostic("failed", app.english)
        }
        self.record(&p.event.id, &reply);
        self.results.insert((p.token, p.event.id), reply);
    }
    fn execute(&mut self, app: &mut Workspace, current: Option<usize>, p: Pending) -> Value {
        if desktop_action(&p.event.action) {
            let reply = result("pending", &p.event.id, json!({"instance":self.instance}));
            self.ui = Some(p);
            return reply;
        }
        let data = if let Some(stop) = p.stop {
            let (tx, answer) = mpsc::channel();
            thread::spawn(move || {
                let _ = tx.send(stop.stop());
            });
            self.running.push(Running {
                event: p.event.clone(),
                token: p.token.clone(),
                operation: Operation::Worker(answer),
                data: json!({"stopped":true}),
            });
            Ok(Value::Null)
        } else {
            self.perform(app, current, &p)
        };
        if data.is_ok() && self.running.iter().any(|r| r.event.id == p.event.id) {
            return result("pending", &p.event.id, json!({"instance":self.instance}));
        }
        let _ = app.dispatcher.finish(&p.event, data.is_ok());
        app.dispatcher.remove(&p.event.target);
        let mut v = result(
            if data.is_ok() { "succeeded" } else { "failed" },
            &p.event.id,
            json!({"instance":self.instance}),
        );
        match data {
            Ok(data) => v["data"] = data,
            Err(code) => v["error"] = diagnostic(code, app.english),
        }
        v
    }
    fn perform(
        &mut self,
        app: &mut Workspace,
        current: Option<usize>,
        p: &Pending,
    ) -> std::result::Result<Value, &'static str> {
        let s = &self.links[&p.token].scope;
        let args = &p.args;
        let name = p.event.action.as_str();
        let tab = target(app, s, args)?;
        let mut prefs = Settings::load(app.profile.settings());
        match name {
            "plan.draft" => {
                self.plan_files.ok_or("changed")?;
                self.effect = Some(Effect::EditPlan(PlanEdit::Draft(
                    args["description"].as_str().ok_or("invalid")?.into(),
                )));
                Ok(json!({"edited": true}))
            }
            "plan.attach" => {
                let count = self.plan_files.ok_or("changed")?;
                match (args.get("path"), args.get("index")) {
                    (Some(path), None) => {
                        let file = Path::new(path.as_str().ok_or("invalid")?);
                        if !file.is_absolute() || !file.is_file() || fs::File::open(file).is_err() {
                            return Err("unavailable");
                        }
                        self.effect = Some(Effect::EditPlan(PlanEdit::Attach(
                            file.canonicalize().map_err(|_| "target")?,
                        )));
                        Ok(json!({"count": count + 1}))
                    }
                    (None, Some(index)) => {
                        let index = index
                            .as_u64()
                            .filter(|n| *n < count as u64)
                            .ok_or("unavailable")?;
                        self.effect = Some(Effect::EditPlan(PlanEdit::Detach(index as usize)));
                        Ok(json!({"count": count - 1}))
                    }
                    _ => Err("invalid"),
                }
            }
            "background.show" => {
                if current.is_some() {
                    return Err("unavailable");
                }
                let index = args["index"].as_u64().ok_or("unavailable")?;
                let scene =
                    crate::scenes::Scene::load(index as usize).map_err(|_| "unavailable")?;
                self.effect = Some(Effect::Background(scene));
                Ok(json!({"index":index}))
            }
            "app.quit" => {
                if self.sections.contains(&"unsaved") {
                    return Err("unavailable");
                }
                self.effect = Some(Effect::Quit);
                Ok(json!({"exiting":true}))
            }
            "project.clone" => {
                let raw = args["parent"].as_str().ok_or("invalid")?;
                let parent = Path::new(raw);
                let url = args["url"].as_str().ok_or("invalid")?.trim();
                if !parent.is_absolute()
                    || !parent.is_dir()
                    || parent.canonicalize().ok().as_deref() != Some(parent)
                    || raw != raw.trim()
                    || !crate::clone::agent_url(url)
                {
                    return Err("unavailable");
                }
                let mut form = crate::clone::CloneForm::new(parent, app.english);
                form.url = url.into();
                form.start();
                if !form.busy() {
                    return Err("failed");
                }
                self.running.push(Running {
                    event: p.event.clone(),
                    token: p.token.clone(),
                    operation: Operation::Clone {
                        form: Box::new(form),
                        current,
                        snapshot: snapshot(app),
                    },
                    data: Value::Null,
                });
                Ok(Value::Null)
            }
            "theme.list" => Ok(
                json!({"theme":prefs.theme,"themes":crate::settings::PALETTES.keys().collect::<Vec<_>>()}),
            ),
            "theme.set" => {
                let theme = args["theme"].as_str().ok_or("theme")?;
                if !crate::settings::PALETTES.contains_key(theme) {
                    return Err("theme");
                }
                prefs.theme = theme.into();
                prefs.save(app).map_err(|_| "failed")?;
                self.effect = Some(Effect::Preferences);
                Ok(json!({"theme":theme}))
            }
            "connections.generate" => {
                self.effect = Some(Effect::Connections);
                Ok(json!({"requested":true}))
            }
            "settings.save" => {
                let result = actions::save(app, args)?;
                self.effect = Some(Effect::Preferences);
                Ok(result)
            }
            "session.start" => {
                let mut picker =
                    crate::sessions::Picker::new(app, tab).map_err(|_| "unavailable")?;
                picker.agents.selected[0] = picker
                    .agents
                    .available
                    .iter()
                    .copied()
                    .find(|t| args["tool"] == *t)
                    .ok_or("unavailable")?;
                if args["destination"] == "project" {
                    if picker.folders.len() < 2 {
                        return Err("project");
                    }
                } else {
                    picker.index = picker.folders.len() - 1
                }
                let i = picker.start(app).map_err(|_| "failed")?;
                self.effect = Some(Effect::Switch(Some(i)));
                let page = app.tabs[i].borrow();
                Ok(
                    json!({"tab":page.id,"session":page.session.as_ref().ok_or("failed")?.shell.name}),
                )
            }
            "session.close" | "tab.close" => {
                let i = tab
                    .or_else(|| {
                        app.tabs.iter().position(|t| {
                            t.borrow()
                                .session
                                .as_ref()
                                .is_some_and(|s| args["session"] == s.shell.name)
                        })
                    })
                    .ok_or("target")?;
                app.close_session(i).map_err(|_| "failed")?;

                self.effect = Some(Effect::Removed(i));
                Ok(json!({"closed":true}))
            }
            "layout.resize" => {
                let panel = args["panel"].as_str().ok_or("invalid")?;
                let &(min, max, _) = self.widths.get(panel).ok_or("unavailable")?;
                let width = args["width"]
                    .as_u64()
                    .filter(|n| *n > 0)
                    .ok_or("invalid")?
                    .clamp(min, max);
                let mut data = app.profile.settings().clone();
                data.insert(panel.into(), width.into());
                app.profile.save(data).map_err(|_| "failed")?;
                self.effect = Some(Effect::Resize(panel.into(), width));
                Ok(json!({"width":width}))
            }
            "sections.list" => {
                let i = tab.ok_or("target")?;
                let project = app.tabs[i].borrow();
                let active = current == Some(i);
                let mut sections = json!({});
                let terminal =
                    project.session.is_some() || active && self.sections.contains(&"terminal");
                for item in PROTOCOL["actions"]["section.open"]["properties"]["section"]["enum"]
                    .as_array()
                    .unwrap()
                {
                    let key = item.as_str().unwrap();
                    sections[key] = json!(match key {
                        "files" => project.files.visible,
                        "specs" => project.is_project() && !terminal && !project.files.visible,
                        "terminal" => terminal,
                        _ => active && self.sections.contains(&key),
                    });
                }
                Ok(
                    json!({"active":active,"sections":sections,"widths":self.widths.iter().filter(|_|active).map(|(key,(_,_,v))|(*key,*v)).collect::<HashMap<_,_>>(),"view":if terminal{"terminal"}else if project.jobs.is_some(){"jobs"}else{"specs"},"ports":if self.all_ports{"all"}else{"development"}}),
                )
            }
            "settings.list" => Ok(
                json!({"theme":prefs.theme,"accent":prefs.accent,"font":prefs.font,"font_size":prefs.size,"language":if prefs.english{"en"}else{"es"},"full_permissions":prefs.agents.full}),
            ),
            "targets.list" => {
                let tabs=app.tabs.iter().enumerate().filter_map(|(i,t)|{let p=t.borrow();let free=!p.is_project();if s.phase!="free"&&(free||Some(&p.path)!=s.project.as_ref()){return None}
 Some(json!({"id":p.id,"project":(!free).then_some(&p.path),"kind":if p.jobs.is_some(){"jobs"}else if free{"free"}else{"project"},"active":Some(i)==current}))}).collect::<Vec<_>>();
                Ok(
                    json!({"projects":if s.phase=="free"{app.projects.clone()}else{s.project.iter().cloned().collect()},"tabs":tabs}),
                )
            }
            "jobs.open" => {
                let i = app.jobs_tab(current);
                let mut page = app.tabs[i].borrow_mut();
                let view = page.jobs.as_mut().ok_or("target")?;
                view.query.clear();
                view.input(Some(args["query"].as_str().unwrap_or_default()));
                self.effect = Some(Effect::Switch(Some(i)));
                Ok(json!({"tab":page.id}))
            }
            "home.open" | "tab.open" => {
                self.effect = Some(Effect::Switch(None));
                Ok(json!({}))
            }
            "project.open" => {
                let path = PathBuf::from(args["path"].as_str().ok_or("target")?);
                if !path.is_absolute() || path.canonicalize().ok() != Some(path.clone()) {
                    return Err("target");
                }
                let i = app.open(path).map_err(|_| "target")?;
                self.effect = Some(Effect::Switch(Some(i)));
                Ok(json!({"tab":app.tabs[i].borrow().id}))
            }
            "tab.select" => {
                let i = tab.ok_or("target")?;
                self.effect = Some(Effect::Switch(Some(i)));
                Ok(json!({"tab":app.tabs[i].borrow().id}))
            }
            _ => {
                let i = tab.ok_or("target")?;
                let mut project = app.tabs[i].borrow_mut();
                if !project.is_project() {
                    return Err("project");
                }
                if matches!(
                    name,
                    "files.list" | "files.expand" | "files.root" | "file.open"
                ) {
                    let result = actions::files(&mut project, name, args)?;
                    self.effect = Some(Effect::Switch(Some(i)));
                    return Ok(result);
                }
                if name == "git.configure" {
                    let mut form = crate::base::Form::new(&project).map_err(|_| "project")?;
                    if let Some(v) = args["name"].as_str() {
                        form.name = v.into();
                    }
                    if let Some(v) = args["email"].as_str() {
                        form.email = v.into();
                    }
                    if let Some(v) = args["ssh"].as_bool() {
                        *form.enabled.as_mut().ok_or("unavailable")? = v;
                    }
                    form.url = args["url"].as_str().unwrap_or_default().into();
                    form.save(&mut project, &mut app.profile)
                        .map_err(|_| "failed")?;
                    return Ok(json!({"configured":true}));
                }
                let root = project.path.join("openspec");
                let mut docs = vec![];
                let mut selected = None;
                for e in &project.catalog.entries {
                    let Some(key) = e.key.strip_prefix(&root).ok() else {
                        continue;
                    };
                    let folder = project.branches.get(&e.key).unwrap_or(&project.path);
                    if !s.key.is_empty() && folder != &s.folder {
                        continue;
                    }
                    let key = if s.key.is_empty() {
                        key.to_string_lossy().to_string()
                    } else {
                        s.key.clone()
                    };
                    let documents = e
                        .documents
                        .iter()
                        .map(|d| {
                            d.path
                                .strip_prefix(folder)
                                .unwrap_or(&d.path)
                                .to_string_lossy()
                                .to_string()
                        })
                        .collect::<Vec<_>>();
                    if args["entry"] == key {
                        if name == "progress.jump"
                            && args["index"]
                                .as_u64()
                                .is_none_or(|v| v >= e.tasks().1 as u64)
                        {
                            return Err("unavailable");
                        }
                        if selected.is_some()
                            || args
                                .get("origin")
                                .is_some_and(|v| v.as_str() != folder.to_str())
                        {
                            return Err("target");
                        }
                        let index = if let Some(doc) = args["document"].as_str() {
                            documents.iter().position(|d| d == doc).ok_or("target")?
                        } else {
                            0
                        };
                        selected = Some((e.key.clone(), index))
                    }
                    docs.push(json!({"entry":key,"origin":folder,"documents":documents,"tasks":e.tasks().1,"read_only":e.documents.iter().any(|d|d.revision.is_some())}));
                }
                if name == "documents.list" {
                    return Ok(json!(docs));
                }
                if args.get("entry").is_some() {
                    let (key, d) = selected.ok_or("target")?;
                    let c = &mut project.catalog;
                    c.search(trama_core::catalog::Filter::All, String::new());
                    let pos = c.position(&key).ok_or("target")?;
                    c.select(pos);
                    c.document = d;
                }
                match name {
                    "progress.jump" => {
                        let index = args["index"].as_u64().ok_or("invalid")? as usize;
                        let mut view = crate::activity::Progress::default();
                        view.update(&project);
                        let checked = view.select_task(index).ok_or("unavailable")?;
                        self.effect = Some(Effect::Progress(i, view));
                        return Ok(json!({"index":index,"checked":checked}));
                    }
                    "catalog.filter" => {
                        use trama_core::catalog::{Filter, Group};
                        let c = &mut project.catalog;
                        if args.get("status").is_some() && args["filter"] != "changes" {
                            return Err("invalid");
                        }
                        c.group = match args["status"].as_str() {
                            Some("working") => Group::Working,
                            Some("push") => Group::Push,
                            Some("pr") => Group::Pr,
                            _ => Group::All,
                        };
                        c.search(
                            match args["filter"].as_str() {
                                Some("changes") => Filter::Changes,
                                Some("base") => Filter::Specs,
                                Some("pending") => Filter::Pending,
                                _ => Filter::All,
                            },
                            args["query"].as_str().unwrap_or("").into(),
                        )
                    }
                    "document.open" | "entry.select" => (),
                    "diff.show" => {
                        if !s.key.is_empty() && project.worktree() != Some(&s.folder) {
                            return Err("denied");
                        }
                        let mut view =
                            crate::differences::View::open(&project).map_err(|_| "unavailable")?;
                        view.select(args["scope"] == "pending", args["file"].as_str())
                            .map_err(|_| "target")?;
                        let data = json!({"files":view.files.iter().map(|(f,_)|f).collect::<Vec<_>>(),"scope":args["scope"],"file":args["file"]});
                        self.effect = Some(Effect::Diff(i, Box::new(view)));
                        return Ok(data);
                    }
                    "editor.open" => {
                        if project.closing.is_some() {
                            return Err("unavailable");
                        }
                        let draft =
                            trama_core::edit::Draft::open(&project.catalog, project.editor_root())
                                .map_err(|_| "unavailable")?;
                        self.effect = Some(Effect::Editor(i, Box::new(draft)));
                        return Ok(json!({"entry":args["entry"],"document":args["document"]}));
                    }
                    "plan.create" => {
                        let description = args["description"].as_str().ok_or("invalid")?;
                        let mut form =
                            crate::planning::Plan::new(&project, false, prefs.agents.selected[1])
                                .map_err(|_| "unavailable")?;
                        if let Some(paths) = args["attachments"].as_array() {
                            for path in paths {
                                let path = path.as_str().ok_or("invalid")?;
                                if !Path::new(path).is_absolute() || !form.attach(path) {
                                    return Err("unavailable");
                                }
                            }
                        }
                        if project.closing.is_some()
                            || description.trim().is_empty() && form.files.is_empty()
                        {
                            return Err("unavailable");
                        }
                        let (shell, folder) = form
                            .create_from_agent(&project, &mut app.profile, description)
                            .map_err(|_| "failed")?;
                        let reply = json!({"session":shell.name,"phase":"create"});
                        project.reload();
                        let key = project
                            .branches
                            .iter()
                            .find(|(_, root)| **root == folder)
                            .map(|(key, _)| key.clone());
                        if let Some(key) = key {
                            project
                                .catalog
                                .search(trama_core::catalog::Filter::All, String::new());
                            if let Some(pos) = project.catalog.position(&key) {
                                project.catalog.select(pos);
                            }
                        }
                        self.effect = Some(Effect::Created(
                            i,
                            shell,
                            format!("{} · {}", form.title(), crate::clients::name(form.tool)),
                        ));
                        return Ok(reply);
                    }
                    "issue.open" | "plan.edit" => {
                        let mut form = crate::planning::Plan::new(
                            &project,
                            name == "plan.edit",
                            prefs.agents.selected[1],
                        )
                        .map_err(|_| "unavailable")?;
                        if name == "issue.open" {
                            form.issue = true;
                            form.tool = prefs.agents.selected[0]
                        }
                        self.effect = Some(Effect::Plan(i, Box::new(form)));
                        return Ok(json!({"opened":true}));
                    }
                    "services.filter" | "services.refresh" => {
                        self.effect = Some(Effect::Services(
                            i,
                            args["ports"].as_str().map(|p| p == "all"),
                        ));
                        return Ok(json!({"ports":args["ports"]}));
                    }
                    "development.start" => {
                        let shell = crate::clients::develop(
                            &project,
                            &mut app.profile,
                            prefs.agents.selected[2],
                        )
                        .map_err(|_| "failed")?;
                        project.reload();
                        self.effect = Some(Effect::Shell(i, shell));
                        return Ok(json!({"tab":project.id,"entry":args["entry"]}));
                    }
                    "section.open" | "section.close" => {
                        let open = name == "section.open";
                        let section = args["section"].as_str().ok_or("invalid")?;
                        match section {
                            "files" => {
                                project.files.visible = open;
                                if open {
                                    project.refresh_files()
                                }
                            }
                            "specs" if open => project.files.visible = false,
                            "terminal" if open => {
                                let shell =
                                    crate::shell::Shell::open(&mut app.profile, &project.path)
                                        .map_err(|_| "failed")?;
                                self.effect = Some(Effect::Shell(i, shell));
                                return Ok(json!({"section":section,"visible":true}));
                            }
                            "terminal" => (),
                            _ => return Err("unavailable"),
                        }
                        self.effect = Some(Effect::Switch(Some(i)));
                        return Ok(json!({"section":section,"visible":open}));
                    }
                    "branch.create" => {
                        if project.worktree().is_some() {
                            return Err("unavailable");
                        }
                        let origin = args["entry"].as_str().ok_or("target")?;
                        let branch = crate::planning::tree::open(
                            &mut app.profile,
                            &project,
                            origin,
                            "codex",
                        )
                        .map_err(|_| "failed")?;
                        project.reload();
                        return Ok(json!({"entry":branch.key}));
                    }
                    "base.list" | "base.select" => {
                        let root = project.path.clone();
                        let data = project
                            .base
                            .options(
                                &root,
                                &mut app.profile,
                                args["ref"].as_str(),
                                args["query"].as_str().unwrap_or_default(),
                            )
                            .map_err(|_| "target")?;
                        if name == "base.select" {
                            project.reload()
                        }
                        return Ok(data);
                    }
                    "baseline.start" | "base.update" => {
                        let (tx, answer) = mpsc::channel();
                        let data = if name == "base.update" {
                            let root = project.path.clone();
                            let db = project.database.clone();
                            let reference = args["ref"].as_str().ok_or("invalid")?;
                            if !project.base.update(&root, &db, app.english, reference, tx) {
                                return Err("unavailable");
                            }
                            json!({"ref":reference})
                        } else {
                            if !project.can_review() {
                                return Err("unavailable");
                            }
                            project.review_for(Some(tx));
                            json!({"tab":project.id})
                        };
                        self.running.push(Running {
                            event: p.event.clone(),
                            token: p.token.clone(),
                            operation: Operation::Worker(answer),
                            data,
                        });
                        return Ok(Value::Null);
                    }
                    _ => return Err("unavailable"),
                }
                self.effect = Some(Effect::Switch(Some(i)));
                Ok(json!({"tab":project.id,"entry":args["entry"],"document":args["document"]}))
            }
        }
    }
}

#[test]
fn desktop_catalog_respects_scope_and_local_only_actions() {
    let mut scope = Scope {
        session: String::new(),
        project: None,
        folder: PathBuf::new(),
        key: String::new(),
        phase: "free".into(),
        pid: 0,
        stamp: String::new(),
    };
    for (name, rule) in PROTOCOL["policy"].as_object().unwrap() {
        scope.phase = "free".into();
        let local = rule["local"] == true;
        assert_eq!(
            available(&scope, name, true),
            if local { Err("local") } else { Ok(()) },
            "{name}"
        );
        scope.phase = "create".into();
        if !local && rule["restricted"] == true {
            assert_eq!(available(&scope, name, true), Err("denied"), "{name}");
        }
        if desktop_action(name) {
            assert_ne!(rule["schedule"], true, "{name}");
        }
    }
}
