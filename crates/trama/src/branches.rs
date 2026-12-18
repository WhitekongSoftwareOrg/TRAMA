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
        let base = self.root.join("openspec");
        if base.is_symlink() || base.join("changes").is_symlink() {
            return Err("OpenSpec".into());
        }
        if let Some(entry) = catalog::active_copy(&self.root, Path::new(&self.origin))? {
            return Ok(Some(entry));
        }
        let mut contents = catalog::scan(&self.root)?;
        if let Some(title) = self.origin.strip_prefix("changes/") {
            return Ok(contents
                .into_iter()
                .find(|e| e.kind == Kind::Archive && e.title == title));
        }
        let mut candidates = contents.iter().enumerate().filter(|(_, e)| {
            let kind = match e.kind {
                Kind::Archive => "archive",
                Kind::Change => "changes",
                _ => return false,
            };
            let key = format!(
                "{kind}/{}",
                e.key.file_name().unwrap_or_default().to_string_lossy()
            );
            !self.initial.contains(&key)
        });
        if let Some((index, _)) = candidates.next() {
            if candidates.next().is_some() {
                return Err(format!("OpenSpec · {}", self.name).into());
            }
            return Ok(Some(contents.swap_remove(index)));
        }
        Ok(contents
            .into_iter()
            .find(|e| e.kind == Kind::Spec && e.key == base.join(&self.origin)))
    }
}
