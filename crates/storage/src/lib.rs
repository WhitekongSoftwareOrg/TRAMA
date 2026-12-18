//! Perfiles compatibles con Trama 0.2.6. No se ejecutan tareas durante la apertura.
use rusqlite::{Connection, OpenFlags, Transaction, TransactionBehavior};
use serde_json::{Map, Value};
use sha2::{Digest, Sha256};
use std::fs::{self, DirBuilder, File};
use std::io::{self, Write};
use std::os::unix::{ffi::OsStrExt, fs::DirBuilderExt};
use std::path::{Path, PathBuf};
use tempfile::NamedTempFile;

pub type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const LEGACY: &str = include_str!("schema.sql");
const JOBS: &str = include_str!("jobs.sql");
const SCHEMA: &str = concat!(include_str!("schema.sql"), include_str!("jobs.sql"));

pub fn directory() -> Result<PathBuf> {
    let base = std::env::var_os("XDG_DATA_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .or_else(|| std::env::home_dir().map(|p| p.join(".local/share")))
        .ok_or("No se encuentra el directorio de datos")?;
    Ok(base.join("trama"))
}

pub struct Profile {
    pub home: PathBuf,
    pub server: String,
    db: Connection,
    settings: Map<String, Value>,
    original: Option<Vec<u8>>,
}

fn regular(path: &Path) -> Result<bool> {
    match path.symlink_metadata() {
        Ok(meta) if meta.is_file() => Ok(true),
        Ok(_) => Err(format!("Archivo de perfil no válido: {}", path.display()).into()),
        Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(false),
        Err(e) => Err(e.into()),
    }
}

fn read_settings(path: &Path) -> Result<Option<Vec<u8>>> {
    Ok(if regular(path)? {
        Some(fs::read(path)?)
    } else {
        None
    })
}

fn schema(db: &Connection) -> Result<Vec<String>> {
    let mut stmt=db.prepare("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT GLOB 'sqlite_*' ORDER BY name")?;
    let rows = stmt.query_map([], |r| r.get::<_, String>(0))?;
    let mut sql = Vec::new();
    for row in rows {
        sql.push(row?.split_whitespace().collect::<String>());
    }
    Ok(sql)
}

fn validate(db: &Connection) -> Result<bool> {
    let reference = Connection::open_in_memory()?;
    reference.execute_batch(LEGACY)?;
    let actual = schema(db)?;
    let legacy = actual == schema(&reference)?;
    reference.execute_batch(JOBS)?;
    let version: i64 = db.query_row("PRAGMA user_version", [], |row| row.get(0))?;
    if version != 0 || (!legacy && actual != schema(&reference)?) {
        return Err("Esquema de trama.db desconocido. Se conserva el perfil original.".into());
    }
    let check: String = db.query_row("PRAGMA quick_check", [], |row| row.get(0))?;
    if check != "ok" {
        return Err("Error de integridad en trama.db".into());
    }
    Ok(legacy)
}

fn prepare(
    db: &mut Connection,
    home: &Path,
    before_commit: impl FnOnce() -> Result<()>,
) -> Result<()> {
    let tx = db.transaction_with_behavior(TransactionBehavior::Exclusive)?;
    if validate(&tx)? {
        // La instantánea y el cambio de esquema pertenecen a la misma transacción.
        let mut backup = tempfile::Builder::new()
            .prefix("trama-pre-jobs-")
            .suffix(".db")
            .tempfile_in(home)?;
        backup.write_all(&tx.serialize("main")?)?;
        backup.as_file().sync_all()?;
        backup.keep()?;
        File::open(home)?.sync_all()?;
        tx.execute_batch(JOBS)?;
        validate(&tx)?;
        before_commit()?;
    }
    tx.commit()?;
    Ok(())
}

impl Profile {
    pub fn open(home: &Path) -> Result<Self> {
        DirBuilder::new().recursive(true).mode(0o700).create(home)?;
        let home = home.canonicalize()?;
        let original = read_settings(&home.join("settings.json"))?;
        let settings = serde_json::from_slice(original.as_deref().unwrap_or(b"{}"))?;
        let path = home.join("trama.db");
        if !regular(&path)? {
            let tmp = NamedTempFile::new_in(&home)?;
            {
                let db = Connection::open(tmp.path())?;
                db.execute_batch(SCHEMA)?;
                validate(&db)?;
            }
            match tmp.persist_noclobber(&path) {
                Ok(_) => File::open(&home)?.sync_all()?,
                Err(e) if e.error.kind() == io::ErrorKind::AlreadyExists => (),
                Err(e) => return Err(e.into()),
            }
        }
        let mut db = Connection::open_with_flags(
            path,
            OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW,
        )?;
        prepare(&mut db, &home, || Ok(()))?;
        let digest = format!("{:x}", Sha256::digest(home.as_os_str().as_bytes()));
        Ok(Self {
            home,
            server: format!("trama-{}", &digest[..12]),
            db,
            settings,
            original,
        })
    }

    pub fn settings(&self) -> &Map<String, Value> {
        &self.settings
    }

    pub fn save(&mut self, values: Map<String, Value>) -> Result<()> {
        self.save_checked(values, || Ok(()))
    }

    fn save_checked(
        &mut self,
        values: Map<String, Value>,
        before: impl FnOnce() -> Result<()>,
    ) -> Result<()> {
        let dir = File::open(&self.home)?;
        dir.lock()?;
        let path = self.home.join("settings.json");
        if read_settings(&path)? != self.original {
            return Err("Las preferencias han cambiado".into());
        }
        let mut tmp = NamedTempFile::new_in(&self.home)?;
        let bytes = serde_json::to_vec_pretty(&values)?;
        tmp.write_all(&bytes)?;
        tmp.as_file().sync_all()?;
        before()?;
        tmp.persist(path)?;
        self.settings = values;
        self.original = Some(bytes);
        dir.sync_all()?;
        Ok(())
    }

    pub fn transaction<T>(&mut self, action: impl FnOnce(&Transaction) -> Result<T>) -> Result<T> {
        let tx = self
            .db
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let result = action(&tx)?;
        tx.commit()?;
        Ok(result)
    }

    pub fn projects(&self) -> Result<Vec<PathBuf>> {
        let mut stmt = self
            .db
            .prepare("SELECT path FROM projects ORDER BY rowid DESC")?;
        Ok(stmt
            .query_map([], |r| r.get::<_, String>(0).map(PathBuf::from))?
            .collect::<rusqlite::Result<_>>()?)
    }

    pub fn add(&mut self, path: &Path) -> Result<()> {
        self.transaction(|tx| {
            tx.execute(
                "INSERT OR REPLACE INTO projects VALUES (?)",
                [path.to_str().ok_or("Ruta no válida")?],
            )?;
            Ok(())
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::os::unix::fs::PermissionsExt;
    use tempfile::tempdir;

    #[test]
    fn rollback_and_retry() -> Result<()> {
        let root = tempdir()?;
        let home = root.path();
        let mut p = Profile::open(home)?;
        p.add(Path::new("/original"))?;
        let mut values = Map::new();
        values.insert("language".into(), "en".into());
        p.save(values.clone())?;
        let result: Result<()> = p.transaction(|tx| {
            tx.execute("DELETE FROM projects", [])?;
            Err("interrupción".into())
        });
        assert!(result.is_err());
        assert!(
            p.save_checked(Map::new(), || Err("interrupción".into()))
                .is_err()
        );
        drop(p);
        let mut again = Profile::open(home)?;
        assert_eq!(again.settings(), &values);
        assert_eq!(again.projects()?, [PathBuf::from("/original")]);
        let mut stale = Profile::open(home)?;
        again.save(Map::new())?;
        assert!(stale.save(values).is_err());
        assert!(Profile::open(home)?.settings().is_empty());
        Ok(())
    }

    #[test]
    fn upgrade_pre_jobs() -> Result<()> {
        let root = tempdir()?;
        let home = root.path();
        let mut db = Connection::open(home.join("trama.db"))?;
        db.execute_batch(LEGACY)?;
        db.execute("INSERT INTO projects VALUES ('/prev')", [])?;
        assert!(prepare(&mut db, home, || Err("interrupción".into())).is_err());
        assert!(validate(&db)?);
        drop(db);
        for _ in 0..2 {
            let profile = Profile::open(home)?;
            assert!(!validate(&profile.db)?);
            assert_eq!(profile.projects()?, [PathBuf::from("/prev")]);
        }
        let mut copies = 0;
        for entry in fs::read_dir(home)? {
            let file = entry?;
            if file
                .file_name()
                .to_string_lossy()
                .starts_with("trama-pre-jobs-")
            {
                assert_eq!(file.metadata()?.permissions().mode() & 0o777, 0o600);
                let old = Connection::open(file.path())?;
                assert!(validate(&old)?);
                assert_eq!(
                    old.query_row("SELECT path FROM projects", [], |row| row
                        .get::<_, String>(0))?,
                    "/prev"
                );
                copies += 1;
            }
        }
        assert_eq!(copies, 2);
        Ok(())
    }

    #[test]
    fn reject_unknown_schema() -> Result<()> {
        let root = tempdir()?;
        let home = root.path();
        let p = Profile::open(home)?;
        p.db.execute_batch("ALTER TABLE jobs ADD COLUMN extra TEXT")?;
        drop(p);
        let path = home.join("trama.db");
        let bytes = fs::read(&path)?;
        assert!(Profile::open(home).is_err());
        assert_eq!(fs::read(path)?, bytes);
        Ok(())
    }

    #[test]
    fn bad_settings_do_not_create_database() -> Result<()> {
        let root = tempdir()?;
        let home = root.path();
        let path = home.join("settings.json");
        fs::write(&path, "{")?;
        assert!(Profile::open(home).is_err());
        assert_eq!(fs::read_to_string(&path)?, "{");
        fs::write(&path, "{}")?;
        fs::set_permissions(&path, fs::Permissions::from_mode(0o000))?;
        if File::open(&path).is_err() {
            assert!(Profile::open(home).is_err());
        }
        assert!(!home.join("trama.db").exists());
        Ok(())
    }
}
