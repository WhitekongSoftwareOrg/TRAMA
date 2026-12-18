"""Recent sessions on the dashboard and searchable history for all supported agents."""
from dataclasses import dataclass, replace
import unicodedata
from datetime import datetime
import time
from pathlib import Path
import sqlite3
import subprocess

from rich.text import Text
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, OptionList, Static
from textual.widgets.option_list import Option

from . import history
from .agents import Agent, Store
from .preferences import TOOLS


@dataclass(frozen=True)
class Entry:
    live: Agent | None
    saved: history.Conversation | None

    @property
    def tool(self):
        return self.live.tool if self.live else self.saved.tool

    @property
    def key(self):
        return self.live.name if self.live else self.saved.key


def merge_sessions(agents, conversations, folders, *, include_shells=False):
    saved = {item.key:item for item in conversations}
    active = [a for a in agents if include_shells or a.mode != "shell"]
    result = []
    for agent in active:
        item = saved.pop(agent.native, None)
        if agent.tool != "agy" and not agent.native and agent.started:
            # Fresh CLIs assign their own IDs. Only collapse an unambiguous
            # same-directory start. Opening the row always uses tmux's exact ID.
            cwd = folders.get(agent.key, agent.project)
            candidates = [s for s in saved.values() if s.tool == agent.tool and s.cwd == cwd
                          and -2 < s.created - agent.started < 15]
            if len(candidates) == 1 and sum(a.tool == agent.tool and
                    folders.get(a.key, a.project) == cwd and abs(a.started-agent.started) < 15
                    for a in active) == 1:
                item = saved.pop(candidates[0].key)
        result.append(Entry(agent, item))
    return result + [Entry(None,s) for s in saved.values()]


class RecentPanel:
    history_filter = ""
    next_history = 0

    def finish_history(self):
        try:
            self.saved = self.history_scan.result()
        except history.READ_ERRORS:
            self.saved = []
        self.history_scan = None
        self.render_history()

    def render_history(self):
        now = time.monotonic()
        if now >= self.next_history and self.history_scan is None:
            self.history_scan = self.history_pool.submit(history.discover, store=self.store.home)
            self.next_history = now + 10
        folders = {"branch/" + name: Path(folder) for name,folder in self.store.db.execute(
            "SELECT name, folder FROM branches")}
        entries = merge_sessions(self.agents, self.saved, folders)
        self.history_tools = [""] + [tool for tool in TOOLS if any(e.tool == tool for e in entries)]
        if self.history_filter not in self.history_tools:
            self.history_filter = ""
        button = self.w("history-filter")
        button.display = len(self.history_tools) > 2
        button.label = TOOLS.get(self.history_filter, self.tr("Todos")) + "  ›"
        widget = self.w("recent")
        selected = None
        if widget.has_focus and widget.highlighted is not None and widget.highlighted < len(self.recent):
            selected = self.recent[widget.highlighted].key
        self.recent = [e for e in entries if not self.history_filter or self.history_filter == e.tool]
        index = next((i for i,e in enumerate(self.recent) if e.key == selected), None)
        title = self.tr("Sesiones" if self.size.width < 44 else "Sesiones recientes")
        self.change("recent-title", title + f"  ·  {len(self.recent)}")
        self.show(recent=bool(entries), no_recent=not entries)
        if not entries:
            self.change("no-recent", "Buscando sesiones…" if self.history_scan else "Sin sesiones recientes")
        self.options("recent", [self.entry_text(e) for e in self.recent], index)
        self.size_library()

    def entry_text(self, entry):
        agent, saved = entry.live, entry.saved
        tint = self.tones["accent" if agent else "muted"]
        color = self.tones[dict(codex="accent", claude="warning", pi="secondary", opencode="primary", agy="accent")[entry.tool]]
        project = agent.project if agent else saved.cwd
        if saved:
            title = saved.title
        else:
            mode, _, detail = agent.title.partition(" · ")
            title = self.tr(mode) + " · " + self.tr(detail)
        when = self.tr("Abierta") if agent else datetime.fromtimestamp(saved.updated).strftime("%d/%m %H:%M")
        badge = self.agent_badge(agent) if agent else None
        if badge:
            when, tint = self.tr(badge[2]), badge[1]
        row = Text(badge[0] + " " if badge else "● " if agent else "· ", tint, no_wrap=True, overflow="crop")
        width = self.row_width()
        label = "Claude" if entry.tool == "claude" else TOOLS[entry.tool]
        row.append((label + " ").ljust(10), "bold " + color)
        if width < 41:
            row.append(title, "bold")
            row.truncate(width, overflow="ellipsis")
            return row
        folder = Text(self.tr(agent.tab_label) if agent and agent.standalone else project.name or "/",
                      self.tones["muted"])
        folder.truncate(min(16, width-46) if width >= 53 else 0, overflow="ellipsis", pad=True)
        name = Text(title, "bold")
        name.truncate(max(5, width - row.cell_len - folder.cell_len - 14), overflow="ellipsis", pad=True)
        row.append_text(name)
        row.append("  ")
        row.append_text(folder)
        row.append(when.rjust(12), tint)
        return row

    def row_width(self):
        width, height = self.size
        narrow = width < 76
        padding = 2 if height < 32 or narrow else 4
        return max(1, min(84, int(width * (.98 if narrow else .89))) - padding - 7)

    def size_library(self):
        width, height = self.size
        compact, narrow, low = height < 32, width < 76, height < 21
        library = self.w("library")
        library.set_class(compact, "short")
        library.set_class(height < 17, "flat")
        library.set_class(narrow, "narrow")
        library.set_class(width < 40, "tiny")
        self.w("dashboard").set_class(low, "low")
        self.w("title").display = width >= 40
        self.w("count").display = width >= 63
        self.w("clone").label = self.tr("⑂ Clonar" if width < 66 else self.labels["clone"])
        self.w("add").label = self.tr("Carpeta" if width < 36 else "＋ Carpeta" if width < 66 else self.labels["add"])
        logo = height >= 40 and width >= 40
        hint = height >= 44 and width >= 68
        self.w("wordmark").display = logo
        self.w("hint").display = hint
        # Reserve a separate scrolling area for each list, including at 80×24.
        chrome = 5 if low else 7
        margins = 0 if low or width < 40 else 2
        room = height - chrome - (2 if compact or narrow else 4) - 4 - margins - 5*logo - 2*hint
        projects = min(4,len(self.projects)) + 2 if compact else min(3,len(self.projects))*2 + 2
        projects = min(projects, max(3, room//2))
        if not self.projects:
            projects = 3 if compact else 6
        self.w("projects").styles.height = projects
        self.w("empty-project").styles.height = projects
        # Keep the card anchored while the history is loading or being filtered.
        history_height = max(3, min(9, room-projects))
        self.w("recent").styles.height = history_height
        self.w("no-recent").styles.height = history_height

    def action_recent(self):
        if self.at_home and len(self.screen_stack) == 1 and self.recent:
            self.w("recent").focus()

    def cycle_history(self):
        self.history_filter = self.history_tools[(self.history_tools.index(self.history_filter)+1)%len(self.history_tools)]
        self.render_history()
        self.w("recent").highlighted = 0
        self.w("recent").focus()

    def resume_live(self, agent):
        if agent.mode == "shell":
            if self.project != agent.project:
                self.open_project(agent.project)
            if self.project == agent.project:
                self.present_shell(agent)
        elif agent.mode == "baseline" and agent.project.is_dir():
            self.open_project(agent.project, agent)
        elif not agent.standalone and self.store.session_spec(agent.project, agent.key):
            self.open_project(agent.project, agent)
        else:
            self.open_free_tab(agent)

    def resume_recent(self, entry):
        try:
            sessions = self.mux.sessions()
            if entry.live and entry.live.name in sessions:
                self.resume_live(entry.live)
                return
            saved = entry.saved
            if not saved or (saved.file and not saved.file.is_file()):
                self.next_history = 0
                self.poll()
                self.notify(self.tr("La sesión ya no está disponible."), severity="warning")
                return
            for agent in self.store.active(sessions):
                if agent.native == saved.key:
                    self.resume_live(agent)
                    return
            project, key = self.store.project_for_session(saved.cwd, saved.key)
            if not saved.cwd.is_dir():
                saved = replace(saved, cwd=self.free_root)
                project, key = saved.cwd, ""
            phase = self.store.resume_phase(saved, project, key)
            try:
                name = self.mux.resume(saved, openspec=bool(key), full_permissions=self.prefs.full_permissions)
            except FileNotFoundError as exc:
                if str(exc) != saved.tool:
                    raise
                raise RuntimeError(TOOLS[saved.tool] + " · " + self.tr("No instalado")) from exc
            mode = "resume" if key else "free"
            self.store.remember(name, project, mode, key, [], saved.tool, saved.key)
            self.control.associate(name, phase, saved.cwd)
            self.open_project(project, self.store.active({name})[0])
        except (OSError, RuntimeError, ValueError, sqlite3.Error, subprocess.TimeoutExpired) as exc:
            self.notify(str(exc), title=self.tr("No se pudo abrir la sesión"), severity="error")


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c))


def history_index(branches, store):
    sessions = history.discover(full=True, store=store)
    titles = {}
    for branch in branches:
        if (branch.folder / "openspec").is_dir():
            item = Store.branch_item(branch)
            if item:
                titles[branch.folder] = item.title
    return sessions, titles


class SessionHistory(ModalScreen[Entry]):
    """Search the full local history while keeping live terminals immediately available."""

    BINDINGS = [
        Binding("escape", "cancel", "Cerrar", priority=True),
        Binding("down", "move(1)", "Siguiente", priority=True),
        Binding("up", "move(-1)", "Anterior", priority=True),
    ]

    def compose(self):
        tr = self.app.tr
        with Vertical(classes="dialog", id="session-history"):
            with Horizontal(id="session-head"):
                yield Static("◷  " + tr("Historial de sesiones"), classes="heading")
                yield Static("", id="session-count")
            yield Input(placeholder=tr("Buscar por título, agente, proyecto o especificación…"),
                        id="session-search")
            yield OptionList(id="session-results")
            yield Static("", id="session-empty")
            yield Static(tr("↑ ↓ Elegir   Intro Abrir   Esc Cerrar"), id="session-help")

    def on_mount(self):
        self.matches = []
        self.contexts = {}
        self.folders = {}
        store = self.app.store
        branches = []
        for path, in store.db.execute("SELECT DISTINCT project FROM branches"):
            for branch in store.branches(Path(path)).values():
                self.folders[branch.key] = branch.folder
                self.contexts[branch.folder] = (Path(path), branch.origin.partition("/")[2] or branch.name)
                branches.append(branch)
        self.scan = self.app.history_pool.submit(history_index, branches, store.home)
        self.load(self.app.saved)
        self.query_one(Input).focus()
        self.timer = self.set_interval(.1, self.check_scan)

    def check_scan(self):
        if self.scan is None or not self.scan.done():
            return
        self.timer.stop()
        try:
            sessions, titles = self.scan.result()
            for folder, title in titles.items():
                self.contexts[folder] = (self.contexts[folder][0], title)
        except history.READ_ERRORS:
            sessions = self.app.saved
        self.scan = None
        self.load(sessions)

    def load(self, saved):
        self.entries = merge_sessions(self.app.agents, saved, self.folders, include_shells=True)
        self.build_rows()

    def on_resize(self):
        if hasattr(self, "entries"):
            self.build_rows()

    def build_rows(self):
        self.items = []
        tr = self.app.tr
        tones = self.app.tones
        width = max(24, min(98, int(self.app.size.width * .96)) - 10)
        for entry in self.entries:
            agent, conversation = entry.live, entry.saved
            tool = TOOLS.get(entry.tool, "Terminal")
            cwd = self.folders.get(agent.key, agent.project) if agent else conversation.cwd
            project, spec = self.contexts.get(cwd, (cwd,""))
            if agent and agent.standalone:
                spec = ""
            if agent:
                mode, _, detail = agent.title.partition(" · ")
                title = tr(mode) + " · " + (spec or detail)
                badge = self.app.agent_badge(agent)
                mark, color, status = badge or ("●", tones["accent"], "Abierta")
                when = tr(status)
            else:
                mark, color = "·", tones["muted"]
                when = datetime.fromtimestamp(conversation.updated).strftime("%d/%m/%y %H:%M")
            if conversation:
                title = conversation.title
            if spec:
                context = project.name + "  /  " + spec
            elif agent and agent.mode in ("shell", "baseline"):
                context = str(project)
            else:
                context = tr(agent.tab_label if agent else "Sesión libre") + "  ·  " + str(cwd)
            first = Text.assemble((mark + " ", color), ((tool + " ").ljust(13), "bold " + tones["primary"]),
                                  (title, "bold"))
            first.truncate(max(12, width-len(when)-1), overflow="ellipsis", pad=True)
            first.append(" " + when, color)
            second = Text("  " + context, tones["muted"])
            second.truncate(width, overflow="ellipsis")
            first.append("\n")
            first.append_text(second)
            search = normalized(" ".join((title, tool, context, str(project), str(cwd), entry.key, when,
                                          agent.title if agent else "", conversation.key if conversation else "")))
            self.items.append((entry, search, first))
        self.filter_results(rebuild=True)

    def filter_results(self, rebuild=False):
        widget = self.query_one(OptionList)
        selected = self.selected_entry()
        tokens = normalized(self.query_one(Input).value).split()
        results = [(entry, row) for entry, text, row in self.items if all(t in text for t in tokens)]
        matches = [entry for entry, row in results]
        if not rebuild and matches == self.matches:
            return
        self.matches = matches
        widget.clear_options().add_options([row for entry, row in results])
        widget.display = bool(results)
        if results:
            widget.highlighted = next((i for i,entry in enumerate(self.matches)
                                       if selected and entry.key == selected.key), 0)
        empty = self.query_one("#session-empty", Static)
        empty.display = not results
        empty.update(self.app.tr("Buscando sesiones…" if self.scan else "Sin coincidencias"))
        self.query_one("#session-count", Static).update(f"{len(results)} / {len(self.items)}" +
                                                       ("  …" if self.scan else ""))

    def selected_entry(self):
        index = self.query_one(OptionList).highlighted
        if index is not None and 0 <= index < len(self.matches):
            return self.matches[index]

    def action_move(self, step):
        widget = self.query_one(OptionList)
        if self.matches:
            widget.highlighted = ((widget.highlighted or 0) + step) % len(self.matches)

    def on_input_changed(self):
        self.filter_results()

    def on_input_submitted(self):
        if entry := self.selected_entry():
            self.dismiss(entry)

    def on_option_list_option_selected(self, event):
        event.stop()
        if 0 <= event.option_index < len(self.matches):
            self.dismiss(self.matches[event.option_index])

    def action_cancel(self):
        self.dismiss()


class AlertHistory(ModalScreen):
    """Agent emissions for this run, independent of the F11 queue."""

    BINDINGS = [
        Binding("escape", "cancel", "Cerrar", priority=True),
        Binding("down", "move(1)", "Siguiente", priority=True),
        Binding("up", "move(-1)", "Anterior", priority=True),
    ]

    def compose(self):
        tr = self.app.tr
        with Vertical(classes="dialog", id="alert-history"):
            with Horizontal(id="alert-head"):
                yield Static("🔔  " + tr("Avisos"), classes="heading")
                yield Static("", id="alert-count")
            yield Input(placeholder=tr("Buscar por aviso, agente, proyecto o especificación…"),
                        id="alert-search")
            yield OptionList(id="alert-results")
            yield Static("", id="alert-empty")
            yield Static(tr("↑ ↓ Elegir   Intro Abrir   Esc Cerrar"), id="alert-help")

    def on_mount(self):
        self.build_rows()
        self.query_one(Input).focus()

    def build_rows(self):
        tr, tones = self.app.tr, self.app.tones
        self.items = []
        for alert in reversed(self.app.alerts.values()):
            question = alert.status == "Espera respuesta"
            origin = (tr(alert.tab_label) + " " + alert.session[-5:] if alert.tab_label else
                      alert.project.name + " / " + (alert.spec or tr("Nueva especificación")))
            row = Text.assemble((alert.when.strftime("%d/%m/%Y %H:%M:%S") + "  ", tones["muted"]),
                                (tr(alert.status), "bold " + tones["question" if question else "finished"]),
                                ("\n" + TOOLS[alert.tool], "bold " + tones["primary"]), " · " + origin)
            self.items.append((str(alert.id), normalized(row.plain), row))
        self.on_input_changed()

    def on_input_changed(self):
        widget = self.query_one(OptionList)
        selected = widget.highlighted_option
        tokens = normalized(self.query_one(Input).value).split()
        rows = [Option(row, id=key) for key, text, row in self.items if all(t in text for t in tokens)]
        widget.clear_options().add_options(rows)
        if rows:
            widget.highlighted = next((i for i, row in enumerate(rows)
                                       if selected and row.id == selected.id), 0)
        widget.display = bool(rows)
        empty = self.query_one("#alert-empty", Static)
        empty.display = not rows
        empty.update(self.app.tr("Sin avisos coincidentes" if self.items else "Todavía no hay avisos"))
        self.query_one("#alert-count", Static).update(f"{len(rows)} / {len(self.items)}")

    def action_move(self, step):
        widget = self.query_one(OptionList)
        if widget.option_count:
            widget.highlighted = ((widget.highlighted or 0) + step) % widget.option_count

    def on_input_submitted(self):
        if option := self.query_one(OptionList).highlighted_option:
            self.choose(option.id)

    def on_option_list_option_selected(self, event):
        event.stop()
        self.choose(event.option_id)

    def choose(self, key):
        if target := self.app.resolve_alert(int(key)):
            self.dismiss(target)

    def action_cancel(self):
        self.dismiss()
