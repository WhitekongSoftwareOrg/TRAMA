"""Detached agent sessions shared by project tabs and terminal instances."""
from dataclasses import dataclass, replace
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import uuid
import time

from . import agy, specs
from .specs import BIN, prompt
from .repository import Branch, GitError, git
from .preferences import TOOLS

MODES = {"baseline": "Revisión inicial", "resume": "Reanudar", "shell": "Terminal", "free": "Sesión libre",
         "issue": "Incidencia", "create": "Crear", "edit": "Modificar", "develop": "Desarrollar", "resolve": "Revisar conflictos"}


@dataclass(frozen=True)
class Agent:
    name: str
    project: Path
    mode: str
    key: str
    initial: str
    tool: str = "codex"
    native: str = ""
    started: float = 0

    @property
    def standalone(self):
        return self.mode in ("free", "issue")

    @property
    def tab_label(self):
        return "Incidencia" if self.mode == "issue" else "Sesión libre"

    @property
    def independent(self):
        return self.standalone or self.mode in ("shell", "baseline") or (self.mode == "resume" and not self.key)

    @property
    def title(self):
        if self.independent:
            return MODES[self.mode] + " · " + self.name[-5:]
        return MODES[self.mode] + " · " + (self.key.partition("/")[2] or "Nueva especificación")


@lru_cache(maxsize=128)
def _own_changes(tree, base, head, directory):
    # Exclude changes brought in by merging main into an existing worktree.
    paths = git(tree, "--no-lazy-fetch", "log", "--first-parent", "--no-merges",
                "--format=", "--name-only", "-z", f"{base}..{head}", "--", directory)
    return tuple(dict.fromkeys(paths.split("\0")))


def _assigned_change(branch, candidates):
    if len(candidates) < 2:
        return next(iter(candidates), None)
    if branch.base:
        try:
            directory = branch.folder.relative_to(branch.tree) / "openspec/changes"
            head = git(branch.tree, "rev-parse", "HEAD")
            local = git(branch.tree, "status", "--porcelain=v1", "--no-renames", "-zuall",
                        "--", directory)
            paths = [record[3:] for record in local.split("\0") if record]
            paths.extend(_own_changes(branch.tree, branch.base, head, directory))
        except (GitError, OSError, ValueError):
            return None
        # A reused branch can have an older archive, then a second proposal.
        # Local work comes first, followed by commits in reverse chronological order.
        remaining = {str(item.path.relative_to(branch.tree)) + "/": item for item in candidates}
        candidates = []
        for path in paths:
            prefix = next((p for p in remaining if path.startswith(p)), None)
            if prefix:
                candidates.append(remaining.pop(prefix))
    active = [item for item in candidates if item.kind == "changes"]
    if len(active) == 1:
        return active[0]
    if not active and candidates and branch.base:
        return candidates[0]
    return None


def _integrated_copy(project, branch, item):
    """A clean merged copy must not mask a newer proposal or its archive in the project."""
    try:
        head = git(branch.tree, "rev-parse", "HEAD")
        return (head != branch.base
                and git(project, "merge-base", "HEAD", head, optional=True) == head
                and not git(branch.tree, "status", "--porcelain", "--", item.path))
    except (GitError, OSError):
        return False


@dataclass(frozen=True)
class DraftDeletion:
    store: "Store"
    project: Path
    branch: Branch
    item: specs.Spec

    @property
    def root(self):
        return self.branch.folder

    @property
    def target(self):
        return self.branch.name

    def delete(self):
        # A draft has no file target. Only unregister this local worktree.
        db = self.store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            if (self.item.kind != "draft" or self.item.branch != self.branch.name
                    or self.store.branches(self.project).get(self.target) != self.branch
                    or self.store.branch_item(self.branch) is not None):
                raise specs.DocumentConflict()
            for table in ("branch_origins", "branches"):
                db.execute(f"DELETE FROM {table} WHERE project=? AND name=?",
                           (str(self.project), self.target))
            db.commit()
        except BaseException:
            db.rollback()
            raise


class Store:
    def __init__(self, home):
        self.home = home.resolve()
        home.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(home / "trama.db", isolation_level=None)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS jobs(
                id TEXT PRIMARY KEY, name TEXT NOT NULL, instructions TEXT NOT NULL,
                directory TEXT NOT NULL, agent TEXT NOT NULL, start TEXT NOT NULL,
                interval_seconds INTEGER, next_run TEXT
            );
            CREATE TABLE IF NOT EXISTS job_attempts(
                job_id TEXT NOT NULL REFERENCES jobs(id), due TEXT NOT NULL,
                started TEXT NOT NULL, finished TEXT, pid INTEGER NOT NULL, process_start TEXT, error TEXT,
                PRIMARY KEY(job_id, due)
            );
            CREATE UNIQUE INDEX IF NOT EXISTS job_active ON job_attempts(job_id)
                WHERE finished IS NULL;
            CREATE TABLE IF NOT EXISTS projects(path TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS scheduled_actions(
                id TEXT PRIMARY KEY, instance TEXT NOT NULL, pid INTEGER NOT NULL, stamp TEXT NOT NULL,
                owner TEXT NOT NULL, scope TEXT NOT NULL, generation TEXT NOT NULL,
                dedup TEXT NOT NULL, due TEXT NOT NULL, action TEXT NOT NULL, args TEXT NOT NULL,
                destination TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending', result TEXT,
                UNIQUE(owner,scope,dedup)
            );
            CREATE INDEX IF NOT EXISTS scheduled_due ON scheduled_actions(instance,state,due);
            CREATE TABLE IF NOT EXISTS project_bases(project TEXT PRIMARY KEY, ref TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS pull_requests(
                host TEXT, repo TEXT, branch TEXT, url TEXT NOT NULL, PRIMARY KEY(host, repo, branch)
            );
            CREATE TABLE IF NOT EXISTS free_tabs(name TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS agents(
                name TEXT PRIMARY KEY, project TEXT, mode TEXT, spec TEXT, initial TEXT
            );
            CREATE TABLE IF NOT EXISTS agent_origins(
                name TEXT PRIMARY KEY, phase TEXT, folder TEXT, pid INTEGER, stamp TEXT
            );
            CREATE TABLE IF NOT EXISTS developments(
                name TEXT PRIMARY KEY, folder TEXT NOT NULL, spec TEXT NOT NULL, prior TEXT NOT NULL, finished TEXT
            );
            CREATE TABLE IF NOT EXISTS agy_history(
                id TEXT PRIMARY KEY, cwd TEXT NOT NULL, title TEXT, updated REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS agent_runs(
                name TEXT PRIMARY KEY, started REAL, native TEXT
            );
            CREATE TABLE IF NOT EXISTS branch_reviews(
                project TEXT, name TEXT, host TEXT, repo TEXT, base TEXT, number INTEGER,
                state TEXT, head TEXT, PRIMARY KEY(project, name, host, repo)
            );
            CREATE TABLE IF NOT EXISTS branch_origins(
                project TEXT, name TEXT, ref TEXT NOT NULL, PRIMARY KEY(project, name)
            );
            CREATE TABLE IF NOT EXISTS branches(
                project TEXT, name TEXT PRIMARY KEY, tree TEXT, folder TEXT,
                origin TEXT, initial TEXT, generated TEXT, seed TEXT
            );
        """)
        if "seed" not in {row[1] for row in self.db.execute("PRAGMA table_info(branches)")}:
            self.db.execute("ALTER TABLE branches ADD COLUMN seed TEXT DEFAULT '[]'")
        for table, field, default in [("agents", "tool", "codex"), ("branches", "base", "")]:
            if field not in {row[1] for row in self.db.execute(f"PRAGMA table_info({table})")}:
                self.db.execute(f"ALTER TABLE {table} ADD COLUMN {field} TEXT DEFAULT '{default}'")
        digest = hashlib.sha256(os.fsencode(home.resolve())).hexdigest()[:12]
        self.server = "trama-" + digest

    def projects(self):
        return [Path(p) for p, in self.db.execute("SELECT path FROM projects ORDER BY rowid DESC")]

    def add(self, project):
        self.db.execute("INSERT OR REPLACE INTO projects VALUES (?)", (str(project),))

    def base_ref(self, project):
        row = self.db.execute("SELECT ref FROM project_bases WHERE project=?", (str(project),)).fetchone()
        return row[0] if row else ""

    def set_base_ref(self, project, ref):
        self.db.execute("INSERT OR REPLACE INTO project_bases VALUES (?,?)", (str(project), ref))

    def review_status(self, project, name, forge):
        from .pulls import ReviewStatus
        row = self.db.execute("""SELECT base,number,state,head FROM branch_reviews
                                 WHERE project=? AND name=? AND host=? AND repo=?""",
                              (str(project), name, forge.host, forge.repo)).fetchone()
        return ReviewStatus(*row) if row else ReviewStatus()

    def save_review(self, project, name, forge, review):
        if review.number:
            self.remember_review(forge, name, forge.link(review.number))
        self.db.execute("INSERT OR REPLACE INTO branch_reviews VALUES (?,?,?,?,?,?,?,?)",
                        (str(project), name, forge.host, forge.repo, review.base,
                         review.number, review.state, review.head))

    def review(self, forge, branch):
        row = self.db.execute("SELECT url FROM pull_requests WHERE host=? AND repo=? AND branch=?",
                              (forge.host, forge.repo, branch)).fetchone()
        return row[0] if row else ""

    def remember_review(self, forge, branch, url):
        self.db.execute("INSERT OR REPLACE INTO pull_requests VALUES (?,?,?,?)",
                        (forge.host, forge.repo, branch, url))

    def save_branch(self, project, branch):
        self.db.execute("INSERT OR REPLACE INTO branches VALUES (?,?,?,?,?,?,?,?,?)", (
            str(project), branch.name, str(branch.tree), str(branch.folder), branch.origin,
            json.dumps(branch.initial), json.dumps(branch.generated), json.dumps(branch.seed), branch.base))

        self.db.execute("INSERT OR REPLACE INTO branch_origins VALUES (?,?,?)",
                        (str(project), branch.name, branch.base_ref))

    def branches(self, project):
        rows = self.db.execute(
            """SELECT name,tree,folder,origin,initial,generated,seed,base,coalesce(ref,'')
               FROM branches LEFT JOIN branch_origins USING(project,name)
               WHERE project=? ORDER BY branches.rowid DESC""",
            (str(project),))
        return {name: Branch(name, Path(tree), Path(folder), origin,
                             tuple(json.loads(initial)), tuple(json.loads(generated)),
                             tuple((p, tuple(info)) for p, info in json.loads(seed)), base, ref)
                for name, tree, folder, origin, initial, generated, seed, base, ref in rows}

    @staticmethod
    def branch_item(branch, *, include_tasks=False, catalog_entry=False):
        contents = specs.scan(branch.folder, include_tasks=include_tasks) if branch.folder.is_dir() else []
        item = specs.locate(contents, branch.origin)
        if not branch.origin or branch.origin.startswith("specs/"):
            new = [s for s in contents if s.kind in ("changes", "archive") and s.key not in branch.initial]
            item = _assigned_change(branch, new) or item
            if catalog_entry and new and not item:
                # Preserve ambiguous worktrees for inspection even without a live session.
                return specs.Spec("draft", branch.name, branch.folder / "openspec")
        return item

    def catalog(self, project, branches, *, include_tasks=True, active_keys=(), include_inactive_drafts=False):
        """Only show the assigned change from each worktree, not its siblings from HEAD."""
        base = specs.scan(project, include_tasks=include_tasks)
        if specs.read_only(project, base):
            return base
        managed, hidden = [], set()
        for branch in branches.values():
            item = self.branch_item(branch, include_tasks=include_tasks, catalog_entry=True)
            if item:
                if (item.kind == "changes" and specs.locate(base, item.key)
                        and _integrated_copy(project, branch, item)):
                    continue
                hidden.add(item.key)
                if branch.origin.startswith("changes/"):
                    hidden.add(branch.origin)
            elif not include_inactive_drafts and not branch.origin and branch.key not in active_keys:
                # An abandoned creation has only the documents inherited from its base.
                continue
            else:
                item = specs.Spec("draft", branch.origin.partition("/")[2] or branch.name,
                                  branch.folder / "openspec")
            managed.append(replace(item, branch=branch.name))
        items = managed + [item for item in base if item.key not in hidden]
        return sorted(items, key=lambda item: item.kind == "draft")

    def free_tabs(self):
        return {name for name, in self.db.execute("SELECT name FROM free_tabs")}

    def set_free_tab(self, name, opened):
        if opened:
            self.db.execute("INSERT OR IGNORE INTO free_tabs VALUES (?)", (name,))
        else:
            self.db.execute("DELETE FROM free_tabs WHERE name=?", (name,))

    def remember(self, name, project, mode, key, specs, tool="codex", native=""):
        initial = json.dumps([s.key for s in specs if s.kind == "changes"])
        self.db.execute("INSERT INTO agents VALUES (?, ?, ?, ?, ?, ?)",
                        (name, str(project), mode, key, initial, tool))

        self.db.execute("INSERT INTO agent_runs VALUES (?, ?, ?)", (name, time.time(), native))

    def origin(self, name):
        return self.db.execute("SELECT phase,folder,pid,stamp FROM agent_origins WHERE name=?", (name,)).fetchone()

    def resume_phase(self, saved, project, key):
        rows = self.db.execute("""SELECT DISTINCT o.phase FROM agents a
            JOIN agent_runs r USING(name) JOIN agent_origins o USING(name)
            WHERE r.native=? AND a.project=? AND a.spec=? AND o.folder=? AND a.tool=?""",
            (saved.key, str(project), key, str(saved.cwd), saved.tool)).fetchall()
        return rows[0][0] if len(rows) == 1 else ""

    def track_development(self, name, folder, key, prior):
        self.db.execute("INSERT OR IGNORE INTO developments(name,folder,spec,prior) VALUES(?,?,?,?)",
                        (name, str(folder), key, json.dumps(sorted(prior))))

    def active(self, sessions):
        if not sessions:
            return []
        rows = self.db.execute("""SELECT a.name, a.project, a.mode, a.spec, a.initial, a.tool,
                                     coalesce(r.native,''), coalesce(r.started,0)
                              FROM agents a LEFT JOIN agent_runs r ON a.name=r.name
                              ORDER BY a.rowid DESC""")
        return [Agent(name, Path(root), *rest) for name, root, *rest in rows if name in sessions]

    def session_spec(self, project, key):
        if not key or not project.is_dir():
            return None
        if key.startswith("branch/"):
            branch = self.branches(project).get(key.removeprefix("branch/"))
            if not branch or not branch.folder.is_dir():
                return None
            return self.branch_item(branch)
        return specs.locate(specs.scan(project, include_tasks=False), key)

    def project_for_session(self, cwd, native=""):
        # Prefer an exact native conversation ID. A free session may have been
        # started inside a project before free tabs were introduced.
        row = self.db.execute("""SELECT a.project,a.spec,a.mode FROM agents a
                                 JOIN agent_runs r USING(name) WHERE r.native=? AND r.native!=''
                                 ORDER BY r.started DESC LIMIT 1""", (native,)).fetchone()
        if row:
            project, key, mode = row
            if mode in ("free", "issue"):
                return cwd, ""
            if self.session_spec(Path(project), key):
                return Path(project), key
        row = self.db.execute("SELECT project, name FROM branches WHERE folder=?", (str(cwd),)).fetchone()
        if row:
            project, key = Path(row[0]), "branch/" + row[1]
            if self.session_spec(project, key):
                return project, key
        return cwd, ""

    def associate(self, agents, specs):
        # A proposal has no name until the first conversation with the agent.
        pending = [a for a in agents if not a.independent and (not a.key or a.key.startswith("specs/"))]
        if len(pending) != 1:
            return
        agent = pending[0]
        before = set(json.loads(agent.initial)) | {a.key for a in agents}
        new = [s.key for s in specs if s.kind == "changes" and s.key not in before]
        if len(new) == 1:
            self.db.execute("UPDATE agents SET spec=? WHERE name=?", (new[0], agent.name))


FULL_PERMISSION_FLAGS = {
    "codex": "--dangerously-bypass-approvals-and-sandbox",
    "claude": "--dangerously-skip-permissions",
    "opencode": "--auto",
    "agy": "--dangerously-skip-permissions",
}


def interactive_options(executable, tool, resume):
    # Probe the interactive command, never a separate batch interface such as "run".
    probe = ["resume", "--help"] if resume and tool == "codex" else ["--help"]
    if tool == "pi":
        probe = ["--version"]
    try:
        output = subprocess.check_output([executable, *probe], stdin=subprocess.DEVNULL,
                                         stderr=subprocess.STDOUT if tool == "agy" else subprocess.DEVNULL,
                                         text=True, errors="replace", timeout=3)
    except (OSError, subprocess.SubprocessError):
        return set()
    if tool == "pi":
        # This version runs tools as the current user. --approve concerns project trust.
        return {output.strip()}
    return set(re.findall(r"(?m)^[ \t]*(?:-\w,? +)?(--[a-z-]+)(?=[ ,=\t]|$)", output))


def supports_full_permissions(executable, tool, resume, options=None):
    if options is None:
        options = interactive_options(executable, tool, resume)
    if tool == "pi":
        return options == {"1.10.0"}
    selectors = {"claude": "--resume", "opencode": "--session", "agy": "--conversation"}
    if resume and tool in selectors and selectors[tool] not in options:
        return False
    return FULL_PERMISSION_FLAGS[tool] in options


class Tmux:
    def __init__(self, server, on_unsupported=None, *, home=None):
        self.home = home
        self.on_unsupported = on_unsupported
        self.control = None
        self.interactive = False
        self.cmd = ["tmux", "-L", server, "-f", "/dev/null"]
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith("TRAMA_AGENT_") and k != "TRAMA_CLI" and k not in ("TMUX", "TMUX_PANE", "CODEX_THREAD_ID", "CODEX_INTERNAL_ORIGINATOR_OVERRIDE")}

    def run(self, *args, data=None, optional=False):
        result = subprocess.run([*self.cmd, *args], input=data, capture_output=True,
                                env=self.env, timeout=4)
        if result.returncode and not optional:
            raise RuntimeError(result.stderr.decode(errors="replace").strip() or "Error de tmux")
        return result.stdout.decode(errors="replace")

    def sessions(self):
        return set(self.run("list-sessions", "-F", "#{session_name}", optional=True).splitlines())

    def agent_args(self, executable, tool, project, full_permissions, *, resume=False, name=None):
        args = []
        if tool == "codex":
            args.append("--no-daemon")
            if resume:
                args.append("resume")
            args.extend(["-C", str(project)])
        options = None
        if tool == "agy" and self.home:
            options = interactive_options(executable, tool, resume)
        if options and "--settings" in options:
            args.extend(agy.status_args(self.home, name, project))
        if full_permissions is True:
            if supports_full_permissions(executable, tool, resume, options):
                if tool != "pi":
                    args.append(FULL_PERMISSION_FLAGS[tool])
                return args
            if self.on_unsupported:
                self.on_unsupported(TOOLS[tool])
        if tool == "codex":
            args.extend(["--sandbox", "workspace-write"])
        return args

    def start(self, project, mode, key, description="", tool="codex", language="es", *,
              images=(), full_permissions=False):
        if mode == "shell":
            shell = shutil.which(os.environ.get("SHELL", "")) or "/bin/sh"
            return self.spawn(project, [shell, "-i"], keep_failed=False)
        if mode == "baseline":
            codex = shutil.which("codex")
            if not codex:
                raise FileNotFoundError("Codex · " + ("not installed" if language == "en" else "no instalado"))
            worker = Path(__file__).with_name("baseline.py").resolve()
            return self.spawn(project, [sys.executable, "-I", str(worker), codex, language], openspec=True)
        executable = shutil.which(tool) if tool in TOOLS else None
        if not executable:
            message = "not installed" if language == "en" else "no instalado"
            raise FileNotFoundError(f"{TOOLS.get(tool, tool)} · {message}")
        session = self.session_options(tool)
        args = self.agent_args(executable, tool, project, full_permissions, **session)
        prompt_flag = {"opencode": "--prompt", "agy": "--prompt-interactive"}.get(tool)
        if mode == "free":
            if description:
                if prompt_flag:
                    args.append(prompt_flag)
                args.append(description)
            return self.launch_client(project, [executable, *args], **session)
        message = prompt(mode, key, description, language)
        if self.control and mode != "issue":
            hint = ('Local Trama guide: read "$TRAMA_AGENT_GUIDE" or run "$TRAMA_CLI" agent help.'
                    if language == "en" else
                    'Guía local de Trama disponible en "$TRAMA_AGENT_GUIDE" o con "$TRAMA_CLI" agent help.')
            message = hint + "\n" + message
        if tool != "codex" and mode != "issue":
            # Use explicit paths, including for agents with a different skill invocation syntax.
            message = re.sub(r"\$(openspec-[a-z-]+)", r".agents/skills/\1/SKILL.md", message)
        if tool == "codex" and images:
            args.extend(f"--image={path}" for path in images)
            args.append("--")
        if prompt_flag:
            args.append(prompt_flag)
        if mode == "issue":
            return self.spawn(project, [executable, *args, message], openspec=False, **session)
        return self.launch_client(project, [executable, *args, message], openspec=True, **session)

    def resume(self, conversation, openspec=False, *, full_permissions=False):
        executable = shutil.which(conversation.tool) if conversation.tool in TOOLS else None
        if not executable:
            raise FileNotFoundError(conversation.tool)
        session = self.session_options(conversation.tool)
        args = self.agent_args(executable, conversation.tool, conversation.cwd, full_permissions,
                               resume=True, **session)
        return self.launch_client(conversation.cwd, [executable, *args, *conversation.arguments],
                                  openspec=openspec, **session)

    def session_options(self, tool):
        return {"name": "cx-" + uuid.uuid4().hex[:16]} if tool == "agy" and self.home else {}

    def launch_client(self, *args, **kwargs):
        self.interactive = True
        try:
            return self.spawn(*args, **kwargs)
        finally:
            self.interactive = False

    def pane_pid(self, session):
        return int(self.run("display-message", "-p", "-t", session, "#{pane_pid}").strip())

    def spawn(self, project, argv, openspec=False, *, keep_failed=True, name=None):
        env = [f"PATH={BIN}:{os.environ['PATH']}", "OPENSPEC_TELEMETRY=0"] if openspec else []
        name = name or "cx-" + uuid.uuid4().hex[:16]
        if self.interactive and self.control:
            env.extend(self.control.environment(name))
        # tmux's exit banner can push a one-line rejection into scrollback.
        options = []
        if "--conversation" in argv or any(flag in argv for flag in FULL_PERMISSION_FLAGS.values()):
            options = [";", "set-option", "-wq", "-t", name, "remain-on-exit-format", ""]
        # Multiple arguments use exec directly, without interpreting a path or prompt as shell.
        self.run("new-session", "-d", "-s", name, "-c", str(project), "-x", "90", "-y", "26",
                 "/usr/bin/env", *env, "TERM=tmux-256color", *argv,
                 ";", "set-option", "-w", "-t", name, "remain-on-exit", "failed" if keep_failed else "off", *options)
        return name

    def frame(self, name, size, offset=0):
        args = []
        if size:
            w, h = size
            args.extend(["resize-window", "-t", name, "-x", str(w), "-y", str(h), ";"])
        args.extend(["display-message", "-p", "-t", name,
                     "#{cursor_x} #{cursor_y} #{cursor_flag} #{history_size} #{pane_dead}",
                     ";", "capture-pane", "-ep", "-t", name])
        if offset:
            distance, height = offset
            args.extend(["-S", str(-distance), "-E", str(height - distance - 1)])
        return self.run(*args)

    def send(self, name, key, literal=False):
        # A literal semicolon is a command separator in tmux, even after "--".
        if literal:
            self.run("send-keys", "-t", name, "-H", *(f"{b:02x}" for b in key.encode()))
        else:
            self.run("send-keys", "-t", name, "--", key)

    def paste(self, name, text):
        self.run("load-buffer", "-b", name, "-", ";", "paste-buffer", "-d", "-p",
                 "-b", name, "-t", name, data=text.encode())

    def close(self, name):
        self.run("kill-session", "-t", "=" + name, optional=True)
