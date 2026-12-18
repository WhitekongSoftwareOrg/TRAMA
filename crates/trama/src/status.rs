//! Estado observado. Las consultas de publicación nunca hacen fetch, push ni crean PR.
use crate::branches::Branch;
use rusqlite::{Connection, OpenFlags};
use serde_json::Value;
use std::{
    collections::HashMap,
    path::{Path, PathBuf},
    process::{Command, Stdio},
    thread::JoinHandle,
    time::{Duration, Instant},
};
use trama_core::{
    catalog::{AgentState, Group, Publication},
    git,
};
use trama_storage::Result;

pub(crate) fn pane(output: &str) -> AgentState {
    let text = output.to_lowercase();
    for line in text.lines().rev().filter(|l| !l.trim().is_empty()).take(32) {
        if [
            "y/n",
            "s/n",
            "waiting for approval",
            "waiting for input",
            "permission required",
            "permiso requerido",
            "enter to confirm",
            "intro para confirmar",
            "elige una opción",
            "select an option",
            "requiere tu respuesta",
        ]
        .iter()
        .any(|marker| line.contains(marker))
        {
            return AgentState::Waiting;
        }
        if [
            "esc to interrupt",
            "esc to cancel",
            "esc to stop",
            "esc para cancelar",
            "esc para interrumpir",
            "esc interrupt",
            "working…",
            "working...",
            "thinking…",
            "trabajando…",
            "pensando…",
        ]
        .iter()
        .any(|marker| line.contains(marker))
        {
            return AgentState::Working;
        }
    }
    AgentState::Idle
}

pub fn agents(db: &Connection, path: &Path, server: &str) -> Result<HashMap<String, AgentState>> {
    let mut statement = db.prepare("SELECT name,spec FROM agents WHERE project=? AND spec<>''")?;
    let rows = statement.query_map([path.to_str()], |r| {
        Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?))
    })?;
    let mut result = HashMap::new();
    for row in rows {
        let (name, key) = row?;
        if name.is_empty() || name.contains([':', '.']) {
            continue;
        }
        if let Ok(text) = crate::mux::capture(server, &name, None) {
            let status = pane(&text);
            if status != AgentState::Idle && result.get(&key) != Some(&AgentState::Waiting) {
                result.insert(key, status);
            }
        }
    }
    Ok(result)
}

fn api(url: &str, params: &[String]) -> Option<Value> {
    let out = Command::new("timeout")
        .args([
            "8",
            "gh",
            "api",
            "--hostname",
            "github.com",
            "--method",
            "GET",
            url,
        ])
        .args(params)
        .env("GH_PROMPT_DISABLED", "1")
        .stdin(Stdio::null())
        .output()
        .ok()?;
    if !out.status.success() {
        return None;
    }
    serde_json::from_slice(&out.stdout).ok()
}
pub(crate) fn github(url: &str) -> Option<&str> {
    let raw = [
        "https://github.com/",
        "git@github.com:",
        "ssh://git@github.com/",
    ]
    .into_iter()
    .find_map(|prefix| url.strip_prefix(prefix))?;
    let repo = raw.strip_suffix(".git").unwrap_or(raw);
    let (owner, name) = repo.split_once('/')?;
    [owner, name]
        .iter()
        .all(|v| {
            !matches!(*v, "" | "." | "..")
                && v.bytes()
                    .all(|c| c.is_ascii_alphanumeric() || b"-_.".contains(&c))
        })
        .then_some(repo)
}
/// La etiqueta y el gráfico deben observar la misma revisión y los mismos archivos pendientes.
pub(crate) struct LocalState {
    pub head: String,
    pub dirty: bool,
    pub pending: bool,
    pub merged: bool,
}

impl LocalState {
    pub fn read(branch: &Branch, project: &Path, database: &Path) -> Option<Self> {
        let (head, dirty) = git::local_state(&branch.root, &branch.name)?;
        let in_origin = head != branch.base
            && crate::branches::local_base(&branch.source).is_some_and(|name| {
                name != branch.name
                    && git::git(&branch.root)
                        .args([
                            "merge-base",
                            "--is-ancestor",
                            &head,
                            &format!("refs/heads/{name}"),
                        ])
                        .output()
                        .is_ok_and(|out| out.status.success())
            });
        let pending = if dirty && in_origin {
            crate::differences::Context::from_paths(project, database, Some(&branch.root))
                .and_then(|ctx| crate::differences::pending(&ctx.tree, Some(&ctx)))
                .unwrap_or(true)
        } else {
            dirty
        };
        Some(Self {
            head,
            dirty,
            pending,
            merged: in_origin && !pending,
        })
    }
}

type Heads = std::collections::BTreeMap<String, String>;
#[derive(Default, Clone, PartialEq)]
pub struct Remote {
    url: String,
    heads: Heads,
    no_pr: HashMap<String, String>,
    reviews: HashMap<String, Review>,
}
#[derive(Clone, PartialEq)]
struct Review {
    target: Option<String>,
    number: u64,
    conflict: bool,
    merged: Option<(String, String)>,
}
impl Remote {
    fn fetch(path: &Path, db: &Connection, branches: &[Branch]) -> Option<Self> {
        let url = git::origin(path)?;
        if let Some(repo) = github(&url) {
            let mut heads = Heads::new();
            for page in 1..=100 {
                let data = api(
                    &format!("repos/{repo}/branches?per_page=100&page={page}"),
                    &[],
                )?;
                let rows = data.as_array()?;
                for row in rows {
                    heads.insert(
                        row["name"].as_str()?.into(),
                        row["commit"]["sha"].as_str()?.into(),
                    );
                }
                if rows.len() < 100 {
                    break;
                }
                if page == 100 {
                    return None;
                }
            }
            let mut no_pr = HashMap::new();
            let mut reviews = HashMap::new();
            for branch in branches {
                let known=db.query_row(
                    "SELECT EXISTS(SELECT 1 FROM pull_requests WHERE host='github.com' AND repo=?1 AND branch=?2
                     UNION ALL SELECT 1 FROM branch_reviews WHERE host='github.com' AND repo=?1 AND name=?2 AND number>0)",
                     [repo,&branch.name],|r|r.get::<_,bool>(0)).ok()?;
                if !known && !heads.contains_key(&branch.name) {
                    continue;
                }
                let owner = repo.split_once('/')?.0;
                let params = [
                    "-f".into(),
                    format!("head={owner}:{}", branch.name),
                    "-f".into(),
                    "state=all".into(),
                    "-f".into(),
                    "per_page=1".into(),
                ];
                let Some(data) = api(&format!("repos/{repo}/pulls"), &params) else {
                    continue;
                };
                let Some(rows) = data.as_array() else {
                    continue;
                };
                if rows.is_empty()
                    && !known
                    && let Some(head) = heads.get(&branch.name)
                {
                    no_pr.insert(branch.name.clone(), head.clone());
                }
                if let Some(row) = rows.first()
                    && let Some(number) = row["number"].as_u64()
                    && row["head"]["ref"] == branch.name
                    && row["head"]["repo"]["full_name"]
                        .as_str()
                        .is_some_and(|s| s.eq_ignore_ascii_case(repo))
                {
                    let merged = if row["merged_at"].is_string() {
                        row["head"]["sha"]
                            .as_str()
                            .zip(row["merge_commit_sha"].as_str())
                            .map(|(h, m)| (h.into(), m.into()))
                    } else {
                        None
                    };
                    let conflict = row["state"] == "open"
                        && api(&format!("repos/{repo}/pulls/{number}"), &[]).is_some_and(|pr| {
                            pr["head"]["sha"] == row["head"]["sha"] && pr["mergeable"] == false
                        });
                    reviews.insert(
                        branch.name.clone(),
                        Review {
                            target: row["base"]["ref"].as_str().map(str::to_string),
                            number,
                            conflict,
                            merged,
                        },
                    );
                }
            }
            Some(Self {
                url,
                heads,
                no_pr,
                reviews,
            })
        } else {
            let folder = Path::new(url.strip_prefix("file://").unwrap_or(&url));
            if !folder.is_absolute() || !folder.is_dir() {
                return None;
            }
            let heads = git::local_heads(folder)?;
            Some(Self {
                url,
                heads,
                no_pr: HashMap::new(),
                reviews: HashMap::new(),
            })
        }
    }

    pub fn merged(&self, branch: &Branch, head: &str, target: &str) -> bool {
        self.reviews
            .get(&branch.name)
            .and_then(|review| review.merged.as_ref())
            .is_some_and(|(submitted, merge)| {
                submitted == head
                    && git::origin(&branch.root).as_ref() == Some(&self.url)
                    && git::ancestor(&branch.root, merge, target) == Some(true)
            })
    }
    pub fn describe(
        &self,
        branch: &Branch,
        base: &str,
        entry: &mut trama_core::catalog::Entry,
        local: Option<&LocalState>,
    ) {
        let info = entry.git.insert(trama_core::catalog::GitInfo {
            name: branch.name.clone(),
            source: branch.source.clone(),
            target: self
                .reviews
                .get(&branch.name)
                .and_then(|r| r.target.clone())
                .unwrap_or_else(|| {
                    crate::branches::local_base(&branch.source)
                        .unwrap_or(base)
                        .to_owned()
                }),
            synced: false,
            integrated: None,
            local_merged: false,
            review: None,
        });
        let Some(local) = local else { return };
        let head = &local.head;
        info.local_merged = local.merged;
        if local.pending {
            entry.publication = Publication::Push;
            info.integrated = Some(false)
        }
        if self.url.is_empty() || git::origin(&branch.root).as_ref() != Some(&self.url) {
            return;
        }
        info.review = self
            .reviews
            .get(&branch.name)
            .map(|r| (r.number, r.conflict));
        if local.pending {
            return;
        }
        info.synced = self.heads.get(&branch.name) == Some(head);
        let base = info.target.strip_prefix("origin/").unwrap_or(&info.target);
        info.integrated = self.heads.get(base).and_then(|target| {
            if self.merged(branch, head, target) {
                Some(true)
            } else {
                git::ancestor(&branch.root, head, target)
            }
        });
        if head == &branch.base
            || git::ancestor(&branch.root, &branch.base, head) != Some(true)
            || info.integrated == Some(true)
        {
            return;
        }
        entry.publication = match self.heads.get(&branch.name) {
            None => Publication::Push,
            Some(remote)
                if remote == head
                    && info.integrated == Some(false)
                    && self.no_pr.get(&branch.name) == Some(head) =>
            {
                Publication::Pr
            }
            Some(remote) if git::ancestor(&branch.root, head, remote) == Some(false) => {
                Publication::Push
            }
            _ => Publication::Unknown,
        }
    }
}

#[derive(Default)]
pub struct Monitor {
    pub tree_visible: bool,
    pub remote: Remote,
    worker: Option<JoinHandle<Option<Remote>>>,
    due: Option<Instant>,
}
impl Monitor {
    pub fn poll(&mut self, group: Group, path: &Path, database: &Path) -> bool {
        if self.worker.as_ref().is_some_and(|w| w.is_finished()) {
            let remote = self
                .worker
                .take()
                .unwrap()
                .join()
                .ok()
                .flatten()
                .unwrap_or_default();
            if remote != self.remote {
                self.remote = remote;
                return true;
            }
        }
        if (std::mem::take(&mut self.tree_visible) || matches!(group, Group::Push | Group::Pr))
            && self.worker.is_none()
            && self.due.is_none_or(|t| t <= Instant::now())
        {
            self.due = Some(Instant::now() + Duration::from_secs(45));
            let (root, db): (PathBuf, PathBuf) = (path.into(), database.into());
            self.worker = std::thread::Builder::new()
                .spawn(move || {
                    let db =
                        Connection::open_with_flags(db, OpenFlags::SQLITE_OPEN_READ_ONLY).ok()?;
                    let rows = crate::branches::list(&db, &root).ok()?;
                    if rows.is_empty() {
                        return None;
                    }
                    Remote::fetch(&root, &db, &rows)
                })
                .ok()
        }
        false
    }
}

#[test]
fn turn_and_repository_identity() {
    assert_eq!(pane("Earlier y/n\nEsc to interrupt"), AgentState::Working);
    assert_eq!(pane("Working…\nPermiso requerido"), AgentState::Waiting);
    assert_eq!(pane("ok"), AgentState::Idle);
    assert_eq!(github("git@github.com:org/prueba.git"), Some("org/prueba"));
    assert_eq!(github("https://github.com.evil/org/project"), None);
    assert_eq!(github("https://github.com/a/b/../c"), None);
}

#[cfg(test)]
impl Remote {
    pub(crate) fn confirmed(url: String, name: String, head: String, merge: String) -> Self {
        Self {
            url,
            heads: [(name.clone(), head.clone()), ("main".into(), merge.clone())].into(),
            reviews: [(
                name,
                Review {
                    target: Some("main".into()),
                    number: 1,
                    conflict: false,
                    merged: Some((head, merge)),
                },
            )]
            .into(),
            ..Default::default()
        }
    }
}
