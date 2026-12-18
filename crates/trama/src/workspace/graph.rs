use crate::{branches::Branch, status::Remote};
use std::{
    collections::HashMap,
    path::{Path, PathBuf},
};
use trama_core::git;

pub(super) fn base_ref(db: &rusqlite::Connection, path: &Path) -> trama_storage::Result<String> {
    use rusqlite::OptionalExtension;
    Ok(db
        .query_row(
            "SELECT ref FROM project_bases WHERE project=?",
            [path.to_str()],
            |r| r.get::<_, String>(0),
        )
        .optional()?
        .filter(|v| !v.is_empty())
        .or_else(|| git::current(path))
        .unwrap_or_default())
}

fn revision(path: &Path, reference: &str) -> Option<String> {
    crate::base::run(path, &["show-ref", "--verify", "--hash", "--", reference]).ok()
}

#[derive(Default, PartialEq)]
pub(crate) struct Graph {
    pub(super) stale: bool,
    pub base: String,
    pub links: HashMap<PathBuf, Link>,
}

#[derive(Default, PartialEq)]
pub(crate) struct Link {
    pub name: String,
    pub source: String,
    pub verified: bool,
    pub integrated: Option<bool>,
    // Validar fusiona en la rama local de origen, aunque cambie la base seleccionada.
    pub merged_into_origin: bool,
}

impl Graph {
    // Solo en el trabajador del catálogo. La base de una PR puede ser otra.
    pub fn resolve(
        &mut self,
        path: &Path,
        branches: &[Branch],
        remote: &Remote,
        states: &HashMap<&str, crate::status::LocalState>,
    ) {
        let target = revision(path, &self.base);
        let by_name: HashMap<_, _> = branches.iter().map(|b| (&b.name, b)).collect();
        for link in self.links.values_mut() {
            let branch = by_name[&link.name];
            let Some(local) = states.get(branch.name.as_str()) else {
                continue;
            };
            let head = &local.head;
            // La referencia registrada y el punto de partida deben coincidir en ambos historiales.
            link.verified = !link.source.is_empty()
                && git::ancestor(&branch.root, &branch.base, head) == Some(true)
                && revision(path, &link.source)
                    .is_some_and(|source| git::ancestor(path, &branch.base, &source) == Some(true));
            link.integrated = if local.pending || head == &branch.base {
                Some(false)
            } else {
                target.as_ref().and_then(|oid| {
                    if remote.merged(branch, head, oid) {
                        Some(true)
                    } else {
                        git::ancestor(&branch.root, head, oid)
                    }
                })
            };
            link.merged_into_origin = link.verified && local.merged;
            if git::local_state(&branch.root, &branch.name)
                .is_none_or(|(current, dirty)| current != *head || dirty != local.dirty)
            {
                self.stale = true;
            }
        }
        if revision(path, &self.base) != target {
            self.stale = true;
        }
    }

    pub fn associate(&mut self, key: PathBuf, branch: &Branch) {
        self.links.insert(
            key,
            Link {
                name: branch.name.clone(),
                source: branch.source.clone(),
                verified: false,
                ..Default::default()
            },
        );
    }
}

#[test]
fn associations_follow_keys_across_refresh() -> trama_storage::Result<()> {
    use std::fs;
    let tmp = tempfile::tempdir()?;
    let project = tmp.path().join("project");
    let archive = tmp.path().join("archive");
    let copy = tmp.path().join("copy");
    let mut profile = trama_storage::Profile::open(&tmp.path().join("data"))?;
    for (root, path) in [
        (&project, "specs/azul/spec.md"),
        (&archive, "changes/archive/2026-01-01-azul/proposal.md"),
        (&project, "changes/nueva/proposal.md"),
        (&copy, "changes/nueva/proposal.md"),
    ] {
        let file = root.join("openspec").join(path);
        fs::create_dir_all(file.parent().unwrap())?;
        fs::write(file, "test")?;
    }
    for (name, origin, folder) in [
        ("azul", "changes/azul", archive),
        ("nueva", "changes/nueva", copy),
    ] {
        profile.transaction(|tx| {
            tx.execute(
                "INSERT INTO branches(name,project,origin,folder) VALUES(?,?,?,?)",
                rusqlite::params![name, project.to_str(), origin, folder.to_str()],
            )?;
            Ok(())
        })?;
        let (entries, _, graph) = super::snapshot(
            &project,
            &profile.home.join("trama.db"),
            "",
            &Default::default(),
            &Default::default(),
            true,
        )?;
        assert_eq!(entries.len(), 3);
        for entry in entries {
            let association = graph.links.get(&entry.key).map(|link| link.name.as_str());
            match entry.kind {
                trama_core::catalog::Kind::Archive => assert_eq!(association, Some("azul")),
                trama_core::catalog::Kind::Spec => assert_eq!(association, None),
                _ => assert_eq!(association, (name == "nueva").then_some("nueva")),
            }
        }
    }
    Ok(())
}

#[test]
fn selected_base_and_exact_merge() -> trama_storage::Result<()> {
    use crate::base::run;
    let tmp = tempfile::tempdir()?;
    let root = tmp.path().join("repo");
    std::fs::create_dir_all(root.join("openspec/changes/b"))?;
    std::fs::write(root.join("openspec/changes/b/proposal.md"), "# B")?;
    let git = |args: &[&str]| run(&root, args);
    git(&["init", "-b", "spec/b"])?;
    git(&["config", "user.name", "Test"])?;
    git(&["config", "user.email", "test@example.org"])?;
    git(&["remote", "add", "origin", root.to_str().unwrap()])?;
    git(&["add", "."])?;
    git(&["commit", "-m", "base"])?;
    git(&["branch", "develop"])?;
    let base = git(&["rev-parse", "HEAD"])?;
    git(&["commit", "--allow-empty", "-m", "B"])?;
    git(&["branch", "main"])?;
    let head = git(&["rev-parse", "HEAD"])?;
    let merge = git(&["commit-tree", "HEAD^{tree}", "-p", &base, "-m", "squash"])?;
    let remote = Remote::confirmed(
        root.display().to_string(),
        "spec/b".into(),
        head,
        merge.clone(),
    );
    let mut profile = trama_storage::Profile::open(&tmp.path().join("data"))?;
    profile.transaction(|tx|{
        tx.execute("INSERT INTO branches(name,project,origin,folder,base) VALUES('spec/b',?1,'changes/b',?1,?2)",rusqlite::params![root.to_str(),base])?;
        Ok(())
    })?;
    let db = profile.home.join("trama.db");
    let conn = rusqlite::Connection::open(&db)?;
    let read = |reference: &str| -> trama_storage::Result<_> {
        conn.execute(
            "INSERT OR REPLACE INTO project_bases(project,ref) VALUES(?,?)",
            [root.to_str(), Some(reference)],
        )?;
        super::snapshot(&root, &db, "", &remote, &Default::default(), true)
    };
    let key = root.join("openspec/changes/b");
    conn.execute(
        "INSERT INTO branch_origins(project,name,ref) VALUES(?,'spec/b','refs/heads/develop')",
        [root.to_str()],
    )?;
    let late = read("refs/heads/main")?;
    assert!(late.2.links[&key].verified);
    assert_eq!(late.2.links[&key].integrated, Some(true));
    assert!(!late.2.links[&key].merged_into_origin);
    git(&["branch", "-f", "develop", "HEAD"])?;
    let nested = read("refs/heads/missing")?;
    assert!(nested.2.links[&key].merged_into_origin);
    assert_eq!(nested.2.links[&key].integrated, None);
    // Las copias creadas por Trama contienen auxiliares de OpenSpec sin seguimiento.
    conn.execute(
        r#"UPDATE branches SET tree=folder, generated='["openspec/.gitkeep"]' WHERE name='spec/b'"#,
        [],
    )?;
    std::fs::write(root.join("openspec/.gitkeep"), "")?;
    let generated = read("refs/heads/develop")?;
    assert!(generated.0[0].git.as_ref().unwrap().local_merged);
    assert!(generated.2.links[&key].merged_into_origin);
    assert_eq!(generated.2.links[&key].integrated, Some(true));
    let pending = root.join("new-work.txt");
    std::fs::write(&pending, "work")?;
    let edited = read("refs/heads/develop")?;
    assert!(!edited.0[0].git.as_ref().unwrap().local_merged);
    assert!(!edited.2.links[&key].merged_into_origin);
    assert_eq!(edited.2.links[&key].integrated, Some(false));
    std::fs::remove_file(pending)?;
    std::fs::remove_file(root.join("openspec/.gitkeep"))?;
    git(&["branch", "-f", "develop", &base])?;
    let develop = read("refs/heads/develop")?;
    assert_eq!(develop.2.links[&key].integrated, Some(false));
    assert!(develop.0 == late.0);
    assert!(develop.0[0].git.as_ref().unwrap().synced);
    let mut app = super::Workspace::new(profile, root.clone())?;
    app.open(root.clone())?;
    let mut tab = app.tabs[0].borrow_mut();
    tab.loading = Some(std::thread::spawn(move || Ok(late)));
    tab.reload();
    assert!(tab.loading.is_none());
    tab.graph = develop.2;
    tab.poll_snapshot(true);
    assert_eq!(tab.graph.links[&key].integrated, Some(false));
    git(&["branch", "-f", "main", &merge])?;
    assert_eq!(
        read("refs/heads/main")?.2.links[&key].integrated,
        Some(true)
    );
    git(&["commit", "--allow-empty", "-m", "later"])?;
    assert_eq!(
        read("refs/heads/main")?.2.links[&key].integrated,
        Some(false)
    );
    std::fs::write(
        root.join(".git/shallow"),
        git(&["rev-parse", "HEAD"])? + "\n",
    )?;
    assert_eq!(read("refs/heads/main")?.2.links[&key].integrated, None);
    Ok(())
}
