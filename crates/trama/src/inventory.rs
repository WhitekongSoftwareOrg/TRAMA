//! Revisión de solo lectura y validación del lote antes de instalar capacidades.
use rustix::fs::{FlockOperation, flock};
use serde_json::Value;
use std::{
    collections::{BTreeMap, HashSet},
    fs::{self, File},
    path::{Component, Path},
    process::{Command, Stdio},
};
use trama_storage::Result;
fn items<'a>(v: &'a Value, k: &str) -> Result<&'a [Value]> {
    Ok(v[k].as_array().ok_or_else(|| format!("JSON · {k}"))?)
}
fn line(v: &Value, k: &str) -> Result<String> {
    let s = v[k]
        .as_str()
        .ok_or_else(|| format!("JSON · {k}"))?
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ");
    if s.is_empty() && !matches!(k, "when" | "then") {
        return Err(format!("JSON · {k}").into());
    }
    Ok(s)
}
fn strip<'a>(text: &'a str, label: &str) -> &'a str {
    let (word, rest) = text.split_once(' ').unwrap_or((text, ""));
    if word.eq_ignore_ascii_case(label) {
        rest
    } else {
        text
    }
}
fn scenario(s: &Value, slug: &str) -> Result<String> {
    let name = line(s, "name")?;
    let a = line(s, "when")?;
    let b = line(s, "then")?;
    let (mut when, mut then) = (a.as_str(), b.as_str());
    if when.is_empty() || then.is_empty() {
        let text = if when.is_empty() { then } else { when };
        let lower = text.to_ascii_lowercase();
        if lower.starts_with("when ")
            && let Some(n) = lower.find(" then ")
            && n > 5
        {
            when = &text[5..n];
            then = &text[n + 6..]
        }
    }
    when = strip(when, "WHEN");
    then = strip(then, "THEN");
    if when.is_empty() || then.is_empty() {
        return Err(format!("{slug} · {name} · WHEN / THEN").into());
    }
    Ok(format!(
        "#### Scenario: {name}\n- **WHEN** {when}\n- **THEN** {then}\n\n"
    ))
}
fn evidence(root: &Path, path: &Path) -> bool {
    let Some(name) = path.file_name().and_then(|v| v.to_str()) else {
        return false;
    };
    let name = name.to_lowercase();
    !name.starts_with("test_") && !name.contains(".test.") && !name.contains(".spec.") && !name.contains("_test.")
        && ![".md",".adoc",".rst"].iter().any(|s|name.ends_with(s))
        && path.components().all(|c|matches!(c,Component::Normal(p) if !matches!(p.to_string_lossy().to_lowercase().as_str(),"openspec"|".git"|"node_modules"|".venv"|"test"|"tests"|"__tests__"|"mocks"|"__mocks__"|"fixtures"|"docs")))
        && root.join(path).canonicalize().is_ok_and(|p|p.starts_with(root)&&p.is_file())
}
fn documents(root: &Path, report: &Value) -> Result<BTreeMap<String, String>> {
    let mut docs = BTreeMap::new();
    let mut seen = HashSet::new();
    for cap in items(report, "capabilities")? {
        let slug = line(cap, "slug")?;
        if docs.contains_key(&slug)
            || slug.split('-').any(|s| {
                s.is_empty()
                    || !s
                        .bytes()
                        .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit())
            })
        {
            return Err(format!("OpenSpec · {slug}").into());
        }
        let mut body = String::new();
        for r in items(cap, "requirements")? {
            if r["status"] != "implemented"
                || items(r, "scenarios")?.is_empty()
                || !items(r, "evidence")?
                    .iter()
                    .filter_map(Value::as_str)
                    .any(|p| evidence(root, Path::new(p)))
            {
                continue;
            }
            let behavior = line(r, "behavior")?;
            if !seen.insert(behavior.to_lowercase()) {
                continue;
            }
            body.push_str(&format!(
                "### Requirement: {}\n{behavior}\n\n",
                line(r, "name")?
            ));
            for s in items(r, "scenarios")? {
                body.push_str(&scenario(s, &slug)?)
            }
        }
        if !body.is_empty() {
            let text = format!(
                "# {slug} Specification\n\n## Purpose\n{}\n\n## Requirements\n\n{body}",
                line(cap, "purpose")?
            );
            docs.insert(slug, text);
        }
    }
    Ok(docs)
}
fn empty(root: &Path) -> Result<()> {
    if root.is_symlink() {
        return Err("openspec/specs".into());
    }
    if root.try_exists()? {
        for entry in root.read_dir()? {
            let f = entry?;
            if f.file_type()?.is_symlink() || f.file_name() == "spec.md" {
                return Err(f.path().display().to_string().into());
            }
            if f.file_type()?.is_dir() {
                empty(&f.path())?
            }
        }
    }
    Ok(())
}
fn check(root: &Path) -> Result<()> {
    if root.join("openspec").is_symlink() {
        return Err("openspec".into());
    }
    empty(&root.join("openspec/specs"))
}
fn install(root: &Path, stage: &Path, report: &Value) -> Result<usize> {
    let docs = documents(root, report)?;
    if docs.is_empty() {
        return Ok(0);
    }
    fs::create_dir_all(stage.join("openspec/changes"))?;
    for (slug, text) in &docs {
        let folder = stage.join("openspec/specs").join(slug);
        fs::create_dir_all(&folder)?;
        fs::write(folder.join("spec.md"), text)?
    }
    crate::completion::run(
        stage,
        &["validate", "--specs", "--strict", "--no-interactive"],
    )?;
    check(root)?;
    let base = root.join("openspec/specs");
    fs::create_dir_all(&base)?;
    let mut pending = vec![];
    for (slug, text) in &docs {
        let folder = base.join(slug);
        fs::create_dir_all(&folder)?;
        if folder.is_symlink() || folder.canonicalize()? != folder {
            return Err(slug.clone().into());
        }
        let temp = tempfile::NamedTempFile::new_in(&folder)?;
        use std::io::Write;
        temp.as_file().write_all(text.as_bytes())?;
        temp.as_file().sync_all()?;
        pending.push((temp, folder.join("spec.md")))
    }
    let mut installed = Vec::new();
    for (tmp, dest) in pending {
        if let Err(e) = tmp.persist_noclobber(&dest) {
            for (file, path) in installed {
                use std::os::unix::fs::MetadataExt;
                let file: File = file;
                if let (Ok(a), Ok(b)) = (file.metadata(), fs::symlink_metadata(&path))
                    && a.dev() == b.dev()
                    && a.ino() == b.ino()
                {
                    let _ = fs::remove_file(path);
                }
            }
            return Err(e.error.into());
        } else {
            installed.push((File::open(&dest)?, dest))
        }
    }
    Ok(docs.len())
}
pub fn run(root: &Path, en: bool) -> Result<usize> {
    let lock = File::open(root)?;
    flock(&lock, FlockOperation::NonBlockingLockExclusive)?;
    check(root)?;
    let work = tempfile::tempdir()?;
    let stage = work.path().canonicalize()?;
    let schema = stage.join("schema.json");
    let output = stage.join("inventory.json");
    fs::write(&schema, include_str!("inventory.json"))?;
    let prompt = format!(
        "{}{}",
        include_str!("inventory.txt"),
        if en {
            "Write in English. Start behavior with 'The system SHALL'."
        } else {
            "Escribe en español. Empieza cada behavior por 'El sistema DEBE (MUST)'."
        }
    );
    let status = Command::new("codex")
        .current_dir(root)
        .env_clear()
        .envs(std::env::vars_os().filter(|(k, _)| crate::shell::allowed(&k.to_string_lossy())))
        .args([
            "--no-daemon",
            "exec",
            "--sandbox",
            "read-only",
            "--ephemeral",
            "--skip-git-repo-check",
            "--output-schema",
        ])
        .arg(schema)
        .arg("--output-last-message")
        .arg(&output)
        .arg(prompt)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status()?;
    if !status.success() {
        return Err(format!("Codex · {status}").into());
    }
    install(root, &stage, &serde_json::from_slice(&fs::read(output)?)?)
}
