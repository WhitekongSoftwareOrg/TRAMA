"""Check and fast-forward only the project's selected base."""
from dataclasses import dataclass
import uuid

from .repository import GitError, git, root


@dataclass(frozen=True)
class Base:
    ref: str
    oid: str
    remote: str
    source: str

    @property
    def local(self):
        return self.ref.startswith("refs/heads/")


@dataclass(frozen=True)
class Status:
    ahead: int = 0
    behind: int = 0
    error: str = ""

    @property
    def message(self):
        if self.error:
            return self.error
        if self.ahead and self.behind:
            return "La base y el remoto han divergido. Revisa los commits en Git."
        if self.ahead:
            return "La base tiene commits locales por delante del remoto."
        if self.behind:
            return "Actualizaciones disponibles para la base."
        return "La base está al día."


def resolve(project, selected):
    ref = selected or git(project, "symbolic-ref", "-q", "HEAD", optional=True)
    if not ref.startswith(("refs/heads/", "refs/remotes/")) or git(
            project, "symbolic-ref", "-q", ref, optional=True):
        raise GitError("Selecciona una rama base válida.")
    oid = git(project, "show-ref", "--verify", "--hash", "--", ref, optional=True)
    if not oid:
        raise GitError("La rama base no existe o aún no tiene commits.")
    names = git(project, "remote").splitlines()
    if ref.startswith("refs/heads/"):
        name = ref.removeprefix("refs/heads/")
        default = "origin" if "origin" in names else names[0] if len(names) == 1 else ""
        target = git(project, "config", "--get", f"branch.{name}.remote", optional=True) or default
        source = git(project, "config", "--get-all", f"branch.{name}.merge", optional=True) or ref
    else:
        path = ref.removeprefix("refs/remotes/")
        target = max((n for n in names if path.startswith(n + "/")), key=len, default="")
        name = path[len(target) + 1:]
        source = "refs/heads/" + name
    if target not in names or target.startswith("-"):
        raise GitError("Configura el remoto de seguimiento de la base.")
    if not source.startswith("refs/heads/") or git(
            project, "check-ref-format", "--normalize", source, optional=True) != source:
        raise GitError("Selecciona una rama base válida.")
    if name.startswith("spec/") or source.startswith("refs/heads/spec/"):
        raise GitError("Elige una base distinta de las ramas de especificación.")
    return Base(ref, oid, target, source)


def fetch(project, base, apply):
    # Explicit, short-lived ref: even a selected origin/main must wait for the click.
    temp = "refs/trama/fetch/" + uuid.uuid4().hex
    refmap = ""
    if apply and base.local:
        # Refresh only the matching tracking ref, so git status stays accurate.
        tracking = f"refs/remotes/{base.remote}/{base.source.removeprefix('refs/heads/')}"
        if not git(project, "symbolic-ref", "-q", tracking, optional=True):
            refmap = f"{base.source}:{tracking}"
    try:
        git(project, "fetch", "--no-tags", "--no-prune", "--no-write-fetch-head",
            "--no-recurse-submodules", "--refmap=" + refmap, "--", base.remote,
            f"{base.source}:{temp}", timeout=30)
        return git(project, "show-ref", "--verify", "--hash", "--", temp)
    finally:
        git(project, "update-ref", "-d", temp, optional=True)


def advance(project, base, tip):
    repo = root(project)
    if not repo:
        raise GitError("Selecciona una rama base válida.")
    active = git(repo, "symbolic-ref", "-q", "HEAD", optional=True)
    if active == base.ref:
        if git(repo, "status", "--porcelain", "--untracked-files=normal", "--ignore-submodules=none"):
            raise GitError("Hay cambios locales en la base. Revísalos antes de actualizar.")
        git_dir = repo / git(repo, "rev-parse", "--git-dir")
        markers = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply", "sequencer")
        if any((git_dir / marker).exists() for marker in markers):
            raise GitError("Termina la operación de Git en curso antes de actualizar.")
        if git(repo, "symbolic-ref", "-q", "HEAD", optional=True) != base.ref or git(repo, "rev-parse", "HEAD") != base.oid:
            raise GitError("La base ha cambiado. Vuelve a comprobarla.")
        git(repo, "-c", "submodule.recurse=false", "merge", "--ff-only", "--no-squash", "--no-autostash",
            "--no-overwrite-ignore", tip, timeout=90)
    else:
        if base.local:
            trees = git(repo, "worktree", "list", "--porcelain", "-z").split("\0")
            if "branch " + base.ref in trees:
                raise GitError("La base está abierta en otra copia de trabajo.")
        git(repo, "update-ref", "--no-deref", "-m", "Trama: fast-forward", base.ref, tip, base.oid)


def sync(project, selected, *, apply=False, checkout=None):
    base = resolve(project, selected)
    if not selected and checkout and base.ref != "refs/heads/" + checkout:
        raise GitError("La base ha cambiado. Vuelve a comprobarla.")
    tip = fetch(project, base, apply)
    if resolve(project, selected) != base:
        raise GitError("La base ha cambiado. Vuelve a comprobarla.")
    counts = git(project, "--no-lazy-fetch", "rev-list", "--left-right", "--count", f"{base.oid}...{tip}")
    status = Status(*map(int, counts.split()))
    if apply and status.behind and not status.ahead:
        advance(project, base, tip)
    return status
