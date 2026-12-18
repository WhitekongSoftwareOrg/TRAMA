//! Inspección local. Git usa rutas literales y no actualiza el índice.
use crate::workspace::Project;
use rusqlite::{Connection, OpenFlags};
use std::{
    collections::BTreeMap,
    fs,
    os::unix::fs::MetadataExt,
    path::{Path, PathBuf},
};
use trama_core::git;
use trama_storage::Result;
fn read(root: &Path, args: &[&str]) -> Result<String> {
    let out = git::git(root)
        .arg("--literal-pathspecs")
        .args(args)
        .output()?;
    if !out.status.success() {
        return Err(format!("Git · {}", args[0]).into());
    }
    Ok(String::from_utf8_lossy(&out.stdout)
        .trim_end_matches('\n')
        .to_string())
}
fn visible(file: &Path) -> bool {
    file.components()
        .all(|c| matches!(c, std::path::Component::Normal(_)))
        && file.iter().all(|part| {
            let p = part.to_string_lossy();
            !matches!(
                p.as_ref(),
                ".git" | ".ssh" | ".aws" | ".gnupg" | ".env" | ".netrc" | "id_rsa" | "id_ed25519"
            ) && !p.starts_with(".env.")
                && ![".key", ".pem", ".p12"].iter().any(|ext| p.ends_with(ext))
        })
}
#[derive(Clone, PartialEq)]
pub(crate) struct Context {
    pub tree: PathBuf,
    pub branch: String,
    base: String,
    generated: Vec<PathBuf>,
    seed: Vec<(PathBuf, Vec<i64>)>,
}
impl Context {
    pub fn load(p: &Project) -> Result<Self> {
        Self::from_paths(&p.path, &p.database, p.worktree())
    }
    pub fn from_paths(project: &Path, database: &Path, worktree: Option<&Path>) -> Result<Self> {
        let root = worktree.unwrap_or(project);
        let tree = PathBuf::from(read(root, &["rev-parse", "--show-toplevel"])?);
        if !root.starts_with(&tree) || tree.canonicalize()? != tree {
            return Err("Git · path".into());
        }
        let mut c = Self {
            tree,
            branch: String::new(),
            base: String::new(),
            generated: vec![],
            seed: vec![],
        };
        if worktree.is_some() {
            let db = Connection::open_with_flags(database, OpenFlags::SQLITE_OPEN_READ_ONLY)?;
            let (name,tree,base,generated,seed):(String,String,String,String,String)=db.query_row("SELECT name,tree,coalesce(base,''),coalesce(generated,'[]'),coalesce(seed,'[]') FROM branches WHERE project=? AND folder=?",rusqlite::params![project.to_str(),root.to_str()],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?,r.get(4)?)))?;
            if c.tree != Path::new(&tree)
                || !name.starts_with("spec/")
                || read(root, &["branch", "--show-current"])? != name
            {
                return Err("Git · branch".into());
            }
            c.base = if base.is_empty() {
                read(root, &["reflog", "show", "--format=%H", &name])?
                    .lines()
                    .last()
                    .unwrap_or_default()
                    .into()
            } else {
                base
            };
            c.branch = name;
            c.generated = serde_json::from_str(&generated)?;
            c.seed = serde_json::from_str(&seed)?;
        }
        Ok(c)
    }
    pub fn include(&self, file: &Path) -> bool {
        if !visible(file) || self.generated.iter().any(|v| v == file) {
            return false;
        }
        let Some((_, stamp)) = self.seed.iter().find(|(path, _)| path == file) else {
            return true;
        };
        let Ok(m) = self.tree.join(file).symlink_metadata() else {
            return true;
        };
        stamp
            != &[
                m.ino() as i64,
                i64::from(m.mode()),
                m.size() as i64,
                m.mtime() * 1000000000 + m.mtime_nsec(),
                m.ctime() * 1000000000 + m.ctime_nsec(),
            ]
    }
}
pub struct View {
    ctx: Context,
    pub pending: bool,
    pub files: Vec<(String, String)>,
    pub index: usize,
    pub patch: String,
    pub scroll: u16,
    revision: String,
    pub en: bool,
}
impl View {
    pub fn open(p: &Project) -> Result<Self> {
        let ctx = Context::load(p)?;
        let mut view = Self {
            pending: ctx.branch.is_empty(),
            ctx,
            files: vec![],
            index: 0,
            patch: String::new(),
            scroll: 0,
            revision: String::new(),
            en: p.english,
        };
        view.refresh()?;
        Ok(view)
    }
    pub fn select(&mut self, pending: bool, file: Option<&str>) -> Result<()> {
        if !pending && self.standalone() {
            return Err("scope".into());
        }
        if self.pending != pending {
            self.pending = pending;
            self.refresh()?
        }
        if let Some(path) = file {
            self.index = self
                .files
                .iter()
                .position(|(f, _)| f == path)
                .ok_or("file")?;
            self.load_patch()?;
        }
        Ok(())
    }
    #[cfg(feature = "gpui")]
    pub fn reveal_selection(&self, project: &mut Project) {
        let Some((path, _)) = self.files.get(self.index) else {
            return;
        };
        let root = project.editor_root().to_owned();
        let file = self.ctx.tree.join(path);
        if !project.files.reveal(&root, &file) && project.files.error.is_empty() {
            project.files.error = project
                .tr(
                    "Archivo fuera del árbol o eliminado",
                    "File outside the tree or deleted",
                )
                .into();
        }
    }

    pub fn standalone(&self) -> bool {
        self.ctx.branch.is_empty()
    }
    pub fn caption(&self) -> String {
        if self.standalone() {
            if self.en {
                "Entire project · may include multiple changes"
            } else {
                "Proyecto entero · puede incluir varios cambios"
            }
            .into()
        } else {
            self.ctx.branch.clone()
        }
    }
    fn refresh(&mut self) -> Result<()> {
        let ctx = &self.ctx;
        let root = &ctx.tree;
        if !self.standalone() && read(root, &["branch", "--show-current"])? != ctx.branch {
            return Err("Git · branch".into());
        }
        let revision = if self.pending {
            read(root, &["rev-parse", "--verify", "HEAD"]).unwrap_or_default()
        } else {
            ctx.base.clone()
        };
        let mut changes = BTreeMap::new();
        if !revision.is_empty() {
            if !matches!(revision.len(), 40 | 64)
                || !revision.bytes().all(|c| c.is_ascii_hexdigit())
            {
                return Err("Git · base".into());
            }
            let raw = read(
                root,
                &[
                    "diff",
                    "--no-ext-diff",
                    "--no-textconv",
                    "--no-renames",
                    "--name-status",
                    "-z",
                    &revision,
                    "--",
                ],
            )?;
            let mut rows = raw.split_terminator('\0');
            while let Some(kind) = rows.next() {
                changes.insert(rows.next().ok_or("Git · diff")?.to_owned(), kind.to_owned());
            }
        }
        let mut args = vec!["ls-files", "-z", "--others", "--exclude-standard"];
        if revision.is_empty() {
            args.push("--cached")
        }
        for name in read(root, &args)?.split_terminator('\0') {
            changes.entry(name.to_owned()).or_insert_with(|| "A".into());
        }
        let old = self.files.get(self.index);
        let files = changes
            .into_iter()
            .filter(|(path, _)| ctx.include(Path::new(path)))
            .collect::<Vec<_>>();
        self.index = files
            .iter()
            .position(|v| Some(v) == old)
            .unwrap_or_default();
        self.files = files;
        self.revision = revision;
        self.load_patch()
    }
    fn load_patch(&mut self) -> Result<()> {
        self.scroll = 0;
        self.patch.clear();
        let Some((path, kind)) = self.files.get(self.index) else {
            self.patch = if self.en {
                "No differences"
            } else {
                "Sin diferencias"
            }
            .into();
            return Ok(());
        };
        let root = &self.ctx.tree;
        let file = root.join(path);
        if file.is_symlink() || file.exists() && file.canonicalize()? != file {
            self.patch = format!("↗ {path}");
            return Ok(());
        }
        if file.metadata().is_ok_and(|m| m.len() > 2_000_000)
            || (!self.revision.is_empty()
                && kind != "A"
                && read(
                    root,
                    &["cat-file", "-s", &format!("{}:{path}", self.revision)],
                )
                .is_ok_and(|v| v.parse::<usize>().is_ok_and(|n| n > 2_000_000)))
        {
            self.patch = "⚠ > 2 MB".into();
            return Ok(());
        }
        if !self.revision.is_empty() {
            self.patch = read(
                root,
                &[
                    "diff",
                    "--no-color",
                    "--no-ext-diff",
                    "--no-textconv",
                    "--no-renames",
                    &self.revision,
                    "--",
                    path,
                ],
            )?
        }
        if self.patch.is_empty() && kind == "A" && file.is_file() {
            let bytes = fs::read(file)?;
            if bytes.contains(&0) {
                self.patch = format!("Binary · {path}")
            } else {
                self.patch = format!("--- /dev/null\n+++ b/{path}\n");
                for line in String::from_utf8_lossy(&bytes).lines() {
                    self.patch.push('+');
                    self.patch.push_str(line);
                    self.patch.push('\n')
                }
            }
        }
        Ok(())
    }
    pub fn action(&mut self, k: &str) {
        let res = match k {
            "left" | "right" | "r" => {
                if k != "r" {
                    self.pending = self.standalone() || k == "right"
                }
                self.refresh()
            }
            "pageup" | "pagedown" => {
                self.scroll =
                    self.scroll
                        .saturating_add_signed(if k == "pageup" { -10 } else { 10 });
                return;
            }
            "up" | "down" => {
                self.index = self
                    .index
                    .saturating_add_signed(if k == "up" { -1 } else { 1 })
                    .min(self.files.len().saturating_sub(1));
                self.load_patch()
            }
            _ => return,
        };
        if let Err(e) = res {
            self.patch = e.to_string()
        }
    }
}

// Los archivos auxiliares que Trama instala en una copia aislada no forman
// parte del cambio. Las modificaciones de archivos rastreados siempre cuentan.
pub(crate) fn pending(root: &Path, ctx: Option<&Context>) -> Result<bool> {
    let status = crate::base::run(
        root,
        &[
            "status",
            "--porcelain=v1",
            "--no-renames",
            "-z",
            "-uall",
            "--ignore-submodules=none",
        ],
    )?;
    Ok(status.split_terminator('\0').any(|line| {
        !line.starts_with("?? ") || ctx.is_none_or(|c| c.include(Path::new(&line[3..])))
    }))
}
