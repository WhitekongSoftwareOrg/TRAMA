use super::*;
use rusqlite::{Connection, OpenFlags};
use std::{
    collections::{HashMap, HashSet},
    process::{Command, Stdio},
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use trama_core::catalog::AgentState as State;
pub fn archives(root: &Path) -> Vec<String> {
    let path = root.join("openspec/changes/archive");
    if path.is_symlink() {
        return vec![];
    }
    std::fs::read_dir(path)
        .into_iter()
        .flatten()
        .flatten()
        .filter(|e| e.file_type().is_ok_and(|f| f.is_dir()))
        .filter_map(|e| e.file_name().into_string().ok())
        .filter(|s| !s.starts_with('.'))
        .collect()
}
fn archived(folder: &Path, key: &str, before: &str) -> Option<String> {
    let old = serde_json::from_str::<HashSet<String>>(before).ok()?;
    let mut found = HashSet::new();
    for dir in archives(folder) {
        if old.contains(&dir) {
            continue;
        }
        let title = if dir
            .get(..10)
            .is_some_and(|s| chrono::NaiveDate::parse_from_str(s, "%Y-%m-%d").is_ok())
            && dir.as_bytes().get(10) == Some(&b'-')
        {
            &dir[11..]
        } else {
            &dir
        };
        if key.strip_prefix("changes/").is_none_or(|s| s == title)
            && !folder.join("openspec/changes").join(title).exists()
        {
            found.insert(title.to_owned());
        }
    }
    if found.len() == 1 {
        found.into_iter().next()
    } else {
        None
    }
}
#[derive(Clone, Copy, PartialEq, Debug)]
enum Event {
    Question,
    Turn,
    Archive,
}
#[derive(Default)]
struct Track {
    state: State,
    idle: u8,
    archived: bool,
}
impl Track {
    fn update(&mut self, state: State, finished: bool) -> Option<Event> {
        if finished && !self.archived {
            self.archived = true;
            self.state = State::Idle;
            return Some(Event::Archive);
        }
        let old = self.state;
        if old == State::Working && state == State::Idle && self.idle == 0 {
            self.idle = 1;
            return None;
        }
        self.state = state;
        self.idle = 0;
        match (old, state) {
            (State::Working, State::Idle) if !self.archived => Some(Event::Turn),
            (s, State::Waiting) if s != State::Waiting => Some(Event::Question),
            _ => None,
        }
    }
}
struct Sample {
    record: Record,
    state: State,
    finished: bool,
}
fn sample(home: PathBuf, server: String) -> Result<Vec<Sample>> {
    let db = Connection::open_with_flags(home.join("trama.db"), OpenFlags::SQLITE_OPEN_READ_WRITE)?;
    db.busy_timeout(Duration::from_millis(200))?;
    let live = mux::list_sessions(&server)?;
    let mut q = db.prepare(
        "SELECT a.name,a.tool,a.mode,a.project,a.spec,coalesce(o.folder,a.project),
                d.spec,d.prior,r.native
         FROM agents a LEFT JOIN agent_runs r USING(name)
         LEFT JOIN agent_origins o USING(name) LEFT JOIN developments d USING(name)
         WHERE a.mode!='shell' AND d.finished IS NULL ORDER BY a.rowid",
    )?;
    let mut rows = q.query([])?;
    let mut result = vec![];
    while let Some(row) = rows.next()? {
        let get = |i| row.get::<_, String>(i).unwrap_or_default();
        let n = get(0);
        let folder = PathBuf::from(get(5));
        let finished = if !get(7).is_empty()
            && let Some(title) = archived(&folder, &get(6), &get(7))
        {
            db.execute(
                "UPDATE developments SET finished=? WHERE name=? AND finished IS NULL",
                [&title, &n],
            )? == 1
        } else {
            false
        };
        let session = live.iter().find(|s| s.name == n && !s.dead);
        let active = session.is_some() && crate::clients::alive(&db, &server, &n).unwrap_or(false);
        if active
            && get(1) == "codex"
            && get(8).is_empty()
            && let Some(id) = session.and_then(|s| super::sources::codex_thread(s.pid, &folder))
        {
            db.execute(
                "UPDATE agent_runs SET native=? WHERE name=? AND native=''",
                [format!("codex:{id}"), n.clone()],
            )?;
        }
        if !active && !finished {
            continue;
        }
        let state = if active {
            match mux::capture(&server, &n, None) {
                Ok(text) => crate::status::pane(&text),
                Err(_) if !finished => continue,
                Err(_) => State::Idle,
            }
        } else {
            State::Idle
        };
        let mut record = Record {
            live: Some(n),
            tool: get(1),
            mode: get(2),
            project: get(3).into(),
            folder,
            key: get(4),
            ..Default::default()
        };
        record.title = if record.key.is_empty() {
            record.live.clone().unwrap()
        } else if record.key.starts_with("branch/") {
            crate::branches::list(&db, &record.project)
                .ok()
                .and_then(|branches| {
                    branches
                        .into_iter()
                        .find(|b| b.root == record.folder && b.key() == Path::new(&record.key))
                })
                .and_then(|b| b.assigned().ok().flatten())
                .map(|e| e.title)
                .unwrap_or_else(|| record.key.clone())
        } else {
            record.key.clone()
        };
        result.push(Sample {
            record,
            state,
            finished,
        })
    }
    Ok(result)
}
struct Alert {
    record: Record,
    kind: Event,
    time: chrono::DateTime<chrono::Local>,
    pending: bool,
}
impl Alert {
    fn label(&self, en: bool) -> String {
        let r = &self.record;
        let kind = match (self.kind, en) {
            (Event::Question, true) => "Question",
            (Event::Question, false) => "Pregunta",
            (Event::Turn, true) => "Turn complete",
            (Event::Turn, false) => "Turno terminado",
            (Event::Archive, true) => "Archived",
            (Event::Archive, false) => "Archivado",
        };
        format!(
            "{} · {kind} · {} · {} · {}",
            self.time.format("%Y-%m-%d %H:%M:%S"),
            name(&r.tool),
            crate::folders::name(&r.project),
            r.title
        )
    }
    fn resolve(&self, app: &mut Workspace) -> Result<Record> {
        use rusqlite::OptionalExtension;
        let mut record = self.record.clone();
        let server = app.profile.server.clone();
        let deleted = app.tr("Sesión eliminada", "Session deleted");
        let native =
            app.profile.transaction(|tx| {
                let params = rusqlite::params![
                    self.session(),
                    record.tool,
                    record.project.to_str(),
                    record.key
                ];
                let native = tx.query_row(
                "SELECT coalesce(r.native,'') FROM agents a LEFT JOIN agent_runs r USING(name)
                 WHERE a.name=? AND a.tool=? AND a.project=? AND a.spec=?",
                params,
                |r| r.get::<_, String>(0),
            ).optional()?.ok_or(deleted)?;
                if crate::clients::alive(tx, &server, self.session())? {
                    return Ok(None);
                }
                // A previous click may have resumed the same conversation in a new PTY.
                let mut query = tx.prepare(
                    "SELECT a.name FROM agents a JOIN agent_runs r USING(name)
                 JOIN agent_origins o USING(name) WHERE r.native=? AND r.native!=''
                 AND a.tool=? AND a.project=? AND a.spec=? AND o.folder=? ORDER BY a.rowid DESC",
                )?;
                let params = rusqlite::params![
                    native,
                    record.tool,
                    record.project.to_str(),
                    record.key,
                    record.folder.to_str()
                ];
                for name in query.query_map(params, |row| row.get::<_, String>(0))? {
                    let name = name?;
                    if crate::clients::alive(tx, &server, &name)? {
                        record.live = Some(name);
                        return Ok(None);
                    }
                }
                Ok(Some(native))
            })?;
        if let Some(native) = native {
            let missing = app.tr(
                "Sesión no disponible en el historial",
                "Session unavailable in history",
            );
            let saved =
                super::saved_conversation(&app.profile.home, &record.tool, &native, &record.folder)
                    .ok_or(missing)?;
            record.live = None;
            record.id = saved.id;
            record.file = saved.file;
        }
        Ok(record)
    }
    fn session(&self) -> &str {
        self.record.live.as_deref().unwrap_or("")
    }
}
#[derive(Default)]
pub struct Alerts {
    live: Vec<Record>,
    tracking: HashMap<String, Track>,
    items: Vec<Alert>,
    next: Option<Instant>,
    worker: Option<JoinHandle<Vec<Sample>>>,
    pub query: String,
    pub index: usize,
    pub error: String,
    en: bool,
    toast: Option<(usize, Instant)>,
    actions: Vec<JoinHandle<Option<usize>>>,
}
impl Alerts {
    pub fn tick(&mut self, app: &Workspace, visible: Option<&str>) -> bool {
        self.en = app.english;
        let mut changed = false;
        if self.toast.is_some_and(|(_, time)| Instant::now() >= time) {
            self.toast = None;
            changed = true
        }
        if self.worker.as_ref().is_some_and(|h| h.is_finished()) {
            let samples = self.worker.take().unwrap().join().unwrap_or_default();
            let live: Vec<_> = samples
                .iter()
                .filter(|s| !s.finished)
                .map(|s| s.record.clone())
                .collect();
            changed |= self.live != live;
            self.live = live;
            for sample in samples {
                let n = sample.record.live.clone().unwrap();
                let track = self.tracking.entry(n.clone()).or_default();
                let event = track.update(sample.state, sample.finished);
                if track.state != State::Waiting {
                    for item in &mut self.items {
                        if item.session() == n && item.kind == Event::Question && item.pending {
                            item.pending = false;
                            changed = true
                        }
                    }
                }
                if let Some(kind) = event {
                    let item = Alert {
                        record: sample.record,
                        kind,
                        time: chrono::Local::now(),
                        pending: Some(n.as_str()) != visible,
                    };
                    let id = self.items.len();
                    if item.pending {
                        let text = item.label(self.en);
                        self.toast = Some((id, Instant::now() + Duration::from_secs(6)));
                        self.actions.push(thread::spawn(move || {
                            let mut sound = Command::new("canberra-gtk-play");
                            let _ = sound
                                .args([
                                    "-i",
                                    if kind == Event::Question {
                                        "dialog-question"
                                    } else {
                                        "complete"
                                    },
                                ])
                                .stderr(Stdio::null())
                                .status();
                            std::env::var_os("DBUS_SESSION_BUS_ADDRESS")?;
                            let out = Command::new("timeout")
                                .args([
                                    "12",
                                    "notify-send",
                                    "--expire-time=6000",
                                    "--action=open=Trama",
                                    "--",
                                    "Trama",
                                    &text,
                                ])
                                .output()
                                .ok()?;
                            (out.stdout == b"open\n").then_some(id)
                        }));
                    }
                    self.items.push(item);
                    changed = true
                }
            }
        }
        if self.worker.is_none() && self.next.is_none_or(|t| Instant::now() >= t) {
            let home = app.profile.home.clone();
            let server = app.profile.server.clone();
            self.next = Some(Instant::now() + Duration::from_millis(750));
            self.worker = Some(thread::spawn(move || {
                sample(home, server).unwrap_or_default()
            }));
        }
        changed
    }
    #[cfg(feature = "gpui")]
    pub fn session_tool(&self, name: &str) -> Option<&str> {
        self.live
            .iter()
            .find(|r| r.live.as_deref() == Some(name))
            .map(|r| r.tool.as_str())
    }

    #[cfg(feature = "gpui")]
    pub fn tools_for(
        &self,
        project: &crate::workspace::Project,
        entry: Option<&trama_core::catalog::Entry>,
    ) -> Vec<&str> {
        let mut tools = Vec::new();
        for r in &self.live {
            if r.project != project.path || tools.contains(&r.tool.as_str()) {
                continue;
            }
            if let Some(entry) = entry {
                let matches = if let Some(branch) = r.key.strip_prefix("branch/") {
                    project
                        .graph
                        .links
                        .get(&entry.key)
                        .is_some_and(|link| link.name == branch)
                } else {
                    !r.key.is_empty() && entry.key == project.path.join("openspec").join(&r.key)
                };
                if !matches {
                    continue;
                }
            }
            tools.push(r.tool.as_str());
        }
        tools
    }

    pub fn has_action(&self) -> bool {
        self.actions.iter().any(|h| h.is_finished())
    }
    pub fn action(&mut self) -> Option<usize> {
        while let Some(index) = self.actions.iter().position(|h| h.is_finished()) {
            if let Ok(Some(id)) = self.actions.swap_remove(index).join() {
                return Some(id);
            }
        }
        None
    }
    pub fn pending_count(&self) -> usize {
        self.items
            .iter()
            .filter(|a| a.pending)
            .map(|a| a.session())
            .collect::<HashSet<_>>()
            .len()
    }
    pub fn bell(&self) -> String {
        format!("🔔 {}", self.pending_count())
    }
    pub fn question(&self) -> bool {
        self.items
            .iter()
            .any(|a| a.pending && a.kind == Event::Question)
    }
    pub fn priority(&self) -> Option<usize> {
        self.items
            .iter()
            .rposition(|a| a.pending && a.kind == Event::Question)
            .or_else(|| self.items.iter().rposition(|a| a.pending))
    }
    pub fn toast(&self) -> Option<(usize, String)> {
        self.toast.map(|(i, _)| (i, self.items[i].label(self.en)))
    }
    pub fn rows(&self) -> Vec<(usize, String)> {
        let q = super::recent::fold(&self.query);
        self.items
            .iter()
            .enumerate()
            .rev()
            .map(|(i, a)| (i, a.label(self.en)))
            .filter(|(_, text)| {
                let text = super::recent::fold(text);
                q.split_whitespace().all(|word| text.contains(word))
            })
            .collect()
    }
    pub fn select(&mut self, delta: isize) {
        self.index = self
            .index
            .saturating_add_signed(delta)
            .min(self.rows().len().saturating_sub(1))
    }
    pub fn open(&mut self, id: usize, app: &mut Workspace) -> Result<(usize, Shell)> {
        let item = self.items.get(id).ok_or("Alert")?;
        let record = item.resolve(app)?;
        let dest = record.open_session(app, true)?;
        let n = item.session().to_owned();
        for item in &mut self.items {
            if item.session() == n {
                item.pending = false
            }
        }
        if self.toast.is_some_and(|(key, _)| key == id) {
            self.toast = None
        }
        Ok(dest)
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn search_includes_read_alerts_and_preserves_ids() {
        let mut alerts = Alerts::default();
        for (title, pending) in [("Sesión azul", false), ("Nueva", true)] {
            alerts.items.push(Alert {
                record: Record {
                    title: title.into(),
                    tool: "codex".into(),
                    ..Default::default()
                },
                kind: Event::Turn,
                time: chrono::Local::now(),
                pending,
            });
        }
        alerts.query = "CODEX sesion".into();
        assert_eq!(alerts.rows().iter().map(|r| r.0).collect::<Vec<_>>(), [0]);
        alerts.query.clear();
        assert_eq!(
            alerts.rows().iter().map(|r| r.0).collect::<Vec<_>>(),
            [1, 0]
        );
    }

    #[test]
    fn reopen_exact_conversation() -> Result<()> {
        use std::{fs, os::unix::fs::PermissionsExt};
        // Isolate the fake client and history from the user's PATH and HOME.
        if std::env::var_os("TRAMA_TEST_ALERT_CHILD").is_none() {
            let tmp = tempfile::tempdir()?;
            let bin = tmp.path().join("codex");
            fs::write(
                &bin,
                "#!/bin/sh\necho \"$@\" >> resumed\nexec /bin/sleep 30\n",
            )?;
            fs::set_permissions(&bin, fs::Permissions::from_mode(0o755))?;
            let status = Command::new(std::env::current_exe()?)
                .args([
                    "--exact",
                    "sessions::alerts::tests::reopen_exact_conversation",
                ])
                .env_clear()
                .env("TRAMA_TEST_ALERT_CHILD", "1")
                .env("HOME", tmp.path())
                .env("PATH", tmp.path())
                .env("XDG_RUNTIME_DIR", tmp.path())
                .status()?;
            assert!(status.success());
            return Ok(());
        }
        let home = PathBuf::from(std::env::var_os("HOME").unwrap());
        let project = home.join("project");
        let folder = home.join("worktree");
        let change = folder.join("openspec/changes/azul");
        fs::create_dir_all(&change)?;
        fs::write(change.join("proposal.md"), "# Azul")?;
        fs::create_dir_all(project.join("openspec/changes/otro"))?;
        let logs = home.join(".codex/sessions");
        fs::create_dir_all(&logs)?;
        let log = logs.join("rollout-azul.jsonl");
        fs::write(
            &log,
            serde_json::json!({"type":"session_meta","payload":{"id":"azul-123","cwd":folder}})
                .to_string(),
        )?;
        let _file = fs::File::open(&log)?;
        assert_eq!(
            super::super::sources::codex_thread(std::process::id(), &folder).as_deref(),
            Some("azul-123")
        );
        let profile = trama_storage::Profile::open(&home.join("data"))?;
        let server = profile.server.clone();
        let name = server.clone();
        let handle = thread::spawn(move || {
            let _ = mux::serve(&name);
        });
        let mut app = Workspace::new(profile, project.clone())?;
        app.profile.transaction(|tx| {
            tx.execute("INSERT INTO branches(name,project,origin,folder) VALUES ('spec/test',?,'changes/azul',?)",[project.to_str(),folder.to_str()])?;
            tx.execute("INSERT INTO agents(name,project,mode,spec,tool) VALUES ('cx-old',?,'develop','branch/spec/test','codex')",[project.to_str()])?;
            tx.execute("INSERT INTO agent_runs VALUES ('cx-old',0,'codex:azul-123')",[])?;
            Ok(())
        })?;
        let mut alerts = Alerts::default();
        alerts.items.push(Alert {
            record: Record {
                project: project.clone(),
                folder: folder.clone(),
                tool: "codex".into(),
                mode: "develop".into(),
                key: "branch/spec/test".into(),
                live: Some("cx-old".into()),
                ..Default::default()
            },
            kind: Event::Turn,
            time: chrono::Local::now(),
            pending: true,
        });
        let other = Launch {
            folder: &folder,
            tool: "codex",
            mode: "develop",
            key: "branch/spec/test",
            message: String::new(),
            images: &[],
            resume: None,
        }
        .start(&mut app.profile, &project, false)?;
        let (i, shell) = alerts.open(0, &mut app)?;
        assert_ne!(other.name, shell.name);
        assert_eq!(app.tabs[i].borrow().worktree(), Some(folder.as_path()));
        assert_eq!(alerts.pending_count(), 0);
        let deadline = Instant::now() + Duration::from_secs(3);
        while !fs::read_to_string(folder.join("resumed"))
            .is_ok_and(|s| s.lines().any(|line| line.ends_with("azul-123")))
            && Instant::now() < deadline
        {
            thread::sleep(Duration::from_millis(10));
        }
        assert!(
            fs::read_to_string(folder.join("resumed"))?
                .lines()
                .any(|line| line.ends_with("azul-123"))
        );
        app.tabs[i]
            .borrow_mut()
            .catalog
            .search(trama_core::catalog::Filter::Specs, "nada".into());
        assert_eq!(alerts.open(0, &mut app)?.1.name, shell.name);
        assert_eq!(app.tabs.len(), 1);
        assert_eq!(app.tabs[i].borrow().worktree(), Some(folder.as_path()));
        app.tabs.clear();
        assert_eq!(alerts.open(0, &mut app)?.1.name, shell.name);
        let archive = folder.join("openspec/changes/archive/2026-12-01-azul");
        fs::create_dir_all(archive.parent().unwrap())?;
        fs::rename(&change, &archive)?;
        assert_eq!(alerts.open(0, &mut app)?.1.name, shell.name);
        assert_eq!(
            app.tabs[i].borrow().catalog.current().unwrap().kind,
            trama_core::catalog::Kind::Archive
        );
        fs::remove_dir_all(&archive)?;
        assert!(alerts.open(0, &mut app).is_err());
        assert_eq!(app.tabs.len(), 1);
        mux::kill_server(&server)?;
        handle.join().unwrap();
        fs::create_dir_all(&change)?;
        fs::write(change.join("proposal.md"), "# Azul")?;
        fs::remove_file(log)?;
        assert!(alerts.open(0, &mut app).is_err());
        Ok(())
    }

    #[cfg(feature = "gpui")]
    #[test]
    fn icons_follow_sessions_and_project_keys() -> Result<()> {
        let temp = tempfile::tempdir()?;
        let root = temp.path().join("repo");
        let key = root.join("openspec/changes/azul");
        std::fs::create_dir_all(&key)?;
        std::fs::write(key.join("proposal.md"), "# Azul")?;
        let profile = trama_storage::Profile::open(&temp.path().join("profile"))?;
        let mut app = Workspace::new(profile, root.clone())?;
        let i = app.open(root.clone())?;
        let mut project = app.tabs[i].borrow_mut();
        project.graph.links.insert(
            key,
            crate::workspace::graph::Link {
                name: "spec/123".into(),
                ..Default::default()
            },
        );
        let mut alerts = Alerts::default();
        for (session, tool, spec) in [
            ("a", "pi", "changes/azul"),
            ("b", "pi", "branch/spec/123"),
            ("c", "codex", "branch/spec/123"),
            ("d", "claude", "changes/otra"),
            ("e", "agy", ""),
        ] {
            alerts.live.push(Record {
                tool: tool.into(),
                key: spec.into(),
                live: Some(session.into()),
                project: root.clone(),
                ..Default::default()
            });
        }
        alerts.live.push(Record {
            project: temp.path().join("other"),
            key: "changes/azul".into(),
            tool: "opencode".into(),
            ..Default::default()
        });
        let entry = project.catalog.current().unwrap();
        assert_eq!(alerts.tools_for(&project, Some(entry)), ["pi", "codex"]);
        assert_eq!(
            alerts.tools_for(&project, None),
            ["pi", "codex", "claude", "agy"]
        );
        assert_eq!(alerts.session_tool("b"), Some("pi"));
        assert_eq!(alerts.session_tool("terminal"), None);
        alerts.live.clear();
        assert!(alerts.tools_for(&project, Some(entry)).is_empty());
        Ok(())
    }

    #[test]
    fn transitions() {
        let mut t = Track::default();
        assert_eq!(t.update(State::Working, false), None);
        assert_eq!(t.update(State::Idle, false), None);
        assert_eq!(t.update(State::Working, false), None);
        assert_eq!(t.update(State::Idle, false), None);
        assert_eq!(t.update(State::Idle, false), Some(Event::Turn));
        assert_eq!(t.update(State::Waiting, false), Some(Event::Question));
        assert_eq!(t.update(State::Waiting, false), None);
        assert_eq!(t.update(State::Idle, true), Some(Event::Archive));
        assert_eq!(t.update(State::Idle, true), None);
    }
}

#[test]
fn previous_archive_is_ignored_and_active_change_wins() {
    let folder = tempfile::tempdir().unwrap();
    let changes = folder.path().join("openspec/changes");
    for name in ["archive/2026-01-01-one", "one"] {
        std::fs::create_dir_all(changes.join(name)).unwrap()
    }
    let before = serde_json::to_string(&archives(folder.path())).unwrap();
    assert!(archived(folder.path(), "changes/one", &before).is_none());
    std::fs::create_dir_all(changes.join("archive/2026-01-02-one")).unwrap();
    assert!(archived(folder.path(), "changes/one", &before).is_none());
    std::fs::remove_dir(changes.join("one")).unwrap();
    assert_eq!(
        archived(folder.path(), "changes/one", &before).as_deref(),
        Some("one")
    );
    assert!(archived(folder.path(), "changes/two", &before).is_none());
}
