//! Selección y avance de la base sin cambiar la rama activa.
use rusqlite::{Connection, OptionalExtension, params};
use std::{
    path::{Path, PathBuf},
    process::Stdio,
    thread::JoinHandle,
    time::{Duration, Instant},
};
use trama_core::git;
use trama_storage::{Profile, Result};

pub(crate) fn run(root: &Path, args: &[&str]) -> Result<String> {
    let out = git::git(root)
        .args(args)
        .env("GIT_TERMINAL_PROMPT", "0")
        .env(
            "GIT_SSH_COMMAND",
            "ssh -o BatchMode=yes -o ConnectTimeout=10",
        )
        .stdin(Stdio::null())
        .output()?;
    if !out.status.success() {
        let text = String::from_utf8_lossy(&out.stderr);
        return Err(if text.contains("terminal prompts disabled")
            || text.contains("Authentication failed")
        {
            "Git · SSH".to_string()
        } else {
            format!("Git · {}", args[0])
        }
        .into());
    }
    Ok(String::from_utf8(out.stdout)?
        .trim_end_matches('\n')
        .to_owned())
}
fn optional(root: &Path, args: &[&str]) -> String {
    run(root, args).unwrap_or_default()
}
fn inside(root: &Path) -> bool {
    optional(root, &["rev-parse", "--show-toplevel"]) == root.to_string_lossy()
}
fn selected(db: &Connection, root: &Path) -> Result<String> {
    Ok(db
        .query_row(
            "SELECT ref FROM project_bases WHERE project=?",
            [root.to_str()],
            |r| r.get(0),
        )
        .optional()?
        .unwrap_or_default())
}
pub(crate) fn refs(path: &Path) -> Vec<String> {
    let mut list = vec![String::new()];
    list.extend(
        optional(
            path,
            &[
                "for-each-ref",
                "--format=%(refname)%09%(symref)",
                "refs/heads",
                "refs/remotes",
            ],
        )
        .lines()
        .filter_map(|s| s.strip_suffix('\t'))
        .filter(|r| !r.starts_with("refs/heads/spec/"))
        .map(str::to_owned),
    );
    list
}
pub(crate) fn remote(root: &Path) -> Option<String> {
    let names = optional(root, &["remote"]);
    if names.lines().any(|s| s == "origin") {
        Some("origin".into())
    } else if names.lines().count() == 1 && !names.starts_with('-') {
        Some(names)
    } else {
        None
    }
}
#[derive(Clone, PartialEq)]
struct Ssh {
    remote: String,
    url: String,
    enabled: bool,
}
fn ssh(root: &Path) -> Option<Ssh> {
    let remote = remote(root)?;
    let url = run(root, &["remote", "get-url", "--all", &remote]).ok()?;
    if !url.starts_with("https://github.com/")
        || optional(
            root,
            &[
                "config",
                "--bool",
                "--get",
                &format!("remote.{remote}.mirror"),
            ],
        ) == "true"
    {
        return None;
    }
    let ssh = format!(
        "git@github.com:{}.git",
        crate::status::github(url.trim_end_matches('/'))?
    );
    let dst = run(root, &["remote", "get-url", "--push", "--all", &remote]).ok()?;
    let push = optional(
        root,
        &["config", "--get-all", &format!("remote.{remote}.pushurl")],
    );
    let enabled = push == ssh && dst == ssh;
    if enabled || (push.is_empty() && dst == url) {
        Some(Ssh {
            remote,
            url: ssh,
            enabled,
        })
    } else {
        None
    }
}
pub struct Form {
    pub url: String,
    pub name: String,
    pub email: String,
    pub error: String,
    pub options: Vec<String>,
    pub index: usize,
    pub enabled: Option<bool>,
    original: String,
    root: PathBuf,
    ssh: Option<Ssh>,
}
impl Form {
    pub fn new(p: &crate::workspace::Project) -> Result<Self> {
        let root = &p.path;
        if !inside(root) {
            return Err(p
                .tr(
                    "Abre la raíz del repositorio Git",
                    "Open the Git repository root",
                )
                .into());
        }
        let options = refs(root);
        let original = p.base.selection.clone();
        let index = options
            .iter()
            .position(|v| *v == original)
            .unwrap_or_default();
        let ssh = ssh(root);
        Ok(Self {
            url: String::new(),
            name: optional(root, &["config", "--get", "user.name"]),
            email: optional(root, &["config", "--get", "user.email"]),
            error: String::new(),
            options,
            index,
            enabled: ssh.as_ref().map(|s| s.enabled),
            original,
            root: root.clone(),
            ssh,
        })
    }
    pub fn label(&self) -> String {
        let r = &self.options[self.index];
        if r.is_empty() {
            "HEAD".into()
        } else {
            git::short(r).to_owned()
        }
    }
    pub fn save(&self, p: &mut crate::workspace::Project, profile: &mut Profile) -> Result<()> {
        let root = &self.root;
        let email = self.email.trim();
        if self.name.trim().is_empty()
            || self.name.chars().any(char::is_control)
            || email.contains(['<', '>'])
            || email.chars().any(char::is_whitespace)
            || !email
                .split_once('@')
                .is_some_and(|(a, b)| !a.is_empty() && !b.is_empty() && !b.contains('@'))
        {
            return Err(p
                .tr("Revisa el nombre y el correo", "Check the name and email")
                .into());
        }
        if !self.url.is_empty()
            && ((!crate::clone::agent_url(&self.url) && !Path::new(&self.url).is_absolute())
                || !run(root, &["remote"])?.is_empty())
        {
            return Err("Git · remote".into());
        }
        let target = &self.options[self.index];
        if p.path != *root || !inside(root) || !refs(root).contains(target) || p.base.applying {
            return Err("Git · base".into());
        }
        if let Some(s) = &self.ssh
            && self.enabled != Some(s.enabled)
            && !s.enabled
        {
            run(
                root,
                &[
                    "push",
                    "--dry-run",
                    "--no-verify",
                    "--no-follow-tags",
                    "--recurse-submodules=no",
                    "--",
                    &s.url,
                    &format!(
                        "HEAD:refs/heads/spec/trama-access-check-{}",
                        uuid::Uuid::new_v4().simple()
                    ),
                ],
            )
            .map_err(|_| "GitHub · SSH")?;
        }
        profile.transaction(|tx|{
            if selected(tx,root)?!=self.original{return Err("Git · base".into())}
            if let Some(s)=&self.ssh && self.enabled!=Some(s.enabled){
                if ssh(root)!=self.ssh{return Err("Git · remote".into())}
                let key=format!("remote.{}.pushurl",s.remote);
                if s.enabled{run(root,&["config","--local","--fixed-value","--unset",&key,&s.url])?;}
                else{run(root,&["config","--local","--add",&key,&s.url])?;}
            }
            run(root,&["config","--local","user.name",self.name.trim()])?;
            run(root,&["config","--local","user.email",email])?;
            if !self.url.is_empty(){run(root,&["remote","add","origin",&self.url])?;}
            tx.execute("INSERT INTO project_bases(project,ref) VALUES(?,?) ON CONFLICT(project) DO UPDATE SET ref=excluded.ref",params![root.to_str(),target])?;
            Ok(())
        })?;
        p.base = Monitor::new(target.clone());
        p.reload();
        Ok(())
    }
}
#[derive(PartialEq)]
struct Target {
    reference: String,
    oid: String,
    remote: String,
    source: String,
    url: String,
}
fn resolve(root: &Path, chosen: &str) -> Result<Target> {
    resolve_target(root, chosen, false)
}
fn resolve_target(root: &Path, chosen: &str, spec: bool) -> Result<Target> {
    let reference = if chosen.is_empty() {
        run(root, &["symbolic-ref", "-q", "HEAD"])?
    } else {
        chosen.to_owned()
    };
    let oid = run(root, &["show-ref", "--verify", "--hash", "--", &reference])?;
    if !optional(root, &["symbolic-ref", "-q", &reference]).is_empty()
        || reference.starts_with("refs/heads/spec/") != spec
    {
        return Err("Git · base".into());
    }
    let names = run(root, &["remote"])?;
    let (remote, source) = if let Some(name) = reference.strip_prefix("refs/heads/") {
        let r = run(root, &["config", "--get", &format!("branch.{name}.remote")])
            .ok()
            .or_else(|| remote(root))
            .ok_or("Git · remote")?;
        let source = run(
            root,
            &["config", "--get-all", &format!("branch.{name}.merge")],
        )
        .unwrap_or_else(|_| reference.clone());
        (r, source)
    } else {
        let path = reference.strip_prefix("refs/remotes/").ok_or("Git · ref")?;
        let r = names
            .lines()
            .filter(|n| path.starts_with(&format!("{n}/")))
            .max_by_key(|r| r.len())
            .ok_or("Git · remote")?;
        (
            r.to_string(),
            format!("refs/heads/{}", &path[r.len() + 1..]),
        )
    };
    if remote.starts_with('-')
        || !names.lines().any(|s| s == remote)
        || !source.starts_with("refs/heads/")
        || source.starts_with("refs/heads/spec/") != spec
        || (spec && reference != source)
        || run(root, &["check-ref-format", "--normalize", &source])? != source
    {
        return Err("Git · base".into());
    }
    let url = run(root, &["remote", "get-url", &remote])?;
    if url.contains("::")
        || url.starts_with('-')
        || url.contains("://")
            && !["https://", "http://", "ssh://", "git://", "file://"]
                .iter()
                .any(|prefix| url.starts_with(prefix))
    {
        return Err("Git · URL".into());
    }
    Ok(Target {
        reference,
        oid,
        remote,
        source,
        url,
    })
}
fn advance(root: &Path, b: &Target, tip: &str, en: bool) -> Result<()> {
    if git::current(root).as_ref() == Some(&b.reference) {
        let dir = PathBuf::from(run(root, &["rev-parse", "--absolute-git-dir"])?);
        if !run(
            root,
            &[
                "status",
                "--porcelain",
                "--untracked-files=normal",
                "--ignore-submodules=none",
            ],
        )?
        .is_empty()
            || [
                "MERGE_HEAD",
                "CHERRY_PICK_HEAD",
                "REVERT_HEAD",
                "rebase-merge",
                "rebase-apply",
                "sequencer",
            ]
            .iter()
            .any(|f| dir.join(f).exists())
        {
            return Err(if en {
                "Local changes or operation in progress"
            } else {
                "Cambios locales u operación en curso"
            }
            .into());
        }
        if git::current(root).as_ref() != Some(&b.reference)
            || run(root, &["rev-parse", "HEAD"])? != b.oid
        {
            return Err("Git · HEAD".into());
        }
        run(
            root,
            &[
                "-c",
                "submodule.recurse=false",
                "merge",
                "--ff-only",
                "--no-squash",
                "--no-autostash",
                "--no-overwrite-ignore",
                tip,
            ],
        )?;
    } else {
        if b.reference.starts_with("refs/heads/")
            && run(root, &["worktree", "list", "--porcelain", "-z"])?
                .split('\0')
                .any(|r| r.strip_prefix("branch ") == Some(&b.reference))
        {
            return Err(if en {
                "Base in use in another worktree"
            } else {
                "Base ocupada en otra copia"
            }
            .into());
        }
        run(
            root,
            &["update-ref", "--no-deref", &b.reference, tip, &b.oid],
        )?;
    }
    Ok(())
}
fn sync(root: &Path, chosen: &str, apply: bool, en: bool, db: &Path) -> Result<String> {
    if !inside(root) || optional(root, &["remote"]).is_empty() {
        return Ok(String::new());
    }
    let b = resolve(root, chosen)?;
    let (tip, ahead, behind) = fetch_distance(root, &b)?;
    let conn = Connection::open_with_flags(db, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)?;
    if selected(&conn, root)? != chosen || resolve(root, chosen)? != b {
        return Err("Git · base".into());
    }
    if ahead > 0 && behind > 0 {
        return Err(if en {
            "Divergent histories"
        } else {
            "Historiales divergentes"
        }
        .into());
    }
    if apply && behind > 0 {
        advance(root, &b, &tip, en)?;
        return Ok("✓".into());
    }
    Ok(format!("↑{ahead} ↓{behind}"))
}
#[derive(Default)]
pub struct Monitor {
    selection: String,
    pub status: String,
    job: Option<JoinHandle<String>>,
    due: Option<Instant>,
    applying: bool,
}
impl Monitor {
    pub fn new(selection: String) -> Self {
        Self {
            selection,
            ..Default::default()
        }
    }
    pub fn load(root: &Path, db: &Path) -> Result<Self> {
        let conn = Connection::open_with_flags(db, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)?;
        Ok(Self::new(selected(&conn, root)?))
    }
    pub fn label(&self) -> String {
        format!(
            "{} {}",
            if self.selection.is_empty() {
                "HEAD"
            } else {
                git::short(&self.selection)
            },
            self.status
        )
    }
    pub fn poll(&mut self, path: &Path, db: &Path, en: bool, apply: bool) -> bool {
        self.poll_with_result(path, db, en, apply, None)
    }
    pub fn options(
        &mut self,
        root: &Path,
        profile: &mut Profile,
        choose: Option<&str>,
        filter: &str,
    ) -> Result<serde_json::Value> {
        if !inside(root) {
            return Err("Git".into());
        }
        let mut list = refs(root);
        if let Some(target) = choose {
            if self.applying || !list.iter().any(|r| r == target) {
                return Err("Git".into());
            }
            profile.transaction(|tx|{
 if selected(tx,root)?!=self.selection{return Err("Git".into())}
 tx.execute("INSERT INTO project_bases(project,ref) VALUES(?,?) ON CONFLICT(project) DO UPDATE SET ref=excluded.ref",params![root.to_str(),target])?;
 Ok(())
 })?;
            *self = Self::new(target.to_owned());
        }
        let query = filter.to_lowercase();
        list.retain(|r| {
            if r.is_empty() {
                optional(root, &["branch", "--show-current"])
            } else {
                git::short(r).to_owned()
            }
            .to_lowercase()
            .contains(&query)
        });
        Ok(serde_json::json!({"ref":self.selection,"options":list}))
    }
    pub fn update(
        &mut self,
        root: &Path,
        db: &Path,
        en: bool,
        reference: &str,
        tx: std::sync::mpsc::Sender<bool>,
    ) -> bool {
        self.selection == reference
            && self.job.is_none()
            && self.poll_with_result(root, db, en, true, Some(tx))
    }
    fn poll_with_result(
        &mut self,
        path: &Path,
        db: &Path,
        en: bool,
        apply: bool,
        tx: Option<std::sync::mpsc::Sender<bool>>,
    ) -> bool {
        if self.applying && apply {
            return false;
        }
        let mut changed = false;
        if self.job.as_ref().is_some_and(|t| t.is_finished()) {
            self.status = self
                .job
                .take()
                .unwrap()
                .join()
                .unwrap_or_else(|_| "Git".into());
            self.applying = false;
            changed = true
        }
        if apply || (self.job.is_none() && self.due.is_none_or(|t| t <= Instant::now())) {
            self.due = Some(Instant::now() + Duration::from_secs(60));
            if !path.join(".git").exists() {
                return changed;
            }
            let (path, db, chosen) = (path.to_owned(), db.to_owned(), self.selection.clone());
            self.applying = apply;
            self.job = std::thread::Builder::new()
                .spawn(move || {
                    let outcome = sync(&path, &chosen, apply, en, &db);
                    if let Some(tx) = tx {
                        let _ = tx.send(outcome.as_ref().is_ok_and(|s| !s.is_empty()));
                    }
                    outcome.unwrap_or_else(|e| format!("⚠ {e}"))
                })
                .ok();
            if self.job.is_none() {
                self.applying = false;
                self.status = "⚠ Git".into();
                return false;
            }
            self.status = "…".into();
            changed = true
        }
        changed
    }
}

fn fetch_distance(root: &Path, b: &Target) -> Result<(String, usize, usize)> {
    let temp = format!("refs/trama/fetch/{}", uuid::Uuid::new_v4().simple());
    let tip = run(
        root,
        &[
            "fetch",
            "--no-tags",
            "--no-prune",
            "--no-write-fetch-head",
            "--no-recurse-submodules",
            "--refmap=",
            "--",
            &b.remote,
            &format!("{}:{temp}", b.source),
        ],
    )
    .and_then(|_| run(root, &["show-ref", "--verify", "--hash", "--", &temp]));
    let _ = run(root, &["update-ref", "-d", &temp]);
    let tip = tip?;
    let counts = run(
        root,
        &[
            "rev-list",
            "--left-right",
            "--count",
            &format!("{}...{tip}", b.oid),
        ],
    )?;
    let n = counts
        .split_whitespace()
        .map(str::parse::<usize>)
        .collect::<std::result::Result<Vec<_>, _>>()?;
    let [ahead, behind] = n.as_slice() else {
        return Err("Git · rev-list".into());
    };
    Ok((tip, *ahead, *behind))
}

#[cfg(feature = "gpui")]
pub fn update_spec(tree: &Path, branch: &str, en: bool) -> Result<()> {
    let reference = format!("refs/heads/{branch}");
    let target = || -> Result<Target> {
        if git::current(tree).as_ref() != Some(&reference) || tree.canonicalize()? != tree {
            return Err("Git · HEAD".into());
        }
        resolve_target(tree, &reference, true)
    };
    let b = target()?;
    let (tip, ahead, behind) = fetch_distance(tree, &b)?;
    if target()? != b {
        return Err("Git · HEAD".into());
    }
    if behind > 0 {
        if ahead > 0 {
            return Err(if en {
                "Divergent histories"
            } else {
                "Historiales divergentes"
            }
            .into());
        }
        advance(tree, &b, &tip, en)?;
    }
    Ok(())
}
