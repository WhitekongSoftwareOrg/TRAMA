//! Edición optimista del documento leído, con comprobación del destino al guardar.
use crate::catalog::{Catalog, Kind};
use std::{
    fs::{self, File},
    io::{self, Write},
    os::unix::fs::MetadataExt,
    path::{Path, PathBuf},
};
use tempfile::NamedTempFile;

#[derive(Debug, PartialEq, Eq)]
pub enum Failure {
    Protected,
    Conflict,
    Write,
}
impl Failure {
    pub fn message(&self, en: bool) -> &'static str {
        match (self, en) {
            (Self::Protected, false) => "El archivo es de solo lectura o ya no está disponible.",
            (Self::Protected, true) => "The file is read-only or no longer available.",
            (Self::Conflict, false) => {
                "El archivo cambió fuera del editor. Copia el borrador antes de descartarlo."
            }
            (Self::Conflict, true) => {
                "The file changed outside the editor. Copy your draft before discarding it."
            }
            (Self::Write, false) => "No se pudo guardar. El borrador sigue abierto.",
            (Self::Write, true) => "Could not save. Your draft is still open.",
        }
    }
}

#[derive(PartialEq, Eq)]
struct Version {
    device: u64,
    inode: u64,
    changed: (i64, i64),
}
fn version(path: &Path) -> Result<Version, Failure> {
    let meta = path.symlink_metadata().map_err(|_| Failure::Protected)?;
    if !meta.is_file()
        || meta.permissions().readonly()
        || meta.nlink() != 1
        || path.canonicalize().ok().as_deref() != Some(path)
    {
        return Err(Failure::Protected);
    }
    Ok(Version {
        device: meta.dev(),
        inode: meta.ino(),
        changed: (meta.ctime(), meta.ctime_nsec()),
    })
}

pub struct Draft {
    pub path: PathBuf,
    pub original: String,
    version: Version,
    _entry: File,
}

impl Draft {
    pub fn local(root: &Path, path: &Path, original: String) -> Result<Self, Failure> {
        if !path.starts_with(root)
            || path.starts_with(root.join("openspec/changes/archive"))
            || original.contains('\0')
        {
            return Err(Failure::Protected);
        }
        let entry =
            File::open(path.parent().ok_or(Failure::Protected)?).map_err(|_| Failure::Protected)?;
        entry.try_lock_shared().map_err(|_| Failure::Conflict)?;
        let draft = Self {
            path: path.to_owned(),
            original,
            version: version(path)?,
            _entry: entry,
        };
        draft.check()?;
        Ok(draft)
    }

    pub fn target<'a>(c: &'a Catalog, root: &Path) -> Option<&'a Path> {
        let doc = c.read()?;
        let path = &doc.path;
        if doc.revision.is_some()
            || c.current()?.kind == Kind::Archive
            || doc.text.contains('\0')
            || !path.starts_with(root.join("openspec"))
            || version(path).is_err()
        {
            return None;
        }
        Some(path)
    }
    pub fn open(c: &Catalog, root: &Path) -> Result<Self, Failure> {
        let path = Self::target(c, root).ok_or(Failure::Protected)?.to_owned();
        let entry_dir = match c.current().ok_or(Failure::Protected)?.kind {
            Kind::Spec => path.parent().ok_or(Failure::Protected)?.to_owned(),
            Kind::Change => root
                .join("openspec/changes")
                .join(&c.current().unwrap().title),
            _ => return Err(Failure::Protected),
        };
        if !path.starts_with(&entry_dir) {
            return Err(Failure::Protected);
        }
        let entry = File::open(entry_dir).map_err(|_| Failure::Protected)?;
        entry.try_lock_shared().map_err(|_| Failure::Conflict)?;
        let version = version(&path)?;
        let original = fs::read_to_string(&path).map_err(|_| Failure::Protected)?;
        if original.contains('\0')
            || c.read().is_none_or(|d| {
                if path.ends_with("tasks.md") {
                    d.text != original
                } else {
                    d.text
                        != String::from_utf8_lossy(
                            &original.as_bytes()[..original.len().min(500_000)],
                        )
                }
            })
        {
            return Err(Failure::Conflict);
        }
        Ok(Self {
            path,
            original,
            version,
            _entry: entry,
        })
    }
    fn check(&self) -> Result<(), Failure> {
        if version(&self.path)? != self.version
            || fs::read(&self.path).map_err(|_| Failure::Protected)? != self.original.as_bytes()
        {
            return Err(Failure::Conflict);
        }
        Ok(())
    }
    pub fn save(&self, text: &str) -> Result<(), Failure> {
        self.check()?;
        if text == self.original {
            return Ok(());
        }
        let parent = self.path.parent().ok_or(Failure::Protected)?;
        let file = File::options()
            .write(true)
            .open(&self.path)
            .map_err(|_| Failure::Protected)?;
        file.try_lock().map_err(|_| Failure::Write)?;
        let write = |e: io::Error| {
            if e.kind() == io::ErrorKind::PermissionDenied {
                Failure::Protected
            } else {
                Failure::Write
            }
        };
        let mut tmp = NamedTempFile::new_in(parent).map_err(write)?;
        tmp.write_all(text.as_bytes()).map_err(write)?;
        tmp.as_file()
            .set_permissions(file.metadata().map_err(write)?.permissions())
            .map_err(write)?;
        tmp.as_file().sync_all().map_err(write)?;
        self.check()?;
        tmp.persist(&self.path).map_err(|e| write(e.error))?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::catalog::scan;
    use std::os::unix::fs::{PermissionsExt, symlink};

    #[test]
    fn external_change_and_removal() -> io::Result<()> {
        let tmp = tempfile::tempdir()?;
        let path = tmp.path().join("openspec/specs/uno/spec.md");
        fs::create_dir_all(path.parent().unwrap())?;
        fs::write(&path, "# original")?;
        let mut c = Catalog::default();
        c.replace(scan(tmp.path())?);
        let draft = Draft::open(&c, tmp.path()).unwrap();
        fs::write(&path, "# externo")?;
        assert_eq!(draft.save("borrador"), Err(Failure::Conflict));
        assert_eq!(fs::read_to_string(&path)?, "# externo");
        fs::remove_file(&path)?;
        assert_eq!(draft.save("borrador"), Err(Failure::Protected));
        assert!(!path.exists());
        fs::write(&path, "# original")?;
        assert_eq!(draft.save("borrador"), Err(Failure::Conflict));
        fs::set_permissions(&path, fs::Permissions::from_mode(0o444))?;
        assert!(Draft::target(&c, tmp.path()).is_none());
        let target = tmp.path().join("otro");
        fs::rename(&path, &target)?;
        symlink(&target, &path)?;
        assert!(Draft::target(&c, tmp.path()).is_none());
        Ok(())
    }

    #[test]
    fn exact_document() -> io::Result<()> {
        let tmp = tempfile::tempdir()?;
        for folder in ["a", "b"] {
            let path = tmp.path().join("openspec/changes/azul/specs").join(folder);
            fs::create_dir_all(&path)?;
            fs::write(path.join("spec.md"), "  **texto**\n\n")?;
        }
        let mut c = Catalog::default();
        c.replace(scan(tmp.path())?);
        c.change_document(1);
        let draft = Draft::open(&c, tmp.path()).unwrap();
        assert!(draft.path.ends_with("b/spec.md"));
        draft.save("  **nuevo**\n\n").unwrap();
        assert_eq!(fs::read_to_string(&draft.path)?, "  **nuevo**\n\n");
        assert_eq!(
            fs::read_to_string(&c.current().unwrap().documents[0].path)?,
            "  **texto**\n\n"
        );
        c.entries[0].kind = Kind::Archive;
        assert!(Draft::target(&c, tmp.path()).is_none());
        c.entries[0].kind = Kind::Change;
        c.entries[0].documents[1].revision = Some("HEAD".into());
        assert!(Draft::target(&c, tmp.path()).is_none());
        Ok(())
    }
}
