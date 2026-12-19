use super::*;
use rusqlite::{Connection, OpenFlags};
use std::collections::HashSet;
#[derive(Clone, Default, PartialEq)]
pub struct Record {
    pub(crate) tool: String,
    pub(crate) id: String,
    pub(super) title: String,
    pub(super) folder: PathBuf,
    pub(super) file: Option<PathBuf>,
    pub(super) time: i64,
    pub(crate) live: Option<String>,
    pub(super) project: PathBuf,
    pub(super) key: String,
    pub(super) mode: String,
}
pub(super) fn identifier(id: &str) -> bool {
    id.len() <= 151
        && id.as_bytes().first().is_some_and(u8::is_ascii_alphanumeric)
        && id
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-'))
}
impl Record {
    pub(super) fn saved(
        tool: &str,
        id: &str,
        folder: &str,
        title: &str,
        time: f64,
    ) -> Option<Self> {
        if !identifier(id)
            || !Path::new(folder).is_absolute()
            || folder.chars().any(char::is_control)
            || !time.is_finite()
            || !(0.0..1e14).contains(&time)
        {
            return None;
        }
        let time = if time > 1e11 { time / 1000. } else { time };
        Some(Self {
            tool: tool.into(),
            id: id.into(),
            folder: folder.into(),
            title: title
                .chars()
                .filter(|c| !c.is_control())
                .take(120)
                .collect(),
            time: time as i64,
            ..Default::default()
        })
    }
    pub fn label(&self) -> String {
        format!(
            "{}{}  {}  ·  {}",
            if self.live.is_some() { "● " } else { "" },
            if self.tool == "shell" {
                "Terminal"
            } else {
                name(&self.tool)
            },
            if self.title.is_empty() {
                &self.id
            } else {
                &self.title
            },
            crate::folders::name(&self.folder)
        )
    }
    pub(super) fn context(&self, app: &mut Workspace) -> Result<Option<usize>> {
        if self.project.canonicalize().ok().as_ref() != Some(&self.project)
            || self.folder.canonicalize().ok().as_ref() != Some(&self.folder)
        {
            return Ok(None);
        }
        if self.mode == "shell" && self.project == self.folder {
            return Ok(Some(app.open(self.project.clone())?));
        }
        if self.key.is_empty() {
            return Ok(None);
        }
        let key = if self.key.starts_with("branch/") {
            let Some(branch) = app.profile.transaction(|tx| {
                Ok(crate::branches::list(tx, &self.project)?
                    .into_iter()
                    .find(|b| b.key() == Path::new(&self.key) && b.root == self.folder))
            })?
            else {
                return Ok(None);
            };
            match branch.assigned()? {
                Some(entry) => self.project.join(entry.key.strip_prefix(&self.folder)?),
                None if branch.origin.is_empty() && self.mode == "create" => {
                    self.project.join("openspec").join(branch.key())
                }
                None => return Ok(None),
            }
        } else if self.folder == self.project
            && (self.key.starts_with("changes/") || self.key.starts_with("specs/"))
        {
            let key = self.project.join("openspec").join(&self.key);
            let entries = trama_core::catalog::scan(&self.project)?;
            if entries.iter().any(|e| e.key == key) {
                key
            } else {
                let mut archived = entries.into_iter().filter(|e| {
                    e.kind == trama_core::catalog::Kind::Archive
                        && self.key.strip_prefix("changes/") == Some(e.title.as_str())
                });
                let Some(entry) = archived.next() else {
                    return Ok(None);
                };
                if archived.next().is_some() {
                    return Ok(None);
                }
                entry.key
            }
        } else {
            return Ok(None);
        };
        let i = app.open(self.project.clone())?;
        let mut p = app.tabs[i].borrow_mut();
        p.reload();
        if self.folder != self.project && p.branches.get(&key) != Some(&self.folder) {
            return Ok(None);
        }
        p.catalog
            .search(trama_core::catalog::Filter::All, String::new());
        let Some(pos) = p.catalog.position(&key) else {
            return Ok(None);
        };
        p.catalog.select(pos);
        Ok(Some(i))
    }
    pub(super) fn resume_in(
        &self,
        profile: &mut trama_storage::Profile,
        en: bool,
        folder: &Path,
        context: Option<(&Path, &str, &str)>,
        kind: crate::clients::LaunchKind,
    ) -> Result<Shell> {
        let (project, key, mode) = context.unwrap_or((folder, "", "resume"));
        let argument = if self.tool == "pi" {
            let path = self
                .file
                .as_ref()
                .filter(|f| super::sources::verify(f, &self.id, &self.folder))
                .ok_or("Pi · session")?;
            path.to_str().ok_or("Pi")?
        } else {
            &self.id
        };
        let shell = Launch {
            folder,
            tool: &self.tool,
            mode,
            key,
            message: String::new(),
            images: &[],
            resume: Some(argument),
        }
        .launch(profile, project, en, kind)?;
        if self.tool == "pi" {
            profile.transaction(|tx| {
                tx.execute(
                    "UPDATE agent_runs SET native=? WHERE name=? AND native=?",
                    rusqlite::params![
                        format!("pi:{}", self.id),
                        shell.name,
                        format!("pi:{argument}")
                    ],
                )?;
                Ok(())
            })?;
        }
        Ok(shell)
    }
    pub fn open(&self, app: &mut Workspace) -> Result<(usize, Shell)> {
        self.open_session(app, false)
    }
    pub(super) fn open_session(
        &self,
        app: &mut Workspace,
        from_alert: bool,
    ) -> Result<(usize, Shell)> {
        let server = app.profile.server.clone();
        let alive = if let Some(n) = &self.live {
            app.profile
                .transaction(|tx| crate::clients::alive(tx, &server, n))?
        } else {
            false
        };
        if !alive && self.id.is_empty() {
            return Err(app.tr("Sesión finalizada", "Session ended").into());
        }
        let context = self.context(app)?;
        if from_alert && !self.key.is_empty() && context.is_none() {
            return Err(app
                .tr("Especificación no disponible", "Specification unavailable")
                .into());
        }
        let folder = if self.folder.is_dir() && self.folder.canonicalize()? == self.folder {
            self.folder.clone()
        } else {
            installation()?
        };
        let shell = if alive {
            Shell {
                name: self.live.clone().unwrap(),
                server,
                bottom: app
                    .profile
                    .settings()
                    .get("shell_layout")
                    .is_some_and(|s| s == "bottom"),
            }
        } else {
            self.resume_in(
                &mut app.profile,
                app.english,
                &folder,
                context.map(|_| {
                    (
                        self.project.as_path(),
                        self.key.as_str(),
                        self.mode.as_str(),
                    )
                }),
                crate::clients::LaunchKind::Normal,
            )?
        };
        let i = match context {
            Some(i) => i,
            None => app.session_tab(
                shell.clone(),
                &self.tool,
                if alive { &self.mode } else { "resume" },
                &folder,
            ),
        };
        Ok((i, shell))
    }
}
fn load(store: &Path, server: &str) -> Result<Vec<Record>> {
    let mut items = super::sources::collect(store);
    items.sort_by_key(|r| std::cmp::Reverse(r.time));
    let mut seen = HashSet::new();
    items.retain(|r| seen.insert((r.tool.clone(), r.id.clone())));
    let db = Connection::open_with_flags(store.join("trama.db"), OpenFlags::SQLITE_OPEN_READ_ONLY)?;
    let active = mux::list_sessions(server).unwrap_or_default();
    let mut q=db.prepare("SELECT a.name,a.tool,a.mode,a.project,a.spec,coalesce(o.folder,a.project),r.started,r.native FROM agents a LEFT JOIN agent_runs r USING(name) LEFT JOIN agent_origins o USING(name) ORDER BY a.rowid DESC")?;
    let mut rows = q.query([])?;
    while let Some(row) = rows.next()? {
        let get = |i| row.get::<_, String>(i).unwrap_or_default();
        let n = get(0);
        let tool = get(1);
        let mode = get(2);
        let folder = PathBuf::from(get(5));
        let live = active.iter().any(|s| s.name == n && !s.dead)
            && crate::clients::alive(&db, server, &n)?;
        let native = get(7);
        let pos = items
            .iter()
            .position(|r| r.tool == tool && native == format!("{}:{}", tool, r.id));
        let index = if let Some(pos) = pos {
            if items[pos].live.is_some() || (!live && !items[pos].mode.is_empty()) {
                continue;
            }
            if items[pos].folder != folder && !live {
                continue;
            }
            pos
        } else if live {
            items.push(Record {
                tool: tool.clone(),
                title: mode.clone(),
                folder: folder.clone(),
                ..Default::default()
            });
            items.len() - 1
        } else {
            continue;
        };
        let item = &mut items[index];
        item.project = get(3).into();
        item.key = get(4);
        item.mode = mode;
        if live {
            item.live = Some(n);
            item.folder = folder;
            item.time = item
                .time
                .max(row.get::<_, f64>(6).unwrap_or_default() as i64)
        }
    }
    items.sort_by_key(|r| std::cmp::Reverse(r.time));
    Ok(items)
}
pub(super) fn fold(s: &str) -> String {
    s.to_lowercase()
        .chars()
        .map(|c| match c {
            'á' | 'à' | 'ä' => 'a',
            'é' | 'è' | 'ë' => 'e',
            'í' | 'ì' | 'ï' => 'i',
            'ó' | 'ò' | 'ö' => 'o',
            'ú' | 'ù' | 'ü' => 'u',
            'ñ' => 'n',
            _ => c,
        })
        .collect()
}
#[derive(Default)]
pub struct History {
    items: Vec<Record>,
    pub query: String,
    pub index: usize,
    pub(crate) tool: usize,
    pub error: String,
    pending: Option<std::sync::mpsc::Receiver<Vec<Record>>>,
}
impl History {
    #[cfg(feature = "gpui")]
    pub fn ready(&self) -> bool {
        self.pending.is_none()
    }
    pub fn refresh(&mut self, app: &Workspace) {
        let (sender, receiver) = std::sync::mpsc::channel();
        let home = app.profile.home.clone();
        let server = app.profile.server.clone();
        self.pending = Some(receiver);
        std::thread::spawn(move || {
            let _ = sender.send(load(&home, &server).unwrap_or_default());
        });
    }
    pub fn poll(&mut self) -> bool {
        if let Some(rx) = &self.pending
            && let Ok(items) = rx.try_recv()
        {
            self.pending = None;
            self.items = items;
            self.index = 0;
            return true;
        }
        false
    }
    pub fn label(&self, en: bool) -> String {
        self.heading(en, true)
    }
    pub fn heading(&self, en: bool, hints: bool) -> String {
        let tool = if self.tool == 0 {
            if en { "All" } else { "Todos" }
        } else {
            name(crate::clients::TOOLS[self.tool - 1])
        };
        format!(
            "{}{}   ·   {}{tool}    {}",
            if hints { "F3  " } else { "" },
            if en { "Sessions" } else { "Sesiones" },
            if hints { "F4  " } else { "" },
            if self.pending.is_some() { "…" } else { "" }
        )
    }
    pub fn cycle(&mut self) {
        self.tool = (self.tool + 1) % (crate::clients::TOOLS.len() + 1);
        self.index = 0
    }
    pub fn rows(&self) -> Vec<&Record> {
        let q = fold(&self.query);
        self.items
            .iter()
            .filter(|r| self.tool == 0 || r.tool == crate::clients::TOOLS[self.tool - 1])
            .filter(|r| {
                if q.is_empty() {
                    return true;
                }
                let text = fold(&format!(
                    "{} {} {} {}",
                    r.label(),
                    r.folder.display(),
                    r.project.display(),
                    r.id
                ));
                q.split_whitespace().all(|s| text.contains(s))
            })
            .collect()
    }
    #[cfg(feature = "gpui")]
    pub fn home_rows(&self) -> Vec<&Record> {
        let mut rows = self.rows();
        if self.query.trim().is_empty() {
            rows.truncate(6);
        }
        rows
    }
    pub fn step(&mut self, delta: isize) {
        self.index = self
            .index
            .saturating_add_signed(delta)
            .min(self.rows().len().saturating_sub(1))
    }
    pub fn open(&mut self, app: &mut Workspace) -> Option<(usize, Shell)> {
        if self.pending.is_some() {
            return None;
        }
        match self.rows().get(self.index)?.open(app) {
            Ok(pair) => Some(pair),
            Err(e) => {
                self.error = e.to_string();
                None
            }
        }
    }
}

#[test]
#[cfg(feature = "gpui")]
fn home_search_includes_older_records() {
    let mut history = History::default();
    for time in (1..=7).rev() {
        let title = if time == 1 { "Revisión" } else { "Actual" };
        history.items.push(
            Record::saved("agy", &time.to_string(), "/tmp/Lumbre", title, time as f64).unwrap(),
        );
    }
    let times = |h: &History| h.home_rows().iter().map(|r| r.time).collect::<Vec<_>>();
    assert_eq!(times(&history), [7, 6, 5, 4, 3, 2]);
    history.query = "revision LUMBRE".into();
    assert_eq!(times(&history), [1]);
    history.query = "inexistente".into();
    assert!(times(&history).is_empty());
    history.query.clear();
    assert_eq!(times(&history), [7, 6, 5, 4, 3, 2]);
}
