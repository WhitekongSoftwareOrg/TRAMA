//! Lectura de objetos locales, incluso en clones sin árbol de trabajo.
use crate::catalog::{Document, Entry, Kind};
use std::collections::BTreeMap;
use std::io::{self, BufRead, BufReader, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

pub fn git(root: &Path) -> Command {
    let mut command = Command::new("git");
    command
        .args(["--no-lazy-fetch", "--no-optional-locks", "-C"])
        .arg(root);
    for key in [
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
    ] {
        command.env_remove(key);
    }
    command
}

fn read(root: &Path, args: &[&str]) -> Option<String> {
    let out = git(root).args(args).output().ok()?;
    out.status
        .success()
        .then(|| String::from_utf8_lossy(&out.stdout).trim_end().to_owned())
}

pub fn dirty(root: &Path, branch: &str, head: &str) -> Option<bool> {
    if read(root, &["symbolic-ref", "-q", "HEAD"])? != format!("refs/heads/{branch}")
        || read(root, &["rev-parse", "HEAD"])? != head
    {
        return None;
    }
    Some(
        !read(
            root,
            &[
                "-c",
                "core.fsmonitor=false",
                "status",
                "--porcelain=v1",
                "--untracked-files=normal",
                "--ignore-submodules=all",
            ],
        )?
        .is_empty(),
    )
}

pub fn ancestor(root: &Path, head: &str, base: &str) -> Option<bool> {
    if ![head, base]
        .iter()
        .all(|v| matches!(v.len(), 40 | 64) && v.bytes().all(|c| c.is_ascii_hexdigit()))
    {
        return None;
    }
    let common = read(root, &["merge-base", head, base])?;
    if common == head {
        Some(true)
    } else if read(root, &["rev-parse", "--is-shallow-repository"])?.as_str() == "false" {
        Some(false)
    } else {
        None
    }
}

#[derive(Default, PartialEq)]
pub struct History {
    pub base: String,
    pub refs: Vec<String>,
    pub branches: BTreeMap<String, Option<bool>>,
    pub graph: String,
    pub revision: Option<String>,
}

pub fn short(name: &str) -> &str {
    name.strip_prefix("refs/heads/")
        .or_else(|| name.strip_prefix("refs/remotes/"))
        .unwrap_or(name)
}

pub fn history(root: &Path, selected: &str, trees: &BTreeMap<String, PathBuf>) -> Option<History> {
    let base = if selected.is_empty() {
        read(root, &["symbolic-ref", "-q", "HEAD"]).unwrap_or_else(|| "HEAD".into())
    } else {
        selected.to_owned()
    };
    let raw = read(
        root,
        &[
            "for-each-ref",
            "--format=%(refname) %(objectname) %(symref)",
            "refs/heads",
            "refs/remotes",
        ],
    )?;
    let mut refs = vec![];
    let mut heads = BTreeMap::new();
    for row in raw.lines() {
        let mut parts = row.split_whitespace();
        let name = parts.next()?;
        let hash = parts.next()?;
        if parts.next().is_some() {
            continue;
        }
        refs.push(name.to_owned());
        if let Some(name) = name.strip_prefix("refs/heads/") {
            heads.insert(name.to_owned(), hash.to_owned());
        }
    }
    let revision = if refs.contains(&base) || base == "HEAD" {
        read(
            root,
            &[
                "rev-parse",
                "--verify",
                "--end-of-options",
                &format!("{base}^{{commit}}"),
            ],
        )
    } else {
        None
    };
    if revision.is_none() && heads.is_empty() {
        return None;
    }
    let mut branches = BTreeMap::new();
    for (name, head) in heads {
        let integrated = revision.as_ref().and_then(|target| {
            if let Some(tree) = trees.get(&name)
                && dirty(tree, &name, &head)?
            {
                return Some(false);
            }
            ancestor(root, &head, target)
        });
        branches.insert(name, integrated);
    }
    let mut args = vec![
        "log",
        "--graph",
        "--oneline",
        "--no-color",
        "--decorate=short",
        "--simplify-by-decoration",
        "--branches",
    ];
    if let Some(hash) = &revision {
        args.push(hash)
    }
    args.push("--");
    let graph = read(root, &args).unwrap_or_default();
    Some(History {
        base,
        refs,
        branches,
        graph,
        revision,
    })
}

fn key(path: &str) -> Option<(u8, PathBuf)> {
    let relative = path.strip_prefix("openspec/")?;
    let (kind, prefix, rest) = if let Some(rest) = relative.strip_prefix("changes/archive/") {
        (1, "openspec/changes/archive", rest)
    } else if let Some(rest) = relative.strip_prefix("changes/") {
        (0, "openspec/changes", rest)
    } else {
        let name = relative.strip_prefix("specs/")?.strip_suffix("/spec.md")?;
        return Some((2, Path::new("openspec/specs").join(name)));
    };
    let (name, file) = rest.split_once('/')?;
    if name.starts_with('.')
        || !(matches!(file, "proposal.md" | "design.md" | "tasks.md")
            || (file.starts_with("specs/") && file.ends_with("/spec.md")))
    {
        return None;
    }
    Some((kind, Path::new(prefix).join(name)))
}

pub fn snapshot(project: &Path, reference: &str) -> io::Result<Vec<Entry>> {
    let out = git(project)
        .args([
            "rev-parse",
            "--verify",
            "--end-of-options",
            &format!("{reference}^{{commit}}"),
        ])
        .output()?;
    if !out.status.success() {
        return Err(io::Error::new(io::ErrorKind::NotFound, "Git"));
    }
    let rev = String::from_utf8_lossy(&out.stdout);
    let out = git(project)
        .args(["ls-tree", "-rzl", rev.trim(), "--", "openspec/"])
        .output()?;
    if !out.status.success() {
        return Err(io::Error::other("Git ls-tree"));
    }
    let mut groups = BTreeMap::<(u8, PathBuf), Vec<Document>>::new();
    let mut child = git(project)
        .args(["cat-file", "--batch"])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()?;
    let mut input = child.stdin.take().unwrap();
    let mut reader = BufReader::new(child.stdout.take().unwrap());
    let result = (|| -> io::Result<()> {
        for record in out.stdout.split(|&b| b == 0) {
            let Ok(record) = std::str::from_utf8(record) else {
                continue;
            };
            let Some((meta, path)) = record.split_once('\t') else {
                continue;
            };
            let Some(group) = key(path) else { continue };
            let fields: Vec<_> = meta.split_whitespace().collect();
            let [mode, "blob", oid, size] = fields.as_slice() else {
                continue;
            };
            if !matches!(*mode, "100644" | "100755") {
                continue;
            }
            let docs = groups.entry(group).or_default();
            let Ok(size) = size.parse::<usize>() else {
                continue;
            };
            if size > 500_000 {
                continue;
            }
            writeln!(input, "{oid}")?;
            let mut line = String::new();
            reader.read_line(&mut line)?;
            if line != format!("{oid} blob {size}\n") {
                continue;
            }
            let mut bytes = vec![0; size + 1];
            reader.read_exact(&mut bytes)?;
            docs.push(Document {
                path: project.join(path),
                text: String::from_utf8_lossy(&bytes[..size]).into_owned(),
                revision: Some(rev.trim().to_owned()),
            });
        }
        Ok(())
    })();
    drop(input);
    drop(reader);
    let status = child.wait()?;
    result?;
    if !status.success() {
        return Err(io::Error::other("Git cat-file"));
    }
    let mut entries = Vec::new();
    for ((id, key), mut documents) in groups {
        let kind = [Kind::Change, Kind::Archive, Kind::Spec][id as usize];
        let name = key.file_name().unwrap().to_string_lossy();
        let title = match kind {
            Kind::Spec => key
                .strip_prefix("openspec/specs")
                .unwrap()
                .display()
                .to_string(),
            Kind::Archive => crate::catalog::archive_title(&name).to_owned(),
            Kind::Change | Kind::Draft => name.into_owned(),
        };
        documents.sort_by_key(|doc| match doc.path.file_name().unwrap().to_str() {
            Some("proposal.md") => 0,
            Some("design.md") => 1,
            Some("tasks.md") => 2,
            _ => 3,
        });
        entries.push(Entry::new(project.join(key), kind, title, documents));
    }
    let from = entries.partition_point(|e| e.kind == Kind::Change);
    let to = entries.partition_point(|e| e.kind != Kind::Spec);
    entries[from..to].reverse();
    Ok(entries)
}

/// La copia gestionada debe seguir en la rama que se registró.
pub fn local_state(root: &Path, branch: &str) -> Option<(String, bool)> {
    let head = read(root, &["rev-parse", "HEAD"])?;
    let modified = dirty(root, branch, &head)?;
    Some((head, modified))
}
pub fn origin(root: &Path) -> Option<String> {
    read(root, &["remote", "get-url", "origin"])
}
pub fn local_heads(root: &Path) -> Option<BTreeMap<String, String>> {
    let raw = read(
        root,
        &[
            "for-each-ref",
            "--format=%(refname:strip=2) %(objectname)",
            "refs/heads",
        ],
    )?;
    raw.lines()
        .map(|line| {
            line.split_once(' ')
                .map(|(k, v)| (k.to_owned(), v.to_owned()))
        })
        .collect()
}
pub fn current(root: &Path) -> Option<String> {
    read(root, &["symbolic-ref", "-q", "HEAD"])
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn read_without_checkout() -> io::Result<()> {
        let project = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        if !project.join(".git").exists() {
            return Ok(());
        }
        let before = git(&project).args(["rev-parse", "HEAD"]).output()?.stdout;
        let refs = git(&project)
            .args(["for-each-ref", "--format=%(refname)", "refs/heads"])
            .output()?;
        let refs = String::from_utf8_lossy(&refs.stdout);
        let reference = refs
            .lines()
            .find(|r| *r == "refs/heads/main")
            .unwrap_or("HEAD");
        let inspect = || {
            let refs = read(&project, &["show-ref"]);
            let index = read(&project, &["rev-parse", "--git-path", "index"]).unwrap();
            (refs, std::fs::read(project.join(index)).ok())
        };
        let state = inspect();
        let tree = history(&project, reference, &BTreeMap::new()).unwrap();
        assert_eq!(tree.base, reference);
        if reference != "HEAD" {
            assert_eq!(tree.branches["main"], Some(true))
        }
        assert!(!tree.graph.is_empty());
        let entries = snapshot(&project, reference)?;
        assert_eq!(state, inspect());
        let projects = entries
            .iter()
            .find(|e| e.kind == Kind::Spec && e.title == "proyectos")
            .unwrap();
        assert!(projects.documents[0].revision.is_some());
        assert!(projects.documents[0].text.contains("### Requirement:"));
        assert_eq!(
            before,
            git(&project).args(["rev-parse", "HEAD"]).output()?.stdout
        );
        Ok(())
    }
}
