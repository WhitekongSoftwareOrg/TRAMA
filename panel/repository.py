"""Git operations for isolated OpenSpec branches. Never switch the user's checkout."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import subprocess
import uuid
import unicodedata
from urllib.parse import urlsplit

from . import specs


class GitError(RuntimeError):
    pass


class GitHubAuthError(GitError):
    def __init__(self):
        super().__init__("GitHub requiere credenciales HTTPS. Configúralas o activa SSH en F9 → Git.")


def git_env():
    env = {k: v for k, v in os.environ.items() if k not in {
        "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
        "GIT_ASKPASS", "SSH_ASKPASS",
    }}
    env.update(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never", LC_ALL="C",
               GIT_LITERAL_PATHSPECS="1", GIT_OPTIONAL_LOCKS="0")
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes -o ConnectTimeout=8")
    return env


def git(path, *args, optional=False, timeout=15):
    env = git_env()
    try:
        result = subprocess.run(["git", "-C", path, *args], env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=timeout)
    except FileNotFoundError:
        raise GitError("Instala Git para trabajar con ramas.") from None
    except subprocess.TimeoutExpired:
        raise GitError("Git tardó demasiado. Comprueba la red y el estado del repositorio.") from None
    if result.returncode:
        if optional:
            return ""
        message = result.stderr.decode(errors="replace").strip()
        message = re.sub(r"(https?://)[^/\s]*@", r"\1", message)
        if re.search(r"fatal: could not read (?:Username|Password) for 'https://github\.com/?': terminal prompts disabled", message):
            raise GitHubAuthError()
        raise GitError(message[-450:] or "Git no completó la operación.")
    return os.fsdecode(result.stdout).rstrip("\n")


def identity(project):
    return tuple(git(project, "config", "--get", key, optional=True).strip()
                 for key in ("user.name", "user.email"))


def root(project):
    result = git(project, "rev-parse", "--show-toplevel", optional=True)
    return Path(result) if result else None


def init(project):
    repo = root(project)
    if repo:
        return repo
    if specs.bare(project) or (project / ".git").exists():
        raise GitError("No se puede inicializar esta copia de trabajo.")
    git(project, "init", "-q")
    return project


def configure(project, name, email, url="", *, ssh_change=None):
    if not name.strip() or not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+", email):
        raise GitError("Escribe tu nombre y un correo válido.")
    if url:
        validate_url(url)
        if remote(project):
            raise GitError("El proyecto ya tiene un remoto.")
    if not specs.bare(project):
        init(project)
    if ssh_change:
        ssh_change.toggle(project)
    git(project, "config", "--local", "user.name", name.strip())
    git(project, "config", "--local", "user.email", email)
    if url:
        git(project, "remote", "add", "origin", url)


def remote(project):
    names = git(project, "remote", optional=True).splitlines()
    return "origin" if "origin" in names else (names[0] if len(names) == 1 else "")


def validate_url(url):
    if (not url or url.startswith("-") or "::" in url or "\n" in url
            or ("://" in url and urlsplit(url).scheme not in {"https", "http", "ssh", "git", "file"})):
        raise GitError("Usa una URL de Git o una ruta local válida.")
    if url.startswith(("http://", "https://")) and urlsplit(url).password:
        raise GitError("Configura las credenciales fuera de la URL.")


def destination(project, target):
    if not target or target.startswith("-"):
        raise GitError("Configura un remoto de Git.")
    urls = git(project, "remote", "get-url", "--push", "--all", target).splitlines()
    if len(urls) != 1 or git(project, "config", "--bool", "--get", f"remote.{target}.mirror",
                            optional=True) == "true":
        raise GitError("Elige un único destino de subida sin modo espejo.")
    validate_url(urls[0])
    return urls[0]


@dataclass(frozen=True)
class GitHubSSH:
    remote: str
    url: str
    enabled: bool

    def toggle(self, project):
        if not self.enabled:
            try:
                check_push(project, self.url)
            except GitError:
                raise GitError("No se pudo verificar SSH. Revisa tu clave y el acceso a GitHub.") from None
        if github_ssh_option(project, self.remote) != self:
            raise GitError("El remoto ha cambiado. Abre de nuevo los ajustes de Git.")
        if self.enabled:
            git(project, "config", "--local", "--fixed-value", "--unset", f"remote.{self.remote}.pushurl", self.url)
        else:
            git(project, "remote", "set-url", "--push", self.remote, self.url)


def github_ssh_option(project, target):
    """Only offer the standard GitHub SSH equivalent for a single HTTPS remote."""
    if not target or target.startswith("-"):
        return None
    urls = git(project, "remote", "get-url", "--all", target, optional=True)
    match = re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+)/?", urls)
    if not match or any(p in (".", "..") for p in match[1].split("/")):
        return None
    ssh = f"git@github.com:{match[1].removesuffix('.git')}.git"
    push = git(project, "config", "--get-all", f"remote.{target}.pushurl", optional=True)
    if push and push != ssh:
        return None
    try:
        if destination(project, target) == (push or urls):
            return GitHubSSH(target, ssh, bool(push))
    except (GitError, ValueError):
        pass
    return None


def check_push(project, target):
    git(project, "push", "--dry-run", "--no-verify", "--no-follow-tags",
        "--recurse-submodules=no", "--", target,
        "HEAD:refs/heads/spec/trama-access-check-" + uuid.uuid4().hex[:8], timeout=12)


@dataclass(frozen=True)
class Access:
    remote: str = ""
    warning: str = ""
    heads: dict | None = None


def probe(project, target):
    """Check both read and receive-pack access. The server may still reject a real push."""
    try:
        url = destination(project, target)
        refs = git(project, "ls-remote", "--heads", "--", url, timeout=12)
        heads = {ref.removeprefix("refs/heads/"): oid for oid, ref in
                 (line.split("\t", 1) for line in refs.splitlines())}
    except GitHubAuthError as exc:
        return Access(target, str(exc))
    except (GitError, ValueError):
        return Access(target, "⚠ Sin acceso al remoto. Revisa la red y las credenciales.")
    # A branch can track a different base. Fetch just the missing main objects,
    # leaving HEAD, FETCH_HEAD and every local and tracking ref where they are.
    if heads.get("main"):
        try:
            if not git(project, "--no-lazy-fetch", "cat-file", "-t", heads["main"], optional=True):
                git(project, "fetch", "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules",
                    "--refmap=", "--", url, "refs/heads/main", timeout=30)
        except GitError:
            pass  # The list reports an unknown integration state if the objects are unavailable.
    try:
        if git(project, "rev-parse", "--verify", "HEAD", optional=True):
            check_push(project, target)
    except GitHubAuthError as exc:
        return Access(target, str(exc), heads)
    except GitError:
        return Access(target, "⚠ No se pudo verificar el permiso de escritura.", heads)
    return Access(target, heads=heads)


@dataclass(frozen=True)
class CatalogState:
    status: str
    main: str
    integrated: bool | None = None
    pending_push: bool | None = None


@dataclass(frozen=True)
class BranchState:
    head: str = ""
    dirty: bool = False
    publication: str = "unknown"
    ahead: int | None = None
    behind: int | None = None

    @property
    def counts(self):
        return f"↑{self.ahead} ↓{self.behind}" if self.ahead is not None else ""

    @property
    def label(self):
        if not self.head:
            return "⚠ Revisar rama"
        if self.publication in ("local", "unknown"):
            if self.dirty:
                return "Modificada · local"
            return "Solo local" if self.publication == "local" else "Sin comprobar"
        if self.publication == "unpublished":
            return "Sin publicar"
        if self.publication == "different":
            return ("Modif. " if self.dirty else "") + self.counts if self.counts else "Remoto distinto"
        return "Modificada" if self.dirty else "Sincronizada"


@dataclass(frozen=True)
class Branch:
    name: str
    tree: Path
    folder: Path
    origin: str
    initial: tuple[str, ...]
    generated: tuple[str, ...] = ()
    seed: tuple[tuple[str, tuple], ...] = ()
    base: str = ""
    base_ref: str = ""

    @property
    def key(self):
        return "branch/" + self.name

    def check(self):
        if not (self.tree / ".git").is_file() or root(self.tree) != self.tree:
            raise GitError("No se encuentra la copia de trabajo de esta rama.")
        if git(self.tree, "branch", "--show-current") != self.name:
            raise GitError(f"La copia de trabajo ya no está en {self.name}.")

    def changes(self):
        # Disable rename detection so each path can be staged literally, including deletions.
        records = git(self.tree, "--no-lazy-fetch", "status", "--porcelain=v1", "--no-renames", "-z", "-uall")
        paths = []
        seed = dict(self.seed)
        for record in records.split("\0"):
            if not record:
                continue
            path = record[3:]
            if record[:2] in {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}:
                raise GitError("Resuelve los conflictos de Git antes de subir.")
            if path in seed and record[:2] == "??" and stamp(self.tree / path) == seed[path]:
                continue
            if path not in self.generated and not private_file(Path(path)):
                paths.append(path)
        return tuple(sorted(paths))

    def status(self, access):
        return self.inspect(access).label

    def integrated_into(self, revision, head, dirty, review):
        if not revision:
            return None
        if dirty:
            return False
        ancestor = git(self.tree, "--no-lazy-fetch", "merge-base", head, revision, optional=True)
        if ancestor == head:
            return True
        # Squash and rebase change hashes. Only the exact submitted revision counts.
        if (review and review.state == "merged" and review.head == head
                and re.fullmatch(r"[a-f0-9]{40,64}", review.merge_commit)):
            merged = git(self.tree, "--no-lazy-fetch", "merge-base", review.merge_commit, revision, optional=True)
            if merged == review.merge_commit:
                return True
            if not merged:
                return None
        return False if ancestor else None

    def state(self, access, review=None, *, revision=None, github=False, details=None):
        details = details or self.inspect(access)
        pending = integrated = None
        if details.head:
            integrated = self.integrated_into(revision, details.head, details.dirty, review)
            if github and access.remote and access.heads is not None:
                if details.publication == "unpublished":
                    pending = True
                elif details.publication == "matching":
                    pending = details.dirty
                elif details.ahead is not None:
                    pending = details.dirty or details.ahead > 0
        return CatalogState(details.label, self.main_status(access, details, review), integrated, pending)

    def inspect(self, access):
        try:
            self.check()
            dirty = bool(self.changes())
            head = git(self.tree, "rev-parse", "HEAD")
            if not access.remote:
                return BranchState(head, dirty, "local")
            if access.heads is None:
                return BranchState(head, dirty)
            other = access.heads.get(self.name)
            if not other:
                return BranchState(head, dirty, "unpublished")
            if other == head:
                return BranchState(head, dirty, "matching")
            counts = git(self.tree, "--no-lazy-fetch", "rev-list", "--left-right", "--count",
                         f"{head}...{other}", optional=True)
            if counts:
                ahead, behind = map(int, counts.split())
                return BranchState(head, dirty, "different", ahead, behind)
            return BranchState(head, dirty, "different")
        except (GitError, OSError):
            return BranchState()

    def summary(self, access, review=None):
        state = self.inspect(access)
        status = state.label
        if status == "Sin publicar" and review:
            status = "Sin rama remota"
        return status, self.main_status(access, state, review)

    def main_status(self, access, state, review=None):
        head = state.head
        if not head:
            return "main sin comprobar"
        try:
            main = ((access.heads or {}).get("main") if access.remote else
                    git(self.tree, "rev-parse", "--verify", "refs/heads/main", optional=True))
            if not main:
                return "main sin comprobar" if access.remote and access.heads is None else "Sin rama main"
            if state.dirty or head == self.base:
                return "Pendiente en main"
            ancestor = git(self.tree, "--no-lazy-fetch", "merge-base", head, main, optional=True)
            if ancestor == head:
                return "En main"
            # Squash and rebase change the original hashes. Only trust the merge
            # commit for the exact submitted revision, never for later local changes.
            if (review and review.state == "merged" and review.head == head
                    and re.fullmatch(r"[a-f0-9]{40,64}", review.merge_commit)):
                merged = git(self.tree, "--no-lazy-fetch", "merge-base", review.merge_commit, main, optional=True)
                if merged == review.merge_commit:
                    return "En main"
            return "Fuera de main" if ancestor else "main sin comprobar"
        except (GitError, OSError):
            return "main sin comprobar"


def integration(branch, state, access, review, verified):
    """Return the effective base and True, False or None (insufficient evidence)."""
    ref = branch.base_ref
    remote_ref = ref.startswith("refs/remotes/")
    base = review.base if review.number else base_name(ref)
    if not base or not state.head or not branch.base:
        return base, None
    if state.dirty or state.head == branch.base:
        return base, False
    try:
        # A reset behind the starting point is not work on this change.
        common = git(branch.tree, "--no-lazy-fetch", "merge-base", branch.base, state.head)
        if common != branch.base:
            return base, None
        if verified and review.number and review.state == "merged" and review.head == state.head:
            return base, True
        if access.remote:
            target = base
            if remote_ref and not review.number:
                prefix = access.remote + "/"
                if not base.startswith(prefix):
                    return base, None
                target = base.removeprefix(prefix)
            oid = (access.heads or {}).get(target)
        elif not remote_ref and not review.number:
            oid = git(branch.tree, "--no-lazy-fetch", "show-ref", "--verify", "--hash", "--", ref)
        else:
            oid = None
        if not oid:
            return base, None
        common = git(branch.tree, "--no-lazy-fetch", "merge-base", state.head, oid)
        return base, common == state.head
    except (GitError, OSError):
        return base, None


def publication_work(branch, state, access, review, verified):
    """Return pending push and synchronized work outside the effective base."""
    if state.dirty:
        return True, False
    if not state.head or state.publication == "unknown":
        return False, False
    _, included = integration(branch, state, access, review, verified)
    if included:
        return False, False
    if state.publication == "different":
        return bool(state.ahead), False
    if not branch.base or state.head == branch.base:
        return False, False
    if state.publication == "matching":
        return False, included is False
    if included is None:
        # The remote may not yet have a base branch (e.g. an empty repository).
        try:
            common = git(branch.tree, "--no-lazy-fetch", "merge-base", branch.base, state.head)
        except (GitError, OSError):
            return False, False
        return common == branch.base, False
    return True, False


def private_file(path):
    return any(s in {".git", ".ssh", ".aws", ".gnupg", ".env", ".netrc", "id_rsa", "id_ed25519"}
               or s.startswith(".env.") or s.endswith((".key", ".pem", ".p12"))
               for s in path.parts)


def stamp(path):
    try:
        stat = path.lstat()
    except FileNotFoundError:
        return ()
    return stat.st_ino, stat.st_mode, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def seed_empty(project, folder, tree, item):
    # A new repository has no tracked content. Copy only local, non-ignored project files.
    files = git(project, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    copied = []
    for value in files.split("\0"):
        path = Path(value)
        if not value or private_file(path) or path.parts[0] in {"node_modules", ".venv", "__pycache__"}:
            continue
        src, dest = project / path, folder / path
        if item and src.is_relative_to(item.path):
            continue
        if src.is_file() and not src.is_symlink() and not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            copied.append((str(dest.relative_to(tree)), stamp(dest)))
    return tuple(copied)


def base_options(project):
    refs = git(project, "for-each-ref", "--format=%(refname)%09%(symref)", "refs/heads", "refs/remotes",
               optional=True)
    return [line[:-1] for line in refs.splitlines() if line.endswith("\t")]


def base_name(ref):
    return ref.removeprefix("refs/heads/").removeprefix("refs/remotes/")


def current_branch(project):
    return git(project, "branch", "--show-current", optional=True) or "HEAD"


def create_branch(project, home, item=None, base_ref=""):
    if not all(identity(project)):
        raise GitError("Configura primero tu nombre y correo de Git.")
    repo = init(project)
    start = "HEAD"
    if base_ref:
        if not base_ref.startswith(("refs/heads/", "refs/remotes/")):
            raise GitError("Rama base no válida.")
        start = git(repo, "show-ref", "--verify", "--hash", "--", base_ref, optional=True)
        if not start:
            raise GitError("La rama base ya no existe. Selecciona otra en la barra superior.")
    elif not git(repo, "rev-parse", "--verify", "HEAD", optional=True):
        # --only leaves the user's staged files out of the empty base commit.
        git(repo, "commit", "--allow-empty", "--only", "-m", "Inicializar proyecto")
    initial_ref = base_ref or git(repo, "symbolic-ref", "-q", "HEAD", optional=True)
    token = uuid.uuid4().hex[:10]
    title = unicodedata.normalize("NFKD", item.title).encode("ascii", "ignore").decode() if item else ""
    slug = re.sub("[^a-z0-9]+", "-", title.lower()).strip("-")[:45].rstrip("-")
    name = "spec/" + (slug + "-" if slug else "") + token
    tree = (home / "worktrees" / token).resolve()
    tree.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    folder = tree / project.relative_to(repo)
    git(repo, "worktree", "add", "-q", "--no-track", "-b", name, str(tree), start, timeout=180)
    if not folder.resolve().is_relative_to(tree):
        raise GitError("El subproyecto apunta fuera de la copia de trabajo.")
    folder.mkdir(parents=True, exist_ok=True)
    seed = ()
    same_base = not base_ref or start == git(repo, "rev-parse", "--verify", "HEAD", optional=True)
    if same_base and not git(tree, "ls-tree", "--name-only", "HEAD"):
        seed = seed_empty(project, folder, tree, item)
    # Bring along an existing OpenSpec proposal, even if it is still untracked.
    if item:
        relative = item.path.relative_to(project)
        dest = folder / relative
        if not dest.resolve().is_relative_to(folder.resolve()) or not item.path.resolve().is_relative_to(project):
            raise GitError("La especificación apunta fuera del proyecto.")
        if dest.exists():
            # Only replace the copy created just above, never the source project.
            if dest.is_symlink():
                raise GitError("La especificación es un enlace simbólico.")
            shutil.rmtree(dest)
        shutil.copytree(item.path, dest, symlinks=True)
    # Carry local baseline files, never tracked context from a different branch.
    tracked = set() if same_base else set(git(project, "ls-files", "-z", "--", "openspec").split("\0"))
    # Include local baseline specs as context,
    # without publishing unrelated capabilities alongside a new proposal.
    context = []
    for src in specs.spec_files(project / "openspec/specs", None):
        if str(src.relative_to(project)) in tracked:
            continue
        dest = folder / src.relative_to(project)
        if dest.exists() or src.resolve() != src or dest.resolve() != dest:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        context.append((str(dest.relative_to(tree)), stamp(dest)))
    seed += tuple(context)
    for config in ("config.yaml", "config.yml", "project.md", "AGENTS.md"):
        src = project / "openspec" / config
        dest = folder / "openspec" / config
        if str(src.relative_to(project)) in tracked:
            continue
        if src.is_file() and not dest.exists() and dest.resolve().is_relative_to(folder.resolve()):
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
    initial = tuple(s.key for s in specs.scan(folder, include_tasks=False))
    return Branch(name, tree, folder, item.key if item else "", initial, seed=seed,
                  base=git(tree, "rev-parse", "HEAD"), base_ref=initial_ref)


@dataclass(frozen=True)
class Publication:
    branch: Branch
    remote: str
    url: str
    head: str
    files: tuple[str, ...]
    stamps: tuple[tuple, ...]


def preview(branch, target):
    branch.check()
    url = destination(branch.tree, target)
    files = branch.changes()
    return Publication(branch, target, url, git(branch.tree, "rev-parse", "HEAD"), files,
                       tuple(stamp(branch.tree / path) for path in files))


def publish(plan):
    branch = plan.branch
    current = preview(branch, plan.remote)
    if current != plan:
        raise GitError("La rama, el destino o los archivos han cambiado. Revisa la subida de nuevo.")
    if not all(identity(branch.tree)):
        raise GitError("Configura tu identidad de Git.")
    if plan.files:
        git(branch.tree, "add", "-A", "--", *plan.files, timeout=90)
        if tuple(stamp(branch.tree / p) for p in plan.files) != plan.stamps:
            raise GitError("Un archivo cambió durante la preparación. Revisa la subida de nuevo.")
        git(branch.tree, "commit", "--only", "-m", f"OpenSpec · {branch.name}", "--", *plan.files, timeout=120)
    branch.check()
    if destination(branch.tree, plan.remote) != plan.url:
        raise GitError("El destino de la rama ha cambiado.")
    git(branch.tree, "push", "--no-follow-tags", "--recurse-submodules=no", "-u", "--",
        plan.remote, f"refs/heads/{branch.name}:refs/heads/{branch.name}", timeout=120)
    return git(branch.tree, "rev-parse", "HEAD")


RECENT_COMMITS = 300


@dataclass(frozen=True)
class Commit:
    subject: str
    author: str
    date: str


@dataclass(frozen=True)
class GitTree:
    base: str
    revision: str
    heads: dict[str, str]
    parents: dict[str, list[str]]
    commits: dict[str, Commit]
    linked: dict[str, list[specs.Spec]]
    unassigned: list[specs.Spec]
    integrated: dict[str, bool | None]
    complete: bool


def compact_history(project, tips, cancelled):
    """Keep recent commits and the topology of older history in one local walk."""
    edges, pending, commits = {}, {}, {}
    command = ["git", "-C", project, "--no-lazy-fetch", "log", "--topo-order", "--no-show-signature",
               "--no-color", "--no-patch", "--format=%H %P%x00%s%x00%an%x00%as", *sorted(tips), "--"]
    with subprocess.Popen(command, env=git_env(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        try:
            for index, line in enumerate(proc.stdout):
                if cancelled():
                    return {}, {}
                refs, *fields = line.rstrip(b"\n").split(b"\0")
                oid, *parents = refs.decode("ascii").split()
                children = pending.pop(oid, [])
                if index < RECENT_COMMITS or oid in tips or len(children) != 1 or len(parents) != 1:
                    # Reserve parent slots in Git order even if the second parent is visited first.
                    edges[oid] = [""] * len(parents)
                    commits[oid] = Commit(*(" ".join(v.decode(errors="replace").split()) for v in fields))
                    for child, slot in children:
                        edges[child][slot] = oid
                    for slot, parent in enumerate(parents):
                        pending.setdefault(parent, []).append((oid, slot))
                else:
                    pending.setdefault(parents[0], []).extend(children)
            if proc.wait() or pending:
                raise GitError("Historial incompleto")
            return edges, commits
        finally:
            if proc.poll() is None:
                proc.kill()


def git_tree(project, selected="", items=(), branches=None, reviews=None, *, previous=None,
             cancelled=lambda: False):
    if not git(project, "rev-parse", "--git-dir", optional=True):
        return None
    ref = selected or git(project, "symbolic-ref", "-q", "HEAD", optional=True) or "HEAD"
    revision = git(project, "--no-lazy-fetch", "rev-parse", "--verify", "--end-of-options",
                   ref + "^{commit}", optional=True)
    lines = git(project, "--no-lazy-fetch", "for-each-ref", "--format=%(refname:strip=2) %(objectname)",
                "refs/heads")
    heads = dict(line.split(" ", 1) for line in lines.splitlines())
    tips = set(heads.values())
    if revision:
        tips.add(revision)
    shallow = git(project, "rev-parse", "--is-shallow-repository") == "true"
    missing = set()
    try:
        # Commits are immutable. Recheck worktrees and reviews on every poll,
        # but walk a complete history only when its tips change.
        if (previous and previous.complete and not shallow and
                previous.revision == revision and previous.heads == heads):
            edges, commits = previous.parents, previous.commits
        else:
            edges, commits = compact_history(project, tips, cancelled) if tips else ({}, {})
    except GitError:
        # Keep the verifiable components even if one branch lacks objects.
        valid = {oid for oid in tips if not cancelled() and
                 git(project, "--no-lazy-fetch", "rev-list", "--count", oid, optional=True)}
        edges, commits = compact_history(project, valid, cancelled) if valid else ({}, {})
        missing = tips - valid
        for oid in missing:
            edges[oid] = []
    linked = {name: [] for name in heads}
    unassigned = []
    for item in items:
        linked.get(item.branch, unassigned).append(item)
    reachable = set()
    stack = [revision] if revision else []
    while stack:
        oid = stack.pop()
        if oid not in reachable:
            reachable.add(oid)
            stack.extend(edges.get(oid, ()))
    integrated = {}
    for name, head in heads.items():
        if cancelled():
            break
        result = None
        branch = (branches or {}).get(name)
        if revision and revision not in missing and head not in missing:
            if branch:
                state = branch.inspect(Access())
                if state.head == head:
                    result = branch.integrated_into(revision, head, state.dirty, (reviews or {}).get(name))
            elif head in reachable:
                result = True
            elif not shallow:
                result = False
        integrated[name] = result
    return GitTree(base_name(ref), revision, heads, edges, commits, linked, unassigned, integrated,
                   not shallow and not missing)
