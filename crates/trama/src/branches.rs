//! Identidad de la asociación local, incluida su referencia de origen.
use rusqlite::{Connection, types::Value};
use std::path::{Path, PathBuf};
use trama_core::catalog::{self, Entry, Kind};
use trama_storage::Result;

#[derive(PartialEq)]
pub struct Branch {
    pub name: String,
    pub root: PathBuf,
    pub origin: String,
    pub base: String,
    pub source: String,
    initial: Vec<String>,
    identity: Vec<Value>,
}

pub fn list(db: &Connection, project: &Path) -> Result<Vec<Branch>> {
    let mut statement = db.prepare(
        "SELECT b.name,b.folder,b.origin,b.initial,b.tree,b.generated,b.seed,b.base,o.ref
      FROM branches b LEFT JOIN branch_origins o USING(project,name)
      WHERE b.project=? AND b.folder IS NOT NULL ORDER BY b.rowid DESC",
    )?;
    let mut rows = statement.query([project.to_str()])?;
    let mut result = vec![];
    while let Some(row) = rows.next()? {
        let folder = PathBuf::from(row.get::<_, String>(1)?);
        if !folder.is_absolute() || !folder.is_dir() || folder.canonicalize()? != folder {
            continue;
        }
        let name = row.get::<_, String>(0)?;
        if name.split('/').any(|s| matches!(s, "" | "." | "..")) {
            continue;
        }
        result.push(Branch {
            name,
            root: folder,
            source: row.get::<_, Option<String>>(8)?.unwrap_or_default(),
            base: row.get::<_, Option<String>>(7)?.unwrap_or_default(),
            origin: row.get::<_, Option<String>>(2)?.unwrap_or_default(),
            initial: serde_json::from_str(
                row.get::<_, Option<String>>(3)?.as_deref().unwrap_or("[]"),
            )?,
            identity: (0..9)
                .map(|i| row.get(i))
                .collect::<rusqlite::Result<_>>()?,
        });
    }
    Ok(result)
}
impl Branch {
    pub fn key(&self) -> PathBuf {
        Path::new("branch").join(&self.name)
    }
    pub fn assigned(&self) -> Result<Option<Entry>> {
        self.catalog_entries().map(|(entry, _)| entry)
    }
    pub fn catalog_entries(&self) -> Result<(Option<Entry>, Vec<Entry>)> {
        let mut specs = vec![];
        let mut entries = self.collect_candidates(&mut specs)?;
        if entries.len() > 1 {
            return Err(format!("OpenSpec · {}", self.name).into());
        }
        let entry = entries.pop();
        specs.retain(|spec| {
            entry
                .as_ref()
                .is_some_and(|e| e.kind == Kind::Archive && spec.archives.contains(&e.key))
        });
        Ok((entry, specs))
    }
    pub fn candidates(&self) -> Result<Vec<Entry>> {
        self.collect_candidates(&mut vec![])
    }
    fn collect_candidates(&self, specs: &mut Vec<Entry>) -> Result<Vec<Entry>> {
        let base = self.root.join("openspec");
        if base.is_symlink() || base.join("changes").is_symlink() {
            return Err("OpenSpec".into());
        }
        if let Some(entry) = catalog::active_copy(&self.root, Path::new(&self.origin))? {
            return Ok(vec![entry]);
        }
        let (current, contents): (Vec<_>, Vec<_>) = catalog::scan(&self.root)?
            .into_iter()
            .partition(|e| e.kind == Kind::Spec);
        *specs = current;
        if let Some(title) = self.origin.strip_prefix("changes/") {
            return Ok(contents
                .into_iter()
                .filter(|e| e.kind == Kind::Archive && e.title == title)
                .collect());
        }
        let mut candidates: Vec<_> = contents
            .into_iter()
            .filter(|e| {
                let Ok(key) = e.key.strip_prefix(&base) else {
                    return false;
                };
                // Las ramas antiguas guardaban archive/... sin el prefijo changes/.
                !self.initial.iter().any(|saved| {
                    key == Path::new(saved)
                        || (e.kind == Kind::Archive
                            && key.strip_prefix("changes").ok() == Some(Path::new(saved)))
                })
            })
            .collect();
        if candidates.is_empty()
            && let Some(i) = specs.iter().position(|e| e.key == base.join(&self.origin))
        {
            candidates.push(specs.swap_remove(i));
        }
        Ok(candidates)
    }
}

#[test]
fn assigned_ignores_existing_archives_in_both_formats() -> Result<()> {
    let tmp = tempfile::tempdir()?;
    let root = tmp.path();
    let changes = root.join("openspec/changes");
    std::fs::create_dir_all(changes.join("archive/2026-12-01-anterior"))?;
    std::fs::create_dir_all(changes.join("existente"))?;
    let initial = crate::planning::keys(root)?;
    let legacy = initial.replace("changes/archive/", "archive/");
    let new = changes.join("nueva");
    std::fs::create_dir(&new)?;
    std::fs::write(new.join("proposal.md"), "# Nueva")?;
    let mut branch = Branch {
        name: "spec/test".into(),
        root: root.into(),
        origin: String::new(),
        base: String::new(),
        source: String::new(),
        initial: vec![],
        identity: vec![],
    };
    let archived = changes.join("archive/2026-12-02-nueva");
    for expected in [&new, &archived] {
        for saved in [&initial, &legacy] {
            branch.initial = serde_json::from_str(saved)?;
            assert_eq!(&branch.assigned()?.unwrap().key, expected);
        }
        if expected == &new {
            std::fs::rename(&new, &archived)?;
        }
    }
    std::fs::create_dir(changes.join("otra"))?;
    assert!(branch.assigned().is_err());
    Ok(())
}

pub fn local_base(reference: &str) -> Option<&str> {
    let name = if let Some(remote) = reference.strip_prefix("refs/remotes/") {
        remote.split_once('/')?.1
    } else {
        reference.strip_prefix("refs/heads/").unwrap_or(reference)
    };
    (!name.is_empty() && name != "HEAD" && !name.starts_with('-')).then_some(name)
}
