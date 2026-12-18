use crate::workspace::Project;
use rusqlite::{OptionalExtension, params};
use std::{
    fs,
    io::Write,
    os::unix::fs::MetadataExt,
    path::{Path, PathBuf},
    process::Command,
};
use trama_core::{catalog, git::git};
use trama_storage::{Profile, Result};

pub struct Tree {
    pub key: String,
    pub folder: PathBuf,
}
fn read(root: &Path, args: &[&str]) -> Result<String> {
    let out = git(root).args(args).output()?;
    if !out.status.success() {
        return Err(String::from_utf8_lossy(&out.stderr).to_string().into());
    }
    Ok(String::from_utf8(out.stdout)?.trim_end().to_owned())
}
fn safe_folder(base: &Path, rel: &Path) -> Result<PathBuf> {
    let mut dst = base.to_owned();
    for part in rel.components() {
        if !matches!(part, std::path::Component::Normal(_)) {
            return Err("OpenSpec · path".into());
        }
        dst.push(part);
        if dst.is_symlink() {
            return Err(dst.display().to_string().into());
        }
        if !dst.try_exists()? {
            fs::create_dir(&dst)?
        }
    }
    Ok(dst)
}
fn copy(base: &Path, from: &Path, rel: &Path, files: &mut Vec<PathBuf>) -> Result<()> {
    copy_entry(base, None, &from.join(rel), rel, files)
}
fn copy_entry(
    base: &Path,
    stage: Option<&Path>,
    src: &Path,
    rel: &Path,
    files: &mut Vec<PathBuf>,
) -> Result<()> {
    // OpenSpec exposes Claude skills through aliases. Materialize only the
    // matching generated skill, never links from the destination project.
    if let Some(root) = stage
        && src.is_symlink()
        && rel.parent() == Some(Path::new(".claude/skills"))
    {
        let expected = root
            .join(".agents/skills")
            .join(rel.file_name().ok_or("OpenSpec")?);
        if src.canonicalize()? != expected || !expected.is_dir() {
            return Err(src.display().to_string().into());
        }
        return copy_entry(base, None, &expected, rel, files);
    }
    if src.canonicalize()? != src {
        return Err(src.display().to_string().into());
    }
    if src.is_dir() {
        for e in src.read_dir()? {
            let e = e?;
            copy_entry(base, stage, &e.path(), &rel.join(e.file_name()), files)?
        }
    } else if src.is_file() {
        let dest = safe_folder(base, rel.parent().ok_or("OpenSpec")?)?
            .join(rel.file_name().ok_or("OpenSpec")?);
        if !dest.try_exists()?
            && !(dest.ends_with("config.yaml") && dest.with_extension("yml").exists())
        {
            fs::File::create_new(&dest)?.write_all(&fs::read(src)?)?;
            files.push(dest)
        }
    }
    Ok(())
}
// The unwrapped desktop executable can be launched without the installer's PATH.
pub(crate) fn openspec() -> PathBuf {
    let path = std::env::var_os("PATH").unwrap_or_default();
    if let Some(bin) = std::env::split_paths(&path)
        .filter(|dir| dir.is_absolute())
        .map(|dir| dir.join("openspec"))
        .find(|bin| {
            bin.metadata()
                .is_ok_and(|m| m.is_file() && m.mode() & 0o111 != 0)
        })
    {
        return bin;
    }
    if let Ok(root) = crate::sessions::installation() {
        for rel in [
            "target/openspec-cli/node_modules/.bin/openspec",
            "node_modules/.bin/openspec",
        ] {
            let bin = root.join(rel);
            if bin.is_file() {
                return bin;
            }
        }
    }
    "openspec".into()
}

struct PreparedTools {
    _tmp: tempfile::TempDir,
    stage: PathBuf,
}
impl PreparedTools {
    fn prepare(en: bool, tool: &str) -> Result<Self> {
        let tmp = tempfile::tempdir()?;
        let stage = tmp.path().canonicalize()?.join("project");
        fs::create_dir(&stage)?;
        let out = Command::new(openspec())
            .args([
                "init",
                ".",
                "--scope",
                "project",
                "--tools",
                if tool == "agy" {
                    "antigravity-cli"
                } else {
                    tool
                },
                "--profile",
                "core",
                "--language",
                if en { "English" } else { "Spanish" },
                "--no-animation",
            ])
            .env("HOME", tmp.path())
            .env("CODEX_HOME", tmp.path().join(".codex"))
            .env("XDG_CONFIG_HOME", tmp.path().join(".config"))
            .env("OPENSPEC_TELEMETRY", "0")
            .current_dir(&stage)
            .output()
            .map_err(|e| format!("OpenSpec · {e}"))?;
        if !out.status.success() {
            return Err(format!("OpenSpec · {}", String::from_utf8_lossy(&out.stderr)).into());
        }
        Ok(Self { _tmp: tmp, stage })
    }
    fn install(self, folder: &Path) -> Result<Vec<PathBuf>> {
        let mut files = vec![];
        copy_entry(
            folder,
            Some(&self.stage),
            &self.stage,
            Path::new(""),
            &mut files,
        )?;
        Ok(files)
    }
}
pub fn tools(folder: &Path, en: bool, tool: &str) -> Result<Vec<PathBuf>> {
    PreparedTools::prepare(en, tool)?.install(folder)
}
pub(crate) fn check_branch(folder: &Path, name: &str) -> Result<()> {
    if read(folder, &["branch", "--show-current"])? != name {
        return Err(name.to_owned().into());
    }
    Ok(())
}
pub fn open(profile: &mut Profile, p: &Project, origin: &str, tool: &str) -> Result<Tree> {
    let root = &p.path;
    if !origin.is_empty()
        && let Some(path) = p.worktree()
    {
        let folder = path.to_owned();
        let name: String = profile.transaction(|tx| {
            Ok(tx.query_row(
                "SELECT name FROM branches WHERE project=? AND folder=?",
                params![root.to_str(), folder.to_str()],
                |r| r.get(0),
            )?)
        })?;
        check_branch(&folder, &name)?;
        let generated = tools(&folder, p.english, tool)?;
        if !generated.is_empty() {
            profile.transaction(|tx| {
                let (tree, list): (String, String) = tx.query_row(
                    "SELECT tree,coalesce(generated,'[]') FROM branches WHERE project=? AND name=?",
                    params![root.to_str(), name],
                    |r| Ok((r.get(0)?, r.get(1)?)),
                )?;
                let mut files: Vec<PathBuf> = serde_json::from_str(&list)?;
                for path in generated {
                    files.push(path.strip_prefix(&tree)?.to_owned())
                }
                tx.execute(
                    "UPDATE branches SET generated=? WHERE project=? AND name=?",
                    params![serde_json::to_string(&files)?, root.to_str(), name],
                )?;
                Ok(())
            })?
        }
        return Ok(Tree {
            folder,
            key: format!("branch/{name}"),
        });
    }
    for k in ["user.name", "user.email"] {
        if read(root, &["config", "--get", k])
            .unwrap_or_default()
            .is_empty()
        {
            return Err(p
                .tr(
                    "Configura el nombre y correo de Git",
                    "Configure Git name and email",
                )
                .into());
        }
    }
    let repo = PathBuf::from(read(root, &["rev-parse", "--show-toplevel"])?);
    let rel = root.strip_prefix(&repo)?;
    let selected = profile.transaction(|tx| {
        Ok(tx
            .query_row(
                "SELECT ref FROM project_bases WHERE project=?",
                [root.to_str()],
                |r| r.get::<_, String>(0),
            )
            .optional()?
            .unwrap_or_default())
    })?;
    if !selected.is_empty()
        && !selected.starts_with("refs/heads/")
        && !selected.starts_with("refs/remotes/")
    {
        return Err("Git · ref".into());
    }
    let head = read(root, &["rev-parse", "--verify", "HEAD"])?;
    let (base, reference) = if selected.is_empty() {
        (
            head.clone(),
            read(root, &["symbolic-ref", "-q", "HEAD"]).unwrap_or_default(),
        )
    } else {
        (
            read(root, &["show-ref", "--verify", "--hash", "--", &selected])?,
            selected,
        )
    };
    let token = uuid::Uuid::new_v4().simple().to_string();
    let name = format!("spec/{}", &token[..10]);
    let tree = safe_folder(&profile.home, Path::new("worktrees"))?.join(&token[..10]);
    let tree_str = tree.to_str().ok_or("Git · path")?;
    if tree.starts_with(&repo) {
        return Err(p.tr("La carpeta de datos está dentro del repositorio. Usa un perfil de Trama fuera del proyecto para crear la copia de trabajo.","The data folder is inside this repository. Use a Trama profile outside the project to create the worktree.").into());
    }
    if tree.try_exists()? {
        return Err(tree_str.to_owned().into());
    }
    let prepared = PreparedTools::prepare(p.english, tool)?;
    read(
        &repo,
        &[
            "worktree",
            "add",
            "-q",
            "--no-track",
            "-b",
            &name,
            tree_str,
            &base,
        ],
    )?;
    if tree.canonicalize()? != tree || read(&tree, &["branch", "--show-current"])? != name {
        return Err(name.into());
    }
    let folder = safe_folder(&tree, rel)?;
    let mut seed = vec![];
    if !origin.is_empty() {
        let dest = folder.join("openspec").join(origin);
        let source = root.join("openspec").join(origin);
        if source.canonicalize()? != source || !source.is_dir() {
            return Err(origin.to_owned().into());
        }
        if dest.exists() {
            if dest.canonicalize()? != dest || !dest.is_dir() {
                return Err(origin.to_owned().into());
            }
            // Only replace the tracked snapshot in the newly created worktree.
            let temp = tempfile::tempdir_in(&tree)?;
            fs::rename(&dest, temp.path().join("previous"))?;
        }
        copy(
            &folder,
            root,
            &Path::new("openspec").join(origin),
            &mut vec![],
        )?;
    }
    let mut contexts = vec![];
    for item in catalog::scan(root)? {
        if item.kind == catalog::Kind::Spec {
            contexts.push(item.key.join("spec.md"))
        }
    }
    for f in ["config.yaml", "config.yml", "project.md", "AGENTS.md"] {
        let file = root.join("openspec").join(f);
        if file.is_file() {
            contexts.push(file)
        }
    }
    for src in contexts {
        let r = src.strip_prefix(root)?;
        if base != head && !read(root, &["ls-files", "--", r.to_str().ok_or("path")?])?.is_empty() {
            continue;
        }
        let mut copied = vec![];
        copy(&folder, root, r, &mut copied)?;
        for dest in copied {
            let m = dest.metadata()?;
            seed.push(serde_json::json!([
                dest.strip_prefix(&tree)?,
                [
                    m.ino(),
                    m.mode(),
                    m.size(),
                    m.mtime() * 1000000000 + m.mtime_nsec(),
                    m.ctime() * 1000000000 + m.ctime_nsec()
                ]
            ]))
        }
    }
    let generated = prepared
        .install(&folder)?
        .into_iter()
        .map(|f| f.strip_prefix(&tree).map(Path::to_owned))
        .collect::<std::result::Result<Vec<_>, _>>()?;
    let initial = super::keys(&folder)?;
    profile.transaction(|tx|{
        tx.execute("INSERT INTO branches(project,name,tree,folder,origin,initial,generated,seed,base) VALUES(?,?,?,?,?,?,?,?,?)",params![root.to_str(),name,tree_str,folder.to_str(),origin,initial,serde_json::to_string(&generated)?,serde_json::to_string(&seed)?,base])?;
        tx.execute("INSERT INTO branch_origins(project,name,ref) VALUES(?,?,?)",params![root.to_str(),name,reference])?;Ok(())
    })?;
    Ok(Tree {
        folder,
        key: format!("branch/{name}"),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::os::unix::fs::symlink;

    #[test]
    fn only_materialize_matching_generated_skills() -> Result<()> {
        let temp = tempfile::tempdir()?;
        let root = temp.path().canonicalize()?;
        let stage = root.join("stage");
        let target = root.join("project");
        fs::create_dir(&target)?;
        let rel = Path::new(".claude/skills/openspec");
        let alias = stage.join(rel);
        let source = stage.join(".agents/skills/openspec");
        fs::create_dir_all(&source)?;
        fs::create_dir_all(alias.parent().unwrap())?;
        fs::write(source.join("SKILL.md"), "test")?;
        symlink("../../.agents/skills/openspec", &alias)?;
        assert!(copy(&target, &stage, rel, &mut vec![]).is_err());
        copy_entry(&target, Some(&stage), &alias, rel, &mut vec![])?;
        assert!(!target.join(rel).is_symlink());
        assert_eq!(
            fs::read_to_string(target.join(rel).join("SKILL.md"))?,
            "test"
        );
        fs::remove_file(&alias)?;
        symlink(&target, &alias)?;
        assert!(copy_entry(&target, Some(&stage), &alias, rel, &mut vec![]).is_err());
        Ok(())
    }
}
