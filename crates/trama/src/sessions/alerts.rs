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
    let live = tmux(&server)
        .args(["list-sessions", "-F", "#{session_name}"])
        .output()?;
    let names = String::from_utf8_lossy(&live.stdout);
    let mut q=db.prepare("SELECT a.name,a.tool,a.mode,a.project,a.spec,coalesce(o.folder,a.project),d.spec,d.prior FROM agents a LEFT JOIN agent_origins o USING(name) LEFT JOIN developments d USING(name) WHERE a.mode!='shell' AND d.finished IS NULL ORDER BY a.rowid")?;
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
        let active = names.lines().any(|s| s == n)
            && crate::clients::alive(&db, &server, &n).unwrap_or(false);
        if !active && !finished {
            continue;
        }
        let state = if active {
            let out = tmux(&server)
                .args(["capture-pane", "-p", "-t", &format!("={n}:")])
                .output()?;
            if !out.status.success() && !finished {
                continue;
            }
            crate::status::pane(&String::from_utf8_lossy(&out.stdout))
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
    fn session(&self) -> &str {
        self.record.live.as_deref().unwrap_or("")
    }
}
#[derive(Default)]
pub struct Alerts {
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
    pub fn open(
        &mut self,
        id: usize,
        app: &mut Workspace,
        read: bool,
    ) -> Result<(usize, Option<Shell>)> {
        let item = self.items.get(id).ok_or("Alert")?;
        let r = &item.record;
        let server = app.profile.server.clone();
        let live = app
            .profile
            .transaction(|tx| crate::clients::alive(tx, &server, item.session()))?;
        let dest = if (read || !live)
            && let Some(i) = r.context(app)?
        {
            (i, None)
        } else if live {
            let (i, shell) = r.open(app)?;
            (i, Some(shell))
        } else {
            return Err(app
                .tr("Destino no disponible", "Destination unavailable")
                .into());
        };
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
