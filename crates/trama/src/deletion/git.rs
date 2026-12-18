//! Plan vinculado a los objetos revisados. Nunca se publica el índice del usuario.
use super::*;
use crate::{
    base::{remote, run},
    branches::Branch,
    publication::destination,
};
use trama_core::git::{self, current};

const MAIN: &str = "refs/heads/main";
#[derive(PartialEq)]
pub(super) struct Plan {
    main: String,
    path: String,
    publish: bool,
    remote: Option<(String, String)>,
    branch: Option<(String, String)>,
    remote_tip: Option<String>,
    primary: Option<(Chain, Node)>,
}

fn oid(root: &Path, reference: &str) -> Result<Option<String>> {
    let refs = run(
        root,
        &[
            "for-each-ref",
            "--format=%(refname) %(objectname)",
            reference,
        ],
    )?;
    Ok(refs
        .lines()
        .filter_map(|s| s.split_once(' '))
        .find(|(r, _)| *r == reference)
        .map(|(_, id)| id.to_owned()))
}
fn clean(root: &Path) -> Result<bool> {
    Ok(run(
        root,
        &[
            "status",
            "--porcelain",
            "--untracked-files=no",
            "--ignore-submodules=none",
        ],
    )?
    .is_empty())
}

impl Plan {
    pub fn prepare(
        p: &Project,
        branch: Option<&Branch>,
        target: Option<&Path>,
    ) -> Result<Option<Self>> {
        let project = &p.path;
        let root = p.editor_root();
        if !project.join(".git").try_exists()? && !root.join(".git").try_exists()? {
            return Ok(None);
        }
        let invalid = p.tr(
            "Comprueba la rama, la copia y la base main antes de borrar.",
            "Check the branch, worktree and main base before deleting.",
        );
        if run(project, &["rev-parse", "--show-toplevel"])? != project.to_string_lossy() {
            return Err(invalid.into());
        }
        let main = oid(project, MAIN)?.unwrap_or_default();
        let path = match target {
            Some(t) => t
                .strip_prefix(root)?
                .to_str()
                .ok_or_else(changed)?
                .to_owned(),
            None => String::new(),
        };
        let publish = !main.is_empty()
            && !path.is_empty()
            && !run(
                project,
                &["--literal-pathspecs", "ls-tree", &main, "--", &path],
            )?
            .is_empty();
        let mut primary = None;
        let dirty = p.tr(
            "Hay modificaciones locales. Guarda o integra el trabajo pendiente antes de borrar.",
            "Local changes found. Save or integrate pending work before deleting.",
        );
        if publish {
            if current(project).as_deref() != Some(MAIN) {
                return Err(p.tr("La especificación está en main. Abre main en el proyecto para revisar la subida.","Specification on main. Open main in the project to review the push.").into());
            }
            if !clean(project)?
                || !run(
                    project,
                    &["--literal-pathspecs", "ls-files", "--others", "--", &path],
                )?
                .is_empty()
            {
                return Err(dirty.into());
            }
            if project != root {
                let t = project.join(&path);
                let (parent, chain) = directory(project, &t)?;
                primary = Some((
                    chain,
                    Node::capture(&parent, t.file_name().ok_or_else(changed)?)?,
                ));
            }
        }
        let mut remote_tip = None;
        let mut remote_info = None;
        let mut local = None;
        if publish || branch.is_some() {
            if let Some(name) = remote(project) {
                let url = destination(project, &name)?;
                if let Some(b) = branch {
                    remote_tip = oid(project, &format!("refs/remotes/{name}/{}", b.name))?;
                }
                if publish || remote_tip.is_some() {
                    remote_info = Some((name, url))
                }
            } else if publish {
                return Err(p.tr("La especificación está en main. Configura un remoto para publicar el borrado.","Specification on main. Configure a remote to publish deletion.").into());
            }
        }
        if let Some(b) = branch {
            let reference = format!("refs/heads/{}", b.name);
            if main.is_empty()
                || !b.name.starts_with("spec/")
                || root == project
                || current(root).as_deref() != Some(reference.as_str())
                || run(root, &["rev-parse", "--show-toplevel"])? != root.to_string_lossy()
                || run(
                    root,
                    &["rev-parse", "--path-format=absolute", "--git-common-dir"],
                )? != run(
                    project,
                    &["rev-parse", "--path-format=absolute", "--git-common-dir"],
                )?
                || run(project, &["worktree", "list", "--porcelain"])?
                    .lines()
                    .filter(|l| *l == format!("branch {reference}"))
                    .count()
                    != 1
            {
                return Err(invalid.into());
            }
            if !clean(root)? {
                return Err(dirty.into());
            }
            let head = run(root, &["rev-parse", "HEAD"])?;
            if remote_tip
                .as_ref()
                .is_some_and(|id| git::ancestor(project, id, &head) != Some(true))
            {
                return Err(p
                    .tr(
                        "La rama remota tiene trabajo sin integrar.",
                        "Remote branch contains unmerged work.",
                    )
                    .into());
            }
            if git::ancestor(project, &head, &main) != Some(true) {
                // Solo se permiten commits exclusivos limitados al destino confirmado.
                let range = format!("{main}..{head}");
                if path.is_empty()
                    || git::ancestor(project, &head, &main).is_none()
                    || !run(
                        project,
                        &[
                            "log",
                            "-1",
                            "--format=%H",
                            "--full-history",
                            &range,
                            "--",
                            &format!(":(exclude,literal){path}"),
                        ],
                    )?
                    .is_empty()
                {
                    return Err(p.tr("La rama contiene desarrollo sin integrar en main. Integra los commits antes de borrar.","Branch contains work outside main. Merge the commits before deleting.").into());
                }
            }
            local = Some((reference, head));
        }
        Ok(Some(Self {
            main,
            path,
            publish,
            remote: remote_info,
            branch: local,
            remote_tip,
            primary,
        }))
    }

    pub fn describe(&self, p: &Project, detail: &mut String) {
        if self.publish {
            detail.push_str(p.tr(
                "\n⚠ Se creará un commit y se subirá a main únicamente el borrado de ",
                "\n⚠ A commit will be pushed to main deleting only ",
            ));
            detail.push_str(&self.path);
        }
        if let Some((name, _)) = &self.remote {
            detail.push_str(p.tr("\nRemoto · ", "\nRemote · "));
            detail.push_str(name);
            if self.remote_tip.is_some() {
                detail.push_str(p.tr(
                    " · También se eliminará la rama remota asociada.",
                    " · The associated remote branch will also be deleted.",
                ))
            }
        }
    }
    pub fn publishes(&self) -> bool {
        self.publish
    }
    fn commit(&self, project: &Path) -> Result<String> {
        let dir = tempfile::tempdir()?;
        let index = dir.path().join("index");
        let isolated = |args: &[&str]| -> Result<String> {
            let out = git::git(project)
                .env("GIT_INDEX_FILE", &index)
                .args(args)
                .output()?;
            if !out.status.success() {
                return Err("Git · index".into());
            }
            Ok(String::from_utf8(out.stdout)?.trim().to_owned())
        };
        isolated(&["read-tree", &self.main])?;
        isolated(&[
            "--literal-pathspecs",
            "rm",
            "-r",
            "--cached",
            "-q",
            "--",
            &self.path,
        ])?;
        let tree = isolated(&["write-tree"])?;
        run(
            project,
            &[
                "commit-tree",
                &tree,
                "-p",
                &self.main,
                "-m",
                &format!("Retirar {}", self.path),
            ],
        )
    }
    pub fn push(&self, project: &Path, en: bool) -> Result<()> {
        let Some((name, _)) = &self.remote else {
            return Ok(());
        };
        let tr = |es, en_text| if en { en_text } else { es };
        let mut args = vec![
            "push",
            "--atomic",
            "--no-follow-tags",
            "--recurse-submodules=no",
        ];
        let lease = format!("--force-with-lease={MAIN}:{}", self.main);
        let mut refs = vec![];
        let new = if self.publish {
            let commit = self.commit(project)?;
            args.push(&lease);
            refs.push(format!("{commit}:{MAIN}"));
            Some(commit)
        } else {
            None
        };
        let branch_lease;
        if let (Some((reference, _)), Some(tip)) = (&self.branch, &self.remote_tip) {
            branch_lease = format!("--force-with-lease={reference}:{tip}");
            args.push(&branch_lease);
            refs.push(format!(":{reference}"));
        }
        args.push(name);
        args.extend(refs.iter().map(String::as_str));
        run(project,&args).map_err(|_|tr("No se pudo confirmar la subida. Comprueba el remoto y sincroniza main. Se conserva la rama local.","Push not confirmed. Check the remote and sync main. Local branch kept."))?;
        if let Some(commit) = new {
            let partial = tr(
                "Publicado en main. No se pudo actualizar la copia local. Sincroniza antes de continuar.",
                "Published to main. Local update failed. Sync before continuing.",
            );
            if current(project).as_deref() != Some(MAIN)
                || run(project, &["rev-parse", "HEAD"])? != self.main
                || !clean(project)?
            {
                return Err(partial.into());
            }
            run(project, &["merge", "--ff-only", "--no-edit", &commit]).map_err(|_| partial)?;
            if project.join(&self.path).try_exists()? {
                return Err(partial.into());
            }
        }
        Ok(())
    }
    pub fn retire(&self, root: &Path) -> Result<()> {
        if let Some((reference, head)) = &self.branch {
            // Desvincular sin checkout conserva incluso archivos ignorados y no rastreados.
            if current(root).as_deref() != Some(reference) {
                return Err(changed().into());
            }
            run(root, &["update-ref", "--no-deref", "HEAD", head, head])?;
            run(root, &["update-ref", "-d", reference, head])?;
        }
        Ok(())
    }
}
