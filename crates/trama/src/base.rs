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
#[derive(Clone, Copy, PartialEq)]
enum Operation {
    Check,
    Download,
    Sync,
}

fn transfer(
    root: &Path,
    b: &Target,
    distance: (String, usize, usize),
    op: Operation,
    en: bool,
) -> Result<String> {
    let (tip, ahead, behind) = distance;
    let unpublished = tip.is_empty();
    if unpublished && op != Operation::Sync {
        return Ok(if en { "↑ New" } else { "↑ Nueva" }.into());
    }
    if op == Operation::Check {
        return Ok(if ahead == 0 && behind == 0 {
            "✓".into()
        } else {
            format!("↑{ahead} ↓{behind}")
        });
    }
    if ahead > 0 && behind > 0 {
        return Err(if en {
            "Divergent histories"
        } else {
            "Historiales divergentes"
        }
        .into());
    }
    if behind > 0 {
        advance(root, b, &tip, en)?;
        return Ok("✓".into());
    }
    if (unpublished || ahead > 0) && op == Operation::Sync {
        if !b.reference.starts_with("refs/heads/") {
            return Err("Git · remote ref".into());
        }
        crate::publication::destination(root, &b.remote)?;
        run(
            root,
            &[
                "push",
                "--no-follow-tags",
                "--recurse-submodules=no",
                "--",
                &b.remote,
                &format!("{}:{}", b.oid, b.source),
            ],
        )?;
        return Ok("✓".into());
    }
    Ok(format!("↑{ahead} ↓{behind}"))
}

fn distance(root: &Path, b: &Target) -> Result<(String, usize, usize)> {
    match fetch_distance(root, b) {
        Ok(d) => Ok(d),
        Err(_)
            if b.reference.starts_with("refs/heads/")
                && run(root, &["ls-remote", "--refs", "--", &b.remote, &b.source])
                    .is_ok_and(|s| s.is_empty()) =>
        {
            // A new branch has no upstream tip yet.
            Ok((String::new(), 0, 0))
        }
        Err(e) => Err(e),
    }
}

fn sync(
    root: &Path,
    chosen: &str,
    op: Operation,
    en: bool,
    db: &Path,
    expected: &str,
) -> Result<String> {
    if !inside(root) || optional(root, &["remote"]).is_empty() {
        return Ok(String::new());
    }
    let b = resolve(root, chosen)?;
    if op == Operation::Sync && b.reference != expected {
        return Err("Git · HEAD".into());
    }
    let counts = distance(root, &b)?;
    let conn = Connection::open_with_flags(db, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)?;
    if selected(&conn, root)? != chosen || resolve(root, chosen)? != b {
        return Err("Git · base".into());
    }
    transfer(root, &b, counts, op, en)
}
#[derive(Default)]
pub struct Monitor {
    selection: String,
    pub status: String,
    head: String,
    job: Option<JoinHandle<(String, String)>>,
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
    pub fn branch_name(&self) -> &str {
        if self.selection.is_empty() {
            if self.head.is_empty() {
                "HEAD"
            } else {
                git::short(&self.head)
            }
        } else {
            git::short(&self.selection)
        }
    }
    pub fn label(&self) -> String {
        format!("{} {}", self.branch_name(), self.status)
    }
    pub fn poll(&mut self, path: &Path, db: &Path, en: bool, apply: bool) -> bool {
        self.poll_with_result(
            path,
            db,
            en,
            if apply {
                Operation::Download
            } else {
                Operation::Check
            },
            None,
        )
    }
    #[cfg(feature = "gpui")]
    pub fn synchronize(&mut self, path: &Path, db: &Path, en: bool) {
        if self.job.is_none() {
            self.poll_with_result(path, db, en, Operation::Sync, None);
        }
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
            && self.poll_with_result(root, db, en, Operation::Download, Some(tx))
    }
    fn poll_with_result(
        &mut self,
        path: &Path,
        db: &Path,
        en: bool,
        op: Operation,
        tx: Option<std::sync::mpsc::Sender<bool>>,
    ) -> bool {
        let apply = op != Operation::Check;
        if self.applying && apply {
            return false;
        }
        let mut changed = false;
        if self.job.as_ref().is_some_and(|t| t.is_finished()) {
            (self.status, self.head) = self
                .job
                .take()
                .unwrap()
                .join()
                .unwrap_or_else(|_| ("Git".into(), String::new()));
            self.applying = false;
            changed = true
        }
        if apply || (self.job.is_none() && self.due.is_none_or(|t| t <= Instant::now())) {
            self.due = Some(Instant::now() + Duration::from_secs(60));
            if !path.join(".git").exists() {
                return changed;
            }
            let (path, db, chosen) = (path.to_owned(), db.to_owned(), self.selection.clone());
            let expected = if chosen.is_empty() {
                self.head.clone()
            } else {
                chosen.clone()
            };
            self.applying = apply;
            self.job = std::thread::Builder::new()
                .spawn(move || {
                    let head = git::current(&path).unwrap_or_default();
                    let outcome = sync(&path, &chosen, op, en, &db, &expected);
                    if let Some(tx) = tx {
                        let _ = tx.send(outcome.as_ref().is_ok_and(|s| !s.is_empty()));
                    }
                    (outcome.unwrap_or_else(|e| format!("⚠ {e}")), head)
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
pub fn sync_spec(
    ctx: &crate::differences::Context,
    en: bool,
    apply: bool,
) -> Result<(String, bool)> {
    let tree = ctx.tree.as_path();
    let branch = &ctx.branch;
    let reference = format!("refs/heads/{branch}");
    let target = || -> Result<Target> {
        if git::current(tree).as_ref() != Some(&reference) || tree.canonicalize()? != tree {
            return Err("Git · HEAD".into());
        }
        resolve_target(tree, &reference, true)
    };
    let b = target()?;
    let counts = distance(tree, &b)?;
    if target()? != b {
        return Err("Git · HEAD".into());
    }
    let dirty = run(
        tree,
        &["status", "--porcelain=v1", "--no-renames", "-z", "-uall"],
    )?
    .split_terminator('\0')
    .filter_map(|row| row.get(3..))
    .any(|path| ctx.include(Path::new(path)));
    let review = dirty && counts.2 == 0;
    let op = if apply && !review {
        Operation::Sync
    } else {
        Operation::Check
    };
    let mut status = transfer(tree, &b, counts, op, en)?;
    if dirty {
        status.push_str(" *");
    }
    Ok((status, review))
}

#[cfg(all(test, feature = "gpui"))]
mod sync_tests {
    use super::*;
    use std::fs;

    #[test]
    fn sync_project_and_spec_without_forcing_or_staging() -> Result<()> {
        let temp = tempfile::tempdir()?;
        let root = temp.path();
        let app = root.join("app");
        let remote = root.join("remote.git");
        let db = root.join("test.db");
        let conn = Connection::open(&db)?;
        conn.execute_batch(
            "CREATE TABLE project_bases(project,ref);
            CREATE TABLE branches(name,tree,base,generated,seed,project,folder);",
        )?;
        run(root, &["init", "--bare", "-b", "main", "remote.git"])?;
        run(root, &["init", "-b", "main", "app"])?;
        let git = |args: &[&str]| run(&app, args);
        git(&["config", "user.name", "Test"])?;
        git(&["config", "user.email", "test@example.org"])?;
        git(&["config", "commit.gpgsign", "false"])?;
        git(&["remote", "add", "origin", remote.to_str().unwrap()])?;
        let commit = |msg: &str| git(&["commit", "--allow-empty", "-m", msg]);
        commit("base")?;
        git(&["push", "origin", "main"])?;
        commit("local")?;
        let base = |op| sync(&app, "", op, true, &db, "refs/heads/main");
        assert_eq!(base(Operation::Check)?, "↑1 ↓0");
        assert_eq!(base(Operation::Download)?, "↑1 ↓0");
        assert_eq!(base(Operation::Sync)?, "✓");
        assert_eq!(base(Operation::Check)?, "✓");
        git(&["reset", "--hard", "HEAD~1"])?;
        fs::write(app.join("local"), "keep")?;
        assert!(base(Operation::Sync).is_err());
        fs::remove_file(app.join("local"))?;
        assert_eq!(base(Operation::Sync)?, "✓");
        let main = git(&["rev-parse", "HEAD"])?;
        git(&["switch", "-c", "spec/test"])?;
        assert!(base(Operation::Sync).is_err());
        conn.execute(
            "INSERT INTO branches VALUES('spec/test',?1,?2,'[]','[]',?1,?1)",
            params![app.to_str(), main],
        )?;
        let ctx = crate::differences::Context::from_paths(&app, &db, Some(&app))?;
        let spec = |apply| sync_spec(&ctx, true, apply);
        commit("new")?;
        assert!(spec(false)?.0.starts_with('↑'));
        assert!(run(&remote, &["rev-parse", "spec/test"]).is_err());
        assert_eq!(spec(true)?.0, "✓");
        fs::write(app.join("local"), "keep")?;
        assert!(spec(true)?.1);
        assert_eq!(git(&["status", "--porcelain"])?, "?? local");
        fs::remove_file(app.join("local"))?;
        commit("next")?;
        assert_eq!(spec(false)?.0, "↑1 ↓0");
        assert_eq!(spec(true)?.0, "✓");
        git(&["reset", "--hard", "HEAD~1"])?;
        assert_eq!(spec(false)?.0, "↑0 ↓1");
        assert_eq!(spec(true)?.0, "✓");
        git(&["reset", "--hard", "HEAD~1"])?;
        commit("divergent")?;
        assert_eq!(spec(false)?.0, "↑1 ↓1");
        assert!(spec(true).is_err());
        assert_eq!(run(&remote, &["rev-parse", "main"])?, main);
        assert_eq!(spec(false)?.0, "↑1 ↓1");
        Ok(())
    }
}
