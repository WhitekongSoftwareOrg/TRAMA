//! Confirma el contenido y la identidad de cada objeto antes de eliminarlo.
use crate::workspace::Project;
use rustix::fs::{AtFlags, Dir, Mode, OFlags, openat, unlinkat};
use sha2::{Digest, Sha256};
use std::{
    ffi::{OsStr, OsString},
    fs::File,
    io,
    os::unix::{ffi::OsStrExt, fs::MetadataExt},
    path::{Path, PathBuf},
};
use trama_core::catalog::Kind;
use trama_storage::Result;

#[derive(PartialEq, Eq)]
struct Node {
    identity: (u64, u64),
    changed: (i64, i64),
    digest: Option<[u8; 32]>,
    children: Vec<(OsString, Node)>,
}

fn changed() -> io::Error {
    io::Error::from(io::ErrorKind::InvalidData)
}

fn child(parent: &File, name: &OsStr, dir: bool) -> io::Result<File> {
    let mut flags = OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::CLOEXEC | OFlags::NONBLOCK;
    if dir {
        flags |= OFlags::DIRECTORY
    }
    Ok(File::from(openat(parent, name, flags, Mode::empty())?))
}
fn identity(file: &File) -> io::Result<(u64, u64)> {
    let meta = file.metadata()?;
    Ok((meta.dev(), meta.ino()))
}
fn stamp(file: &File) -> io::Result<(i64, i64)> {
    let meta = file.metadata()?;
    Ok((meta.ctime(), meta.ctime_nsec()))
}

impl Node {
    fn capture(parent: &File, name: &OsStr) -> io::Result<Self> {
        let mut file = child(parent, name, false)?;
        let meta = file.metadata()?;
        if meta.permissions().readonly() || meta.dev() != parent.metadata()?.dev() {
            return Err(changed());
        }
        let mut node = Self {
            identity: identity(&file)?,
            changed: stamp(&file)?,
            digest: None,
            children: vec![],
        };
        if meta.is_dir() {
            for item in Dir::read_from(&file)? {
                let item = item?;
                let key = OsStr::from_bytes(item.file_name().to_bytes());
                if key == "." || key == ".." {
                    continue;
                }
                node.children
                    .push((key.to_owned(), Self::capture(&file, key)?));
            }
            node.children.sort_by(|a, b| a.0.cmp(&b.0));
        } else if meta.is_file() && meta.nlink() == 1 {
            let mut hash = Sha256::new();
            io::copy(&mut file, &mut hash)?;
            node.digest = Some(hash.finalize().into());
        } else {
            return Err(changed());
        }
        if stamp(&file)? != node.changed {
            return Err(changed());
        }
        Ok(node)
    }
    fn remove(&self, parent: &File, name: &OsStr) -> io::Result<()> {
        let dir = self.digest.is_none();
        let file = child(parent, name, dir)?;
        if identity(&file)? != self.identity || stamp(&file)? != self.changed {
            return Err(changed());
        }
        for (key, node) in &self.children {
            node.remove(&file, key)?
        }
        if identity(&child(parent, name, dir)?)? != self.identity {
            return Err(changed());
        }
        unlinkat(
            parent,
            name,
            if dir {
                AtFlags::REMOVEDIR
            } else {
                AtFlags::empty()
            },
        )?;
        Ok(())
    }
}

type Chain = Vec<(u64, u64)>;
fn directory(root: &Path, target: &Path) -> Result<(File, Chain)> {
    if root.canonicalize()? != root {
        return Err(changed().into());
    }
    let mut fd = File::open(root)?;
    let mut chain = vec![identity(&fd)?];
    for component in target
        .parent()
        .ok_or_else(changed)?
        .strip_prefix(root)?
        .components()
    {
        let std::path::Component::Normal(name) = component else {
            return Err(changed().into());
        };
        fd = child(&fd, name, true)?;
        chain.push(identity(&fd)?);
    }
    if fd.metadata()?.permissions().readonly() {
        return Err(changed().into());
    }
    Ok((fd, chain))
}

enum Scope {
    Files(Chain, Node),
    Draft(crate::branches::Branch),
}
pub struct Request {
    root: PathBuf,
    target: PathBuf,
    scope: Scope,
    key: PathBuf,
    pub detail: String,
    pub en: bool,
}

fn target(project: &Project) -> Option<PathBuf> {
    let entry = project.catalog.current()?;
    if project.closing.is_some() || entry.documents.iter().any(|d| d.revision.is_some()) {
        return None;
    }
    let root = project.editor_root();
    let base = root.join("openspec");
    let path = match entry.kind {
        Kind::Change
            if !entry.title.starts_with('.')
                && entry.title != "archive"
                && !entry.title.contains('/') =>
        {
            base.join("changes").join(&entry.title)
        }
        Kind::Spec => base.join("specs").join(&entry.title).join("spec.md"),
        _ => return None,
    };
    if path.canonicalize().ok()? != path
        || !path.starts_with(&base)
        || path.metadata().ok()?.permissions().readonly()
        || path.parent()?.metadata().ok()?.permissions().readonly()
        || path.is_dir() != (entry.kind == Kind::Change)
    {
        return None;
    }
    Some(path)
}

pub fn available(project: &Project) -> bool {
    target(project).is_some()
        || (project.closing.is_none()
            && project
                .catalog
                .current()
                .is_some_and(|e| e.kind == Kind::Draft)
            && project.worktree().is_some())
}

fn busy(p: &Project, root: &Path, key: &Path) -> Result<bool> {
    let db = rusqlite::Connection::open_with_flags(
        &p.database,
        rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY,
    )?;
    let mut query=db.prepare("SELECT a.name FROM agents a LEFT JOIN branches b ON a.project=b.project AND a.spec='branch/'||b.name WHERE (a.project IN (?,?) AND a.spec=?) OR (b.folder=? AND (b.origin=? OR b.origin=''))")?;
    let ids = query
        .query_map(
            [
                root.to_str(),
                p.path.to_str(),
                key.to_str(),
                root.to_str(),
                key.to_str(),
            ],
            |r| r.get::<_, String>(0),
        )?
        .collect::<rusqlite::Result<Vec<_>>>()?;
    if ids.is_empty() {
        return Ok(false);
    }
    let output = crate::shell::tmux(&p.server)
        .args(["list-sessions", "-F", "#{session_name}"])
        .output()?;
    if !output.status.success() {
        let err = String::from_utf8_lossy(&output.stderr);
        if err.contains("no server running") || err.contains("No such file or directory") {
            return Ok(false);
        }
        return Err(io::Error::other(err.into_owned()).into());
    }
    Ok(String::from_utf8_lossy(&output.stdout)
        .lines()
        .any(|line| ids.iter().any(|name| name == line)))
}
impl Request {
    pub fn prepare(p: &Project) -> Result<Self> {
        let root = p.editor_root().to_owned();
        let entry = p.catalog.current().ok_or_else(changed)?;
        let key = entry.key.strip_prefix(p.path.join("openspec"))?.to_owned();
        if entry.kind == Kind::Draft && available(p) {
            let db = rusqlite::Connection::open_with_flags(
                &p.database,
                rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY,
            )?;
            let branch = crate::branches::list(&db, &p.path)?
                .into_iter()
                .find(|b| b.key() == key && b.root == root)
                .ok_or_else(changed)?;
            if branch.assigned()?.is_some() {
                return Err(changed().into());
            }
            let detail=format!("{} · {}\n{}\n{}\n\n{}",p.tr("Borrador","Draft"),entry.title,branch.name,root.display(),p.tr("Solo se quitará el registro local. Se conservarán la rama, la copia, los archivos y el historial.","Only the local record will be removed. The branch, worktree, files and history will be kept."));
            return Ok(Self {
                root,
                target: key.clone(),
                key,
                detail,
                en: p.english,
                scope: Scope::Draft(branch),
            });
        }
        let target = target(p).ok_or_else(changed)?;
        let (parent, chain) = directory(&root, &target)?;
        let tree = Node::capture(&parent, target.file_name().ok_or_else(changed)?)?;

        let (kind, scope) = match (entry.kind, p.english) {
            (Kind::Change, false) => (
                "Cambio",
                "Se borrará toda la carpeta, incluidos los archivos sin seguimiento. Trama no puede deshacerlo.",
            ),
            (Kind::Change, true) => (
                "Change",
                "The entire folder, including untracked files, will be deleted. Trama cannot undo this.",
            ),
            (_, false) => (
                "Especificación vigente",
                "Se borrará solo spec.md. Trama no puede deshacerlo.",
            ),
            (_, true) => (
                "Current specification",
                "Only spec.md will be deleted. Trama cannot undo this.",
            ),
        };
        let detail = format!(
            "{kind} · {}\n{}\n{}\n\n{scope}",
            entry.title,
            root.display(),
            target.display()
        );
        Ok(Self {
            root,
            target,
            scope: Scope::Files(chain, tree),
            key,
            detail,
            en: p.english,
        })
    }
    fn remove(&self, p: &Project) -> Result<()> {
        let Scope::Files(expected, tree) = &self.scope else {
            let Scope::Draft(branch) = &self.scope else {
                unreachable!()
            };
            let mut db = rusqlite::Connection::open_with_flags(
                &p.database,
                rusqlite::OpenFlags::SQLITE_OPEN_READ_WRITE,
            )?;
            let tx = db.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)?;
            if p.closing.is_some()
                || self.root != p.editor_root()
                || !p.catalog.current().is_some_and(|e| {
                    e.kind == Kind::Draft && e.key == p.path.join("openspec").join(&self.key)
                })
                || !crate::branches::list(&tx, &p.path)?.contains(branch)
                || busy(p, &self.root, &self.key)?
                || branch.assigned()?.is_some()
            {
                return Err(changed().into());
            }
            let params = [p.path.to_str(), Some(branch.name.as_str())];
            tx.execute(
                "DELETE FROM branch_origins WHERE project=? AND name=?",
                params,
            )?;
            if tx.execute("DELETE FROM branches WHERE project=? AND name=?", params)? != 1 {
                return Err(changed().into());
            }
            tx.commit()?;
            return Ok(());
        };
        let lock = File::open(self.root.join("openspec"))?;
        lock.try_lock()
            .map_err(|_| p.tr("Cierre en curso", "Archive in progress"))?;
        if target(p).as_ref() != Some(&self.target) || self.root != p.editor_root() {
            return Err(changed().into());
        }
        if busy(p, &self.root, &self.key)? {
            return Err(p.tr("Hay una sesión activa", "Active session").into());
        }
        let (parent, chain) = directory(&self.root, &self.target)?;
        let name = self.target.file_name().ok_or_else(changed)?;
        let entry = if tree.digest.is_none() {
            child(&parent, name, true)?
        } else {
            parent.try_clone()?
        };
        entry
            .try_lock()
            .map_err(|_| p.tr("Hay una edición abierta", "An editor is open"))?;
        if *expected != chain || *tree != Node::capture(&parent, name)? {
            return Err(changed().into());
        }
        tree.remove(&parent, name)?;
        Ok(())
    }
    pub fn confirm(self, p: &mut Project) {
        let result = self.remove(p);
        p.reload();
        p.outcome = Some(match result {
            Ok(()) => format!(
                "{} · {}",
                p.tr("Eliminado", "Deleted"),
                self.target.display()
            ),
            Err(e) => format!(
                "{} · {} · {e}",
                p.tr(
                    "No se pudo borrar. Revisa el destino",
                    "Could not delete. Review the target"
                ),
                self.target.display()
            ),
        })
    }
}

#[test]
fn verify_tree_and_scope() -> Result<()> {
    use crate::Workspace;
    use std::{fs, os::unix::fs::symlink};
    let tmp = tempfile::tempdir()?;
    let root = tmp.path().join("app");
    let change = root.join("openspec/changes/azul");
    let spec = root.join("openspec/specs/ventas");
    fs::create_dir_all(change.join("specs/ventas"))?;
    fs::create_dir_all(spec.join("pagos"))?;
    let delta = change.join("specs/ventas/spec.md");
    fs::write(&delta, "delta")?;
    fs::write(change.join("proposal.md"), "proposal")?;
    fs::write(spec.join("spec.md"), "current")?;
    fs::write(spec.join("pagos/spec.md"), "child")?;
    fs::write(spec.join("notas.md"), "notes")?;
    let mut workspace = Workspace::new(
        trama_storage::Profile::open(&tmp.path().join("data"))?,
        root.clone(),
    )?;
    workspace.open(root.clone())?;
    let mut tab = workspace.tabs[0].borrow_mut();
    let request = Request::prepare(&tab)?;
    let draft = trama_core::edit::Draft::open(&tab.catalog, tab.editor_root()).unwrap();
    assert!(request.remove(&tab).is_err());
    drop(draft);
    fs::write(&delta, "modified")?;
    assert!(request.remove(&tab).is_err());
    let request = Request::prepare(&tab)?;
    fs::write(change.join(".untracked"), "extra")?;
    assert!(request.remove(&tab).is_err());
    assert!(change.join("proposal.md").exists());
    let request = Request::prepare(&tab)?;
    fs::rename(change.join("specs"), change.join("real"))?;
    symlink(&spec, change.join("specs"))?;
    assert!(request.remove(&tab).is_err());
    assert!(Request::prepare(&tab).is_err());
    fs::remove_file(change.join("specs"))?;
    fs::rename(change.join("real"), change.join("specs"))?;
    Request::prepare(&tab)?.confirm(&mut tab);
    assert!(!change.exists());
    assert_eq!(tab.catalog.current().unwrap().title, "ventas");
    let request = Request::prepare(&tab)?;
    let old = root.join("openspec/specs/antes");
    fs::rename(&spec, &old)?;
    symlink(&old, &spec)?;
    assert!(request.remove(&tab).is_err());
    assert!(spec.join("spec.md").is_file());
    fs::remove_file(&spec)?;
    fs::rename(&old, &spec)?;
    Request::prepare(&tab)?.confirm(&mut tab);
    assert!(!spec.join("spec.md").exists());
    assert_eq!(fs::read_to_string(spec.join("notas.md"))?, "notes");
    assert_eq!(fs::read_to_string(spec.join("pagos/spec.md"))?, "child");
    Ok(())
}

#[test]
fn unregister_only_unchanged_draft() -> Result<()> {
    use crate::Workspace;
    use std::fs;
    let tmp = tempfile::tempdir()?;
    let project = tmp.path().join("original");
    let copy = tmp.path().join("copy");
    fs::create_dir_all(project.join("openspec"))?;
    fs::create_dir_all(copy.join("openspec/changes"))?;
    fs::write(copy.join("notes"), "local")?;
    let mut profile = trama_storage::Profile::open(&tmp.path().join("profile"))?;
    profile.transaction(|tx|{
        tx.execute("INSERT INTO branches(name,project,origin,folder) VALUES ('spec/test',?,'changes/azul',?)",[project.to_str(),copy.to_str()])?;
        tx.execute("INSERT INTO branch_origins(project,name,ref) VALUES (?,'spec/test','main')",[project.to_str()])?;
        Ok(())
    })?;
    let mut app = Workspace::new(profile, project.clone())?;
    app.open(project)?;
    let mut tab = app.tabs[0].borrow_mut();
    tab.catalog
        .search(trama_core::catalog::Filter::Changes, String::new());
    assert_eq!(tab.catalog.current().unwrap().kind, Kind::Draft);
    let request = Request::prepare(&tab)?;
    let folder = copy.join("openspec/changes/azul");
    fs::create_dir(&folder)?;
    fs::write(folder.join("proposal.md"), "keep")?;
    assert!(request.remove(&tab).is_err());
    tab.reload();
    assert_eq!(tab.catalog.read().unwrap().text, "keep");
    fs::rename(folder, copy.join("backup"))?;
    tab.reload();
    let request = Request::prepare(&tab)?;
    let db = rusqlite::Connection::open(&tab.database)?;
    db.execute("UPDATE branch_origins SET ref='other'", [])?;
    assert!(request.remove(&tab).is_err());
    Request::prepare(&tab)?.confirm(&mut tab);
    assert!(tab.catalog.entries.is_empty());
    assert_eq!(
        db.query_row("SELECT count(*) FROM branch_origins", [], |r| r
            .get::<_, usize>(0))?,
        0
    );
    assert_eq!(fs::read_to_string(copy.join("notes"))?, "local");
    assert_eq!(fs::read_to_string(copy.join("backup/proposal.md"))?, "keep");
    Ok(())
}
