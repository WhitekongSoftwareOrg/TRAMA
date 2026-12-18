use super::*;
use crate::{Workspace, base::run};
use std::fs;

const DOC: &str = "openspec/changes/azul/proposal.md";
struct Repo {
    _tmp: tempfile::TempDir,
    main: PathBuf,
    copy: PathBuf,
    remote: PathBuf,
    app: Workspace,
}
impl Repo {
    fn new() -> Result<Self> {
        let tmp = tempfile::tempdir()?;
        let root = tmp.path();
        let main = root.join("app");
        let copy = root.join("copy");
        let remote = root.join("remote.git");
        fs::create_dir_all(main.join(DOC).parent().unwrap())?;
        fs::write(main.join(DOC), "proposal")?;
        fs::write(main.join("code.rs"), "development")?;
        run(&main, &["init", "-b", "main"])?;
        run(&main, &["config", "user.email", "test@example.org"])?;
        run(&main, &["config", "user.name", "Test"])?;
        run(&main, &["config", "commit.gpgsign", "false"])?;
        run(&main, &["add", "."])?;
        run(&main, &["commit", "-m", "initial"])?;
        run(root, &["init", "--bare", "-b", "main", "remote.git"])?;
        run(
            &main,
            &["remote", "add", "origin", remote.to_str().unwrap()],
        )?;
        run(
            &main,
            &["worktree", "add", "-b", "spec/test", copy.to_str().unwrap()],
        )?;
        run(&main, &["push", "origin", "main", "spec/test"])?;
        fs::write(copy.join("local"), "keep")?;
        let mut profile = trama_storage::Profile::open(&root.join("profile"))?;
        profile.transaction(|tx|{
            tx.execute("INSERT INTO branches(name,project,origin,folder) VALUES ('spec/test',?,'changes/azul',?)",[main.to_str(),copy.to_str()])?;
            Ok(())
        })?;
        let mut app = Workspace::new(profile, main.clone())?;
        app.open(main.clone())?;
        Ok(Self {
            _tmp: tmp,
            main,
            copy,
            remote,
            app,
        })
    }
}
#[test]
fn push_docs_only_and_retire_integrated_branch() -> Result<()> {
    let repo = Repo::new()?;
    let mut p = repo.app.tabs[0].borrow_mut();
    let before = run(&repo.main, &["rev-parse", "HEAD"])?;
    let req = Request::prepare(&p)?;
    assert!(
        req.label().contains("main")
            && req.detail.contains("spec/test")
            && req.detail.contains("origin")
    );
    drop(req);
    assert!(repo.copy.join(DOC).exists());
    assert_eq!(before, run(&repo.remote, &["rev-parse", "main"])?);
    Request::prepare(&p)?.remove(&p)?;
    p.reload();
    assert!(p.catalog.entries.is_empty());
    assert!(!repo.copy.join(DOC).exists() && !repo.main.join(DOC).exists());
    assert_eq!(
        run(&repo.remote, &["diff", "--name-status", &before, "main"])?,
        format!("D\t{DOC}")
    );
    for root in [&repo.main, &repo.remote] {
        assert!(run(root, &["rev-parse", "--verify", "refs/heads/spec/test"]).is_err());
        assert_eq!(run(root, &["show", "main:code.rs"])?, "development");
    }
    assert_eq!(fs::read_to_string(repo.copy.join("local"))?, "keep");
    assert_eq!(
        fs::read_to_string(repo.copy.join("code.rs"))?,
        "development"
    );
    Ok(())
}

#[test]
fn rejected_push_keeps_branch_and_files() -> Result<()> {
    let repo = Repo::new()?;
    let p = repo.app.tabs[0].borrow();
    let req = Request::prepare(&p)?;
    run(&repo.remote, &["config", "receive.denyDeletes", "true"])?;
    assert!(req.remove(&p).is_err());
    for root in [&repo.copy, &repo.main] {
        assert!(root.join(DOC).exists())
    }
    assert_eq!(
        run(&repo.remote, &["show", &format!("main:{DOC}")])?,
        "proposal"
    );
    assert!(
        run(
            &repo.copy,
            &["rev-parse", "--verify", "refs/heads/spec/test"]
        )
        .is_ok()
    );
    Ok(())
}

#[test]
fn protect_code_and_changed_selection() -> Result<()> {
    let repo = Repo::new()?;
    let p = repo.app.tabs[0].borrow();
    let req = Request::prepare(&p)?;
    fs::write(repo.copy.join("code.rs"), "pending")?;
    assert!(req.remove(&p).is_err());
    run(&repo.copy, &["commit", "-am", "exclusive development"])?;
    assert!(Request::prepare(&p).is_err());
    assert_eq!(fs::read_to_string(repo.copy.join("code.rs"))?, "pending");
    assert!(repo.copy.join(DOC).exists());
    Ok(())
}

#[test]
fn ambiguous_draft_preserves_all_candidates() -> Result<()> {
    let repo = Repo::new()?;
    let mut p = repo.app.tabs[0].borrow_mut();
    rusqlite::Connection::open(&p.database)?.execute("UPDATE branches SET origin=''", [])?;
    fs::create_dir_all(repo.copy.join("openspec/changes/otra"))?;
    p.reload();
    let ix = p
        .catalog
        .entries
        .iter()
        .position(|e| e.kind == Kind::Draft)
        .unwrap();
    p.catalog.selected = ix;
    assert!(available(&p));
    let req = Request::prepare(&p)?;
    assert_eq!(req.preserved.len(), 2);
    assert!(req.detail.contains("spec/test"));
    fs::create_dir_all(repo.copy.join("openspec/changes/tercera"))?;
    assert!(req.remove(&p).is_err());
    Request::prepare(&p)?.remove(&p)?;
    p.reload();
    assert!(repo.copy.join(DOC).exists());
    assert!(repo.copy.join("openspec/changes/otra").exists());
    assert!(p.catalog.entries.iter().all(|e| e.kind != Kind::Draft));
    assert!(
        run(
            &repo.main,
            &["rev-parse", "--verify", "refs/heads/spec/test"]
        )
        .is_err()
    );
    Ok(())
}

#[test]
fn remove_draft_without_publishing_other_documents() -> Result<()> {
    let repo = Repo::new()?;
    let mut p = repo.app.tabs[0].borrow_mut();
    rusqlite::Connection::open(&p.database)?
        .execute("UPDATE branches SET origin='changes/empty'", [])?;
    p.reload();
    let pos = p
        .catalog
        .position(&repo.main.join("openspec/branch/spec/test"))
        .unwrap();
    p.catalog.select(pos);
    let req = Request::prepare(&p)?;
    assert!(!req.publishes());
    assert!(req.detail.contains("spec/test"));
    #[cfg(feature = "gpui")]
    req.start(&p)?.join().unwrap()?;
    #[cfg(not(feature = "gpui"))]
    req.remove(&p)?;
    p.reload();
    assert!(p.catalog.entries.iter().all(|e| e.kind != Kind::Draft));
    for root in [&repo.main, &repo.remote] {
        assert!(run(root, &["rev-parse", "--verify", "refs/heads/spec/test"]).is_err());
        assert_eq!(run(root, &["show", &format!("main:{DOC}")])?, "proposal");
    }
    assert!(repo.copy.join("local").exists());
    Ok(())
}

#[test]
fn archive_uses_full_dated_path_and_preserves_siblings() -> Result<()> {
    let tmp = tempfile::tempdir()?;
    let project = tmp.path().join("app");
    let archive = project.join("openspec/changes/archive");
    for name in ["2026-01-01-azul", "2026-01-02-azul"] {
        fs::create_dir_all(archive.join(name))?;
        fs::write(archive.join(name).join("proposal.md"), "archived")?;
    }
    let mut app = Workspace::new(
        trama_storage::Profile::open(&tmp.path().join("profile"))?,
        project.clone(),
    )?;
    app.open(project)?;
    let mut p = app.tabs[0].borrow_mut();
    let pos = p
        .catalog
        .position(&archive.join("2026-01-02-azul"))
        .unwrap();
    p.catalog.select(pos);
    Request::prepare(&p)?.remove(&p)?;
    assert!(!archive.join("2026-01-02-azul").exists());
    assert!(archive.join("2026-01-01-azul/proposal.md").exists());
    Ok(())
}

#[test]
fn remote_main_removed_prevents_deletion() -> Result<()> {
    let repo = Repo::new()?;
    let p = repo.app.tabs[0].borrow();
    let req = Request::prepare(&p)?;
    let id = run(&repo.main, &["rev-parse", "HEAD"])?;
    run(&repo.remote, &["update-ref", "-d", "refs/heads/main", &id])?;
    assert!(req.remove(&p).is_err());
    assert!(repo.main.join(DOC).exists() && repo.copy.join(DOC).exists());
    assert_eq!(
        run(&repo.remote, &["rev-parse", "refs/heads/spec/test"])?,
        id
    );
    Ok(())
}

#[test]
fn branch_with_only_document_commits_is_removable() -> Result<()> {
    let repo = Repo::new()?;
    fs::write(repo.copy.join(DOC), "amended proposal")?;
    run(&repo.copy, &["commit", "-am", "docs only"])?;
    let p = repo.app.tabs[0].borrow();
    Request::prepare(&p)?.remove(&p)?;
    assert!(!repo.main.join(DOC).exists());
    assert_eq!(
        fs::read_to_string(repo.copy.join("code.rs"))?,
        "development"
    );
    Ok(())
}

#[test]
fn current_spec_on_main_leaves_nested_spec_and_index_intact() -> Result<()> {
    let repo = Repo::new()?;
    let dir = repo.main.join("openspec/specs/ventas");
    fs::create_dir_all(dir.join("pagos"))?;
    fs::write(dir.join("spec.md"), "current")?;
    fs::write(dir.join("pagos/spec.md"), "nested")?;
    run(&repo.main, &["add", "openspec/specs"])?;
    run(&repo.main, &["commit", "-m", "specs"])?;
    run(&repo.main, &["push", "origin", "main"])?;
    let mut p = repo.app.tabs[0].borrow_mut();
    p.reload();
    let pos = p.catalog.position(&dir).unwrap();
    p.catalog.select(pos);
    let req = Request::prepare(&p)?;
    assert!(req.publishes());
    fs::write(repo.main.join("code.rs"), "staged")?;
    run(&repo.main, &["add", "code.rs"])?;
    assert!(req.remove(&p).is_err());
    assert_eq!(run(&repo.main, &["show", ":code.rs"])?, "staged");
    run(
        &repo.main,
        &["restore", "--staged", "--worktree", "code.rs"],
    )?;
    Request::prepare(&p)?.remove(&p)?;
    assert!(!dir.join("spec.md").exists());
    assert_eq!(fs::read_to_string(dir.join("pagos/spec.md"))?, "nested");
    assert_eq!(
        run(
            &repo.remote,
            &["show", "main:openspec/specs/ventas/pagos/spec.md"]
        )?,
        "nested"
    );
    assert!(
        run(
            &repo.remote,
            &["rev-parse", "--verify", "refs/heads/spec/test"]
        )
        .is_ok()
    );
    Ok(())
}
