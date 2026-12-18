//! Ensaya la sincronización con la CLI antes de tocar los requisitos del proyecto.
use crate::workspace::Project;
use serde_json::Value;
use std::{
    collections::BTreeMap,
    fs::{self, File},
    io::{Read, Seek},
    path::{Path, PathBuf},
    process::{Command, Stdio},
    time::{Duration, Instant},
};
use trama_core::catalog::{Kind, task_counts};
use trama_storage::Result;

type Files = BTreeMap<PathBuf, Vec<u8>>;

fn collect(base: &Path, path: &Path, files: &mut Files) -> Result<()> {
    if !path.try_exists()? && !path.is_symlink() {
        return Ok(());
    }
    let metadata = path.symlink_metadata()?;
    if metadata.is_file() {
        files.insert(path.strip_prefix(base)?.to_owned(), fs::read(path)?);
    } else if metadata.is_dir() {
        for child in path.read_dir()? {
            collect(base, &child?.path(), files)?
        }
    } else {
        return Err(format!("OpenSpec · {}", path.display()).into());
    }
    Ok(())
}
fn documents(root: &Path, name: &str) -> Result<Files> {
    let base = root.join("openspec");
    let mut files = Files::new();
    for part in ["config.yaml", "config.yml", "schemas", "specs"] {
        collect(&base, &base.join(part), &mut files)?
    }
    let changes = base.join("changes");
    if changes.canonicalize()? != changes || changes.join("archive").is_symlink() {
        return Err("openspec/changes".into());
    }
    collect(&base, &changes.join(name), &mut files)?;
    Ok(files)
}

pub(crate) fn run(root: &Path, args: &[&str]) -> Result<Value> {
    let mut out = tempfile::tempfile()?;
    let mut err = tempfile::tempfile()?;
    let mut child = Command::new(crate::planning::tree::openspec())
        .args(args)
        .arg("--json")
        .current_dir(root)
        .env("OPENSPEC_TELEMETRY", "0")
        .stdin(Stdio::null())
        .stdout(out.try_clone()?)
        .stderr(err.try_clone()?)
        .spawn()?;
    let start = Instant::now();
    let status = loop {
        if let Some(status) = child.try_wait()? {
            break status;
        }
        if start.elapsed() >= Duration::from_secs(60) {
            let _ = child.kill();
            let _ = child.wait();
            return Err("OpenSpec · 60 s".into());
        }
        std::thread::sleep(Duration::from_millis(40));
    };
    out.rewind()?;
    let mut response = String::new();
    out.read_to_string(&mut response)?;
    if !status.success() {
        err.rewind()?;
        err.read_to_string(&mut response)?;
        return Err(format!(
            "OpenSpec · {}",
            response.chars().take(1000).collect::<String>()
        )
        .into());
    }
    let data: Value = serde_json::from_str(&response)?;
    if data["root"]["path"].as_str() != root.to_str() {
        return Err("OpenSpec · root".into());
    }
    Ok(data)
}
fn merge(root: &Path, name: &str) -> Result<PathBuf> {
    let data = run(root, &["archive", name, "--yes"])?;
    let result = &data["archive"];
    let folder = result["archivedAs"]
        .as_str()
        .ok_or("OpenSpec · archivedAs")?;
    if result["change"] != name
        || result["specsUpdated"] != true
        || Path::new(folder).file_name().and_then(|s| s.to_str()) != Some(folder)
    {
        return Err("OpenSpec · archive".into());
    }
    Ok(root.join("openspec/changes/archive").join(folder))
}

pub struct Request {
    root: PathBuf,
    name: String,
    tasks: String,
    en: bool,
}
impl Request {
    pub fn from_project(p: &Project) -> Option<Self> {
        let entry = p.catalog.current()?;
        let (done, total) = entry.tasks();
        if entry.kind != Kind::Change
            || total == 0
            || total != done
            || entry.title.starts_with(['.', '-'])
            || entry.title == "archive"
            || entry.title.contains('/')
        {
            return None;
        }
        let root = p.editor_root();
        let change = root.join("openspec/changes").join(&entry.title);
        let plan = entry
            .documents
            .iter()
            .find(|doc| doc.path == change.join("tasks.md"))?;
        if plan.revision.is_some()
            || plan.text.contains('�')
            || change.canonicalize().ok()? != change
            || change.metadata().ok()?.permissions().readonly()
            || plan.path.metadata().ok()?.permissions().readonly()
        {
            return None;
        }
        Some(Self {
            root: root.to_owned(),
            name: entry.title.clone(),
            tasks: plan.text.clone(),
            en: p.english,
        })
    }
    pub fn execute(self) -> std::result::Result<PathBuf, String> {
        self.archive().map_err(|e| format!("{} · {e}", self.name))
    }
    fn archive(&self) -> Result<PathBuf> {
        let root = &self.root;
        let name = &self.name;
        let tr = |es: &'static str, en: &'static str| if self.en { en } else { es };
        let base = root.join("openspec");
        let lock = File::open(&base)?;
        lock.try_lock()
            .map_err(|_| tr("Cierre en curso", "Archive in progress"))?;
        let entry = File::open(base.join("changes").join(name))?;
        entry
            .try_lock()
            .map_err(|_| tr("Hay una edición abierta", "An editor is open"))?;
        let before = documents(root, name)?;
        let change = Path::new("changes").join(name);
        let plan = before.get(&change.join("tasks.md")).ok_or("tasks.md")?;
        let (done, total) = task_counts(std::str::from_utf8(plan)?);
        if self.tasks.as_bytes() != plan || done == 0 || done != total {
            return Err(tr(
                "El plan cambió. Revisa las tareas.",
                "The plan changed. Review the tasks.",
            )
            .into());
        }
        let deltas = change.join("specs");
        if !before
            .keys()
            .any(|path| path.starts_with(&deltas) && path.ends_with("spec.md"))
        {
            return Err(tr(
                "Faltan los requisitos del cambio.",
                "Missing change requirements.",
            )
            .into());
        }
        run(root, &["validate", name, "--type", "change", "--strict"])?;
        let trial = tempfile::tempdir()?;
        let work = trial.path().canonicalize()?;
        for (path, bytes) in &before {
            let target = work.join("openspec").join(path);
            fs::create_dir_all(target.parent().unwrap())?;
            fs::write(target, bytes)?
        }
        merge(&work, name)?;
        let expected = documents(&work, name)?;
        if documents(root, name)? != before
            || base.join(&change).canonicalize()? != base.join(&change)
        {
            return Err(tr(
                "Los documentos cambiaron durante la comprobación.",
                "Documents changed during validation.",
            )
            .into());
        }
        let archived = merge(root, name)?;
        if base.join(change).try_exists()?
            || !archived.is_dir()
            || fs::read(archived.join("tasks.md"))? != *plan
            || documents(root, name)? != expected
        {
            return Err(tr(
                "No se pudo verificar el archivo.",
                "Could not verify the archive.",
            )
            .into());
        }
        Ok(archived)
    }
}
