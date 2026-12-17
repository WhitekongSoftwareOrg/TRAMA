"""Monitor attached and hidden sessions without changing their tmux geometry."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re
import fcntl
from html import escape
import shutil
import subprocess
import sys
from time import monotonic

from textual.notifications import Notification, Notify

from . import specs
from .preferences import TOOLS
from .recent import AlertHistory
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


async def desktop_alert(title, detail, action):
    """Wait for this notification only. Older notify-send versions reject --action."""
    sender = shutil.which("notify-send")
    if not sender:
        return False
    for options in ([f"--action=default={action}"], []):
        try:
            proc = await asyncio.create_subprocess_exec(
                sender, "--app-name=Trama", "--icon=trama", "--expire-time=8000",
                *options, "--", title, escape(detail),
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            try:
                output, _ = await proc.communicate()
            except asyncio.CancelledError:
                if proc.returncode is None:
                    try:
                        proc.kill()
                    except ProcessLookupError:
                        pass
                    await proc.wait()
                raise
            if proc.returncode == 0:
                return bool(options) and output.strip() == b"default"
        except OSError:
            return False
    return False


@dataclass(frozen=True)
class Alert:
    id: int
    when: datetime
    status: str
    session: str
    tool: str
    project: Path
    key: str
    spec: str
    tab_label: str


@dataclass
class AlertNotification(Notification):
    alert_id: int = 0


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
        self.alerts = {}
        self.deferred_alerts = []
        self.desktop_tasks = set()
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
        for name, title in self.store.db.execute(
                """SELECT d.name,d.finished FROM developments d JOIN agents a USING(name)
                   WHERE d.finished IS NOT NULL"""):
            if name not in self.finished:
                self.finished[name] = title
                newly_archived.add(name)
                self.waiting.discard(name)
                self.working.discard(name)
                self.settling.discard(name)
                self.completed.discard(name)
                agent = active.get(name) or self.store.active({name})[0]
                self.alert(agent, "Desarrollo terminado", archived=title)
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
                self.alert(agent, "Espera respuesta", "message-new-instant")
        elif state == "failed":
            self.failed.add(name)
        elif state == "working":
            self.working.add(name)
        elif was_working:
            self.completed.add(name)
            self.alert(agent, "Turno terminado", "complete")
        elif was_waiting:
            self.unread.pop(name, None)

    def spec_title(self, agent):
        if agent.standalone:
            return ""
        item = self.store.session_spec(agent.project, agent.key)
        return item.title if item else agent.key.partition("/")[2]

    def agent_location(self, agent, spec=None):
        tool = TOOLS[agent.tool]
        if agent.standalone:
            return f"{tool} · {self.tr(agent.tab_label)} {agent.name[-5:]}"
        if spec is None:
            spec = self.spec_title(agent)
        return f"{tool} · {agent.project.name} / {spec or self.tr('Nueva especificación')}"

    def viewing(self, name):
        return (self.agent and self.agent.name == name and self.view in ("main", "full")
                and len(self.screen_stack) == 1)

    def alert(self, agent, status, sound=None, *, archived=""):
        visible = self.viewing(agent.name)
        if visible and status == "Espera respuesta":
            return
        spec = archived or self.spec_title(agent)
        alert = Alert(len(self.alerts) + 1, datetime.now(), status, agent.name, agent.tool,
                      agent.project, agent.key, spec, agent.tab_label if agent.standalone else "")
        self.alerts[alert.id] = alert
        if isinstance(self.screen, AlertHistory) and self.screen.is_mounted:
            self.screen.build_rows()
        title = self.tr(status)
        detail = agent.project.name + " / " + archived if archived else self.agent_location(agent, spec)
        if not visible and any(a.name == agent.name for a in self.agents):
            self.unread[agent.name] = None
        self.show_alert(alert.id, title, detail)
        if not self.is_headless:
            if sound:
                self.alert_pool.submit(chime, sound)
            task = asyncio.create_task(self.send_desktop(alert.id, title, detail))
            self.desktop_tasks.add(task)
            task.add_done_callback(self.desktop_tasks.discard)

    async def send_desktop(self, alert_id, title, detail):
        if await desktop_alert(title, detail, self.tr("Abrir")) and self.is_running:
            self.activate_alert(alert_id)

    async def close_alerts(self):
        self.deferred_alerts.clear()
        for task in self.desktop_tasks:
            task.cancel()
        await asyncio.gather(*self.desktop_tasks, return_exceptions=True)
        self.alert_pool.shutdown(wait=False, cancel_futures=True)

    def show_alert(self, alert_id, title, detail):
        self.post_message(Notify(AlertNotification(detail, title, timeout=6, alert_id=alert_id)))

    def activate_alert(self, alert_id):
        if len(self.screen_stack) > 1:
            self.deferred_alerts.append(alert_id)
        elif target := self.resolve_alert(alert_id):
            self.open_alert_target(target, read=True)

    def pending_alerts(self):
        by_name = {a.name:a for a in self.agents}
        pending = [by_name[name] for name in self.unread if name in by_name]
        return sorted(pending, key=lambda a: a.name not in self.waiting)

    def draw_alerts(self):
        for agent in self.agents:
            # Opening the viewer alone should not restore an already visible question.
            if isinstance(self.screen, AlertHistory) and self.agent and agent.name == self.agent.name:
                continue
            if self.viewing(agent.name):
                self.unread.pop(agent.name, None)
            elif agent.name in self.waiting and agent.name not in self.unread:
                self.unread[agent.name] = None
        pending = self.pending_alerts()
        button = self.w("agent-alert")
        question = any(a.name in self.waiting for a in pending)
        button.label = "🔔 " + str(len(pending))
        button.tooltip = self.tr("Avisos") + " · " + self.tr("F11 Abrir pendiente")
        button.styles.color = self.tones["question" if question else "finished" if pending else "muted"]

    def resolve_alert(self, alert_id):
        alert = self.alerts[alert_id]
        try:
            sessions = self.mux.sessions()
        except (OSError, RuntimeError, subprocess.TimeoutExpired):
            sessions = set()
        project = alert.project
        stored = self.store.active({alert.session})
        agent = next((a for a in stored if a.project == project and a.tool == alert.tool), None)
        live = agent if agent and agent.name in sessions else None
        item = None
        if not alert.tab_label and project.is_dir():
            key = agent.key if agent else alert.key
            catalog = self.store.catalog(project, self.store.branches(project), include_tasks=False)
            if agent and (not key or key.startswith("specs/")):
                # An older, unbranched creation may have finished on a hidden tab.
                local = [a for a in self.store.active(sessions | {agent.name}) if a.project == project]
                self.store.associate(local, catalog)
                agent, = self.store.active({agent.name})
                key = agent.key
                if live:
                    live = agent
            item = specs.locate(catalog, key)
            if item and (not item.documents() or
                         (not key.startswith("branch/") and item.branch)):
                item = None
        if live or item:
            return project, live, item
        self.notify(self.tr("El destino del aviso ya no está disponible."), severity="warning")

    def open_alert_target(self, target, *, read=False):
        if not target:
            self.draw_alerts()
            return
        project, agent, item = target
        if item and (read or not agent):
            self.open_project(project, read_key=item.key, read_session=agent.name if agent else "")
        elif item:
            self.open_project(project, agent)
        else:
            self.open_free_tab(agent)

    def action_alert(self):
        if len(self.screen_stack) != 1:
            return
        if pending := self.pending_alerts():
            agent = pending[0]
            if not agent.standalone and agent.project.is_dir() and agent.key.startswith("branch/") and (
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
