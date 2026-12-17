"""Monitor attached and hidden sessions without changing their tmux geometry."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import fcntl
from html import escape
import shutil
import subprocess
import sys
from time import monotonic

from rich.text import Text

from .preferences import TOOLS
from .watch import archives, chime

# Multiplexers expose the rendered pane, including the previous conversation.
# Prefer explicit controls on the current turn over punctuation in its history.
BUSY = re.compile(r"esc\s+(?:(?:to|para)\s+)?(?:interrupt|cancel|stop|abort|interrumpir|cancelar)|"
                  r"(?:working|thinking|processing|procesando|trabajando|pensando)\s*(?:\(|…|\.\.\.)", re.I)
CHOICE = re.compile(r"(?:\by/n\b|\bs/n\b|\byes/no\b|\bsí/no\b|"
                    r"(?:enter|return|intro|↵)\s+(?:(?:to|para) )?(?:select|confirm|submit|accept|approve|continue|aceptar|confirmar|elegir|enviar|seleccionar)|"
                    r"(?:question|pregunta) \d+\s*(?:/|of|de)\s*\d+|(?:choose|select) an option|elige una opción|"
                    r"waiting for (?:your )?(?:input|approval|permission)|awaiting (?:approval|input)|"
                    r"permission required|permiso requerido|allow (?:once|always)|"
                    r"do you want to (?:proceed|allow)|would you like to (?:run|allow)|"
                    r"requiere tu (?:respuesta|aprobación)|esc (?:to |para )?(?:reject|rechazar))", re.I)
FOOTER = re.compile(r"^(?:[─━╌╭╰│╮╯═]+$|[›❯>]|[?] (?:for|para) |"
                    r"(?:gpt-|claude-|sonnet |opus |context |tokens? |shift\+tab|tab to |ctrl\+|"
                    r"plan mode|accept edits|bypass permissions|press \? |[⏵▶]))", re.I)
OPTION = re.compile(r"^(?:[›❯>]\s*)?(?:\d+[.)]|[◯○●☐☑])\s")
PROMPT = re.compile(r"^[›❯>]")
QUESTION = re.compile(r"[?？][\s*_'”’\"»)]*$")


def pane_state(output):
    lines = [line.strip().strip("│┃ ").strip() for line in output.splitlines() if line.strip()][-32:]
    # A busy marker supersedes a previous question. Approvals may also be
    # drawn below the activity line while the tool is paused.
    busy = max((i for i, line in enumerate(lines) if BUSY.search(line)), default=-1)
    lines = lines[busy+1:]
    # Drop submitted messages and old approvals above the most recent turn.
    prompts = [i for i, line in enumerate(lines) if PROMPT.match(line) and not OPTION.match(line)]
    if len(prompts) >= 2:
        lines = lines[prompts[-2]+1:]
    elif prompts and any(line.startswith(("• ", "⏺ ", "✦ ", "● "))
                         for line in lines[prompts[-1]+1:]):
        lines = lines[prompts[-1]+1:]
    lines = [line for line in lines if line and (not FOOTER.match(line) or OPTION.match(line))]
    if any(CHOICE.search(line) for line in lines[-7:]):
        return "waiting"
    if sum(bool(OPTION.match(line)) for line in lines[-8:]) >= 2 and any(
            QUESTION.search(line) or line.startswith(("›", "❯")) for line in lines[-12:]):
        return "waiting"
    if busy >= 0:
        return "working"
    if any(QUESTION.search(line) and not line.startswith(("$ ", "# ", "Ctrl+"))
           for line in lines[-2:]):
        return "waiting"
    return "idle" if output.strip() else "empty"


def needs_input(output):
    return pane_state(output) == "waiting"


def inspect_panes(mux, names):
    states = {}
    for name in names:
        try:
            result = mux.run("display-message", "-p", "-t", name, "#{pane_dead}",
                             ";", "capture-pane", "-p", "-J", "-t", name)
            dead, _, output = result.partition("\n")
            state = "failed" if dead == "1" else pane_state(output)
            if state != "empty":
                states[name] = state
        except (OSError, RuntimeError, subprocess.TimeoutExpired):
            continue
    return states


def desktop_alert(title, detail, sound):
    # No transcript, user input or shell interpolation in desktop notifications.
    sender = shutil.which("notify-send")
    if sender:
        try:
            subprocess.run([sender, "--app-name=Trama", "--icon=trama", "--expire-time=8000",
                            "--", title, escape(detail)], timeout=3, capture_output=True)
        except (OSError, subprocess.TimeoutExpired):
            pass
    if sound:
        chime(sound)


class Activity:
    watcher = None
    status_job = None
    next_scan = 0

    def init_activity(self):
        self.activity_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="trama-status")
        self.alert_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="trama-alert")
        self.working = set()
        self.settling = set()
        self.completed = set()
        self.waiting = set()
        self.failed = set()
        self.unread = {}
        self.tracked = set()
        self.finished = dict(self.store.db.execute(
            "SELECT name,finished FROM developments WHERE finished IS NOT NULL"))

    def adopt_developments(self):
        # Also cover sessions started by a previous version of Trama.
        for agent in self.agents:
            if agent.mode != "develop" or agent.name in self.tracked:
                continue
            self.tracked.add(agent.name)
            if self.store.db.execute("SELECT 1 FROM developments WHERE name=?", (agent.name,)).fetchone():
                continue
            branch = self.store.branches(agent.project).get(agent.key.removeprefix("branch/"))
            if not branch or not branch.folder.is_dir():
                continue
            prior = archives(branch.folder)
            if any(name.endswith("-" + branch.origin.removeprefix("changes/")) for name in prior):
                # If already archived, avoid an alert for an old development.
                if branch.origin.startswith("changes/") and not (branch.folder / "openspec" / branch.origin).exists():
                    continue
            self.store.track_development(agent.name, branch.folder, branch.origin, prior)

    def ensure_watcher(self):
        if self.watcher and self.watcher.poll() is None:
            return
        if not self.store.db.execute("SELECT 1 FROM developments WHERE finished IS NULL LIMIT 1").fetchone():
            return
        # A previous window may already have handed off to a detached watcher.
        with (self.store.home / "completion.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return
        script = Path(__file__).with_name("watch.py")
        self.watcher = subprocess.Popen(
            [sys.executable, "-I", str(script), str(self.store.home), self.store.server,
             "mute" if self.is_headless else "sound"], cwd=self.store.home, start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def update_activity(self):
        now = monotonic()
        if now < self.next_scan:
            return
        self.next_scan = now + .8
        self.adopt_developments()
        self.ensure_watcher()
        active = {a.name: a for a in self.agents if a.mode not in ("shell", "baseline")}
        for names in (self.working, self.waiting, self.failed, self.completed, self.settling):
            names.intersection_update(active)
        for name in list(self.unread):
            if name not in active:
                self.unread.pop(name)
        newly_archived = set()
        for name, title, path in self.store.db.execute(
                """SELECT d.name,d.finished,a.project FROM developments d JOIN agents a USING(name)
                   WHERE d.finished IS NOT NULL"""):
            if name not in self.finished:
                self.finished[name] = title
                newly_archived.add(name)
                self.waiting.discard(name)
                self.working.discard(name)
                self.settling.discard(name)
                self.completed.discard(name)
                self.alert(active.get(name), "Desarrollo terminado", Path(path).name + " / " + title)
        if self.status_job and self.status_job.done():
            for name, state in self.status_job.result().items():
                # This capture was requested before the archive was detected.
                if name in active and name not in newly_archived:
                    self.observe(active[name], state)
            self.status_job = None
        if not self.status_job and active:
            self.status_job = self.activity_pool.submit(inspect_panes, self.mux, list(active))

    def observe(self, agent, state):
        name = agent.name
        if name in self.finished and state == "working":
            return
        # A partial redraw, especially after resizing, can briefly hide the
        # progress line. Require two idle samples before ending the turn.
        if state == "idle" and (name in self.working or name in self.waiting) and name not in self.settling:
            self.settling.add(name)
            return
        self.settling.discard(name)
        was_working, was_waiting = name in self.working, name in self.waiting
        self.waiting.discard(name)
        self.working.discard(name)
        self.failed.discard(name)
        if state != "idle":
            self.completed.discard(name)
            if not (was_waiting and state == "waiting"):
                self.unread.pop(name, None)
        if state == "waiting":
            self.waiting.add(name)
            if not was_waiting:
                self.alert(agent, "Espera respuesta", self.agent_location(agent), "message-new-instant")
        elif state == "failed":
            self.failed.add(name)
        elif state == "working":
            self.working.add(name)
        elif was_working:
            self.completed.add(name)
            self.alert(agent, "Turno terminado", self.agent_location(agent), "complete")
        elif was_waiting:
            self.unread.pop(name, None)

    def agent_location(self, agent):
        tool = TOOLS[agent.tool]
        if agent.mode == "free":
            return f"{tool} · {self.tr('Sesión libre')} {agent.name[-5:]}"
        item = self.store.session_spec(agent.project, agent.key)
        spec = item.title if item else agent.key.partition("/")[2] or self.tr("Nueva especificación")
        return f"{tool} · {agent.project.name} / {spec}"

    def viewing(self, name):
        return (self.agent and self.agent.name == name and self.view in ("main", "full")
                and len(self.screen_stack) == 1)

    def alert(self, agent, status, detail, sound=None):
        title = self.tr(status)
        if agent and not self.viewing(agent.name):
            self.unread[agent.name] = detail
        elif status == "Espera respuesta":
            return
        self.notify(detail, title=title, timeout=6, markup=False)
        if not self.is_headless:
            self.alert_pool.submit(desktop_alert, title, detail, sound)

    def pending_alerts(self):
        by_name = {a.name:a for a in self.agents}
        pending = [by_name[name] for name in self.unread if name in by_name]
        return sorted(pending, key=lambda a: a.name not in self.waiting)

    def draw_alerts(self):
        for agent in self.agents:
            if self.viewing(agent.name):
                self.unread.pop(agent.name, None)
            elif agent.name in self.waiting and agent.name not in self.unread:
                self.unread[agent.name] = self.agent_location(agent)
        pending = self.pending_alerts()
        button = self.w("agent-alert")
        button.display = bool(pending)
        if not pending:
            return
        agent = pending[0]
        question = agent.name in self.waiting
        detail = self.unread[agent.name]
        if self.size.width < 90:
            detail = detail.split(" / ")[-1]
        title = self.tr("Responder" if question else "Ver resultado")
        count = f" +{len(pending)-1}" if len(pending) > 1 else ""
        icon = "?" if question else "✓"
        label = f"{icon} F11{count}  {title} · {detail}"
        button.label = Text(label, no_wrap=True, overflow="ellipsis")
        button.tooltip = Text(self.unread[agent.name])
        button.styles.color = self.tones["question" if question else "finished"]

    def action_alert(self):
        if len(self.screen_stack) != 1:
            return
        if pending := self.pending_alerts():
            agent = pending[0]
            if agent.mode != "free" and agent.project.is_dir() and agent.key.startswith("branch/") and (
                    agent.key.removeprefix("branch/") in self.store.branches(agent.project)):
                self.open_project(agent.project, agent)
            else:
                self.resume_live(agent)

    def agent_badge(self, agent):
        if agent.name in self.waiting:
            return "?", self.tones["question"], "Respuesta"
        if agent.name in self.failed:
            return "!", self.tones["error"], "Error"
        if agent.name in self.finished:
            return "✓", self.tones["finished"], "Terminada"
        if agent.name in self.working:
            return "◌", self.tones["accent"], "Trabajando"
        if agent.name in self.completed:
            return "✓", self.tones["finished"], "Turno listo"
        return None

    def tab_badge(self, path, agents):
        if any(a.name in self.waiting for a in agents):
            return "?", self.tones["question"]
        if any(a.name in self.unread for a in agents):
            return "✓", self.tones["finished"]
        if any(a.name in self.failed for a in agents):
            return "!", self.tones["error"]
        return None
