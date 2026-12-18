import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess

from rich.cells import cell_len
from rich.text import Text
from textual import on
from textual.app import App
from textual.binding import Binding
from textual.css.scalar import Scalar
from textual.containers import Vertical, Horizontal, Grid, VerticalScroll, Center
from textual.widgets import Button, Input, Link, Static

from . import releases, updates, completion, jobs, specs, repository as git
from .git_ui import GitPanel, GitScroll
from .spec_table import SpecList
from .agents import DraftDeletion, Store, Tmux
from .attachments import prepare_inputs
from .widgets import Folder, FreeSessionFolder, IssueButton, NewSpec, Map, MapScroll, Console, Document, MarkdownEditor, DeleteSpec, short
from .clipboard import Clipboard
from .workspace import Workspace, ProjectTab, TabStrip, Divider, FileTree
from .preferences import Preferences, TOOLS
from .language import Language
from .diffs import DiffViewer
from .service_ui import Services
from .clone import Clone
from .connections import Connections
from .agent_control import Control
from .agent_review import Links
from .web_local import BrowserButton, LocalWeb
from .connection_ui import ConnectionButton, ConnectionPanel
from .scenery import Scenery, GlassColumn, GlassRow, GlassCenter, GlassLabel, GlassList
from .recent import AlertHistory, RecentPanel, SessionHistory
from .activity import Activity, AlertNotification
from .progress import Progress
from .watch import archives

SPEC_PAGE_SIZE = 100
ERRORS = (OSError, RuntimeError, subprocess.TimeoutExpired, ValueError)
FOOTER_ACTIONS = {
    "show-specs": ("≡", "F2 Especificaciones"),
    "show-history": ("↩", "F3 Sesiones"),
    "progress": ("◔", "F4 Progreso"),
    "show-files": ("◫", "F7 Archivos"),
    "show-services": ("↔", "F12 Servicios"),
}


class AlertBell(Button):
    FOCUS_ON_CLICK = False


class Trama(Clipboard, Workspace, RecentPanel, Activity, Language, GitPanel, Progress, App):
    change_filters = {"all": "Todos", "working": "Trabajando", "push": "Pendientes de subir", "pr": "Por crear PR"}
    change_filter = "all"
    free_root = Path(__file__).resolve().parents[1]
    normalize_project = staticmethod(specs.project_root)

    def tool_name(self, mode):
        return TOOLS[self.prefs.tool_for(mode)]

    graphics = None
    TITLE = "Trama"
    CSS_PATH = "style.tcss"
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [
        Binding("ctrl+c,ctrl+shift+c,ctrl+insert,super+c", "copy_selection", "Copiar", priority=True),
        Binding("ctrl+v,ctrl+shift+v,shift+insert,super+v", "system_paste", "Pegar", priority=True),
        Binding("ctrl+a,super+a", "select_field", "Seleccionar todo", priority=True),
    ] + [
        Binding(key, action, label, priority=True)
        for key, action, label in [
            ("f1", "home", "Proyectos"), ("f2", "specs", "Especificaciones"),
            ("f3", "agents", "Historial de sesiones"), ("f4", "progress", "Progreso"),
            ("f5", "shell", "Terminal"), ("f6", "expand", "Ampliar"), ("f10", "quit", "Salir"),
            ("f7", "files", "Archivos"), ("f8", "diff", "Diff"), ("f9", "settings", "Ajustes"),
            ("f11", "alert", "Abrir aviso"), ("f12", "services", "Servicios"), ("ctrl+n", "free", "Sesión libre"),
            ("ctrl+g", "agent_links", "Control local"),
            ("alt+j", "jobs", "Tareas programadas"), ("alt+c", "connections", "Conexiones"),
            ("alt+u", "update_trama", "Actualizar y reiniciar"),
            ("ctrl+t", "new_tab", "Nueva pestaña"), ("ctrl+w", "close_tab", "Cerrar pestaña"),
            ("ctrl+pageup", "cycle(-1)", "Anterior"), ("ctrl+pagedown", "cycle(1)", "Siguiente"),
        ]
    ] + [("s", "recent", "Sesiones recientes"), ("c", "clone", "Clonar"), ("a", "add", "Añadir"), ("n", "create", "Crear"), ("r", "baseline", "Revisar con Codex"), ("m", "edit", "Modificar"),
         ("b", "branch", "Crear rama"), ("p", "pull_request", "Pull request"),
         ("d", "develop", "Desarrollar"), ("u", "upload", "Subir"), ("escape", "back", "Volver")]

    def __init__(self, home=None):
        super().__init__()
        data = Path(os.getenv("XDG_DATA_HOME", Path.home() / ".local/share")) / "trama"
        self.reset_git()
        self.store = Store(home or data)
        self.connections = Connections()
        self.web = LocalWeb(self)
        self.ready_fd = None
        self.updating = False
        self.offer = None
        self.release_check = None
        self.prefs = Preferences.load(self.store.home)
        self.apply_palette(self.prefs.theme)
        self.pages = [ProjectTab()]
        self.page = 0
        self.mux = Tmux(self.store.server, self.warn_permissions, home=self.store.home)
        self.control = Control(self)
        self.mux.control = self.control
        self.init_activity()
        self.start = Path(os.getenv("TRAMA_START_DIR", os.getcwd()))
        self.project = None
        self.key = ""
        self.agent = None
        self.items = []
        self.listed = []
        self.search_cache = {}
        self.no_matches = False
        self.agents = []
        self.catalogs = {}
        self.closing_roots = set()
        self.pending_delete = None
        self.projects = []
        self.recent = []
        self.saved = []
        self.history_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="trama-history")
        self.history_scan = None
        self.category = "all"
        self.busy = False
        self.view = "main"
        self.doc = 0
        self.last = {}

    def compose(self):
        with Horizontal(id="bar"):
            yield Static("◢◤ TRAMA", id="brand")
            yield Button("F1 Proyectos", id="home")
            yield Static("", id="crumb", markup=False)
            yield Button("", id="git-base")
            yield Button("↻", id="update-base")
            yield Static("", id="bar-space")
            yield Button("＋ Sesión libre", id="free", tooltip="Ctrl+N")
            yield IssueButton("Resolver incidencia", id="issue", disabled=True)
            yield Button("F5 Terminal", id="shell")
            yield ConnectionButton("Conexiones", id="connections")
            yield Button("F9 Ajustes", id="settings")
            yield Button("F10 Salir", id="quit")
            yield BrowserButton("×", id="browser")
            yield Button("", id="update-trama")
        with Horizontal(id="tab-line"):
            yield Button("‹", id="prev-tab")
            yield TabStrip("", id="tabstrip")
            yield Button("›", id="next-tab")
            yield Button("＋", id="new-tab", tooltip="Ctrl+T")
            yield Button("Alt+J", id="jobs")
        yield Static("", id="git-note", markup=False)
        with Vertical(id="job-panel"):
            yield Static("Tareas programadas", id="job-title", classes="heading")
            with Horizontal(id="job-controls"):
                yield Input(id="job-search")
                yield Button("Programar tarea", id="schedule", classes="cta")
            with VerticalScroll(id="job-scroll"):
                yield Static("", id="job-list", markup=False)
        with Center(id="dashboard"):
            self.scenery = Scenery(id="scenery")
            yield self.scenery
            with GlassColumn(id="library"):
                yield GlassLabel("", id="wordmark")
                with GlassRow(id="intro"):
                    with GlassColumn(id="title"):
                        yield GlassLabel("Proyectos", classes="heading", id="projects-label")
                        yield GlassLabel("", classes="muted", id="count")
                    yield Button("⑂ Clonar URL", id="clone", classes="secondary", tooltip="C")
                    yield Button("＋ Añadir carpeta", id="add", classes="cta")
                yield GlassList(id="projects")
                with GlassColumn(id="empty-project"):
                    yield GlassLabel("Abre una carpeta o clona un repositorio de Git.", classes="muted", id="first-copy")
                    with GlassCenter(classes="wrap"):
                        yield Button("Elegir carpeta  →", id="first", classes="secondary")
                with GlassRow(id="history-head"):
                    yield GlassLabel("", id="recent-title", classes="heading")
                    yield Button("", id="history-filter")
                yield GlassList(id="recent")
                yield GlassLabel("Sin sesiones recientes", id="no-recent", classes="muted")
                yield GlassLabel("Las sesiones siguen abiertas al salir de Trama.", classes="muted", id="hint")
        with Horizontal(id="work"):
            with Vertical(id="left"):
                yield Button("Árbol Git", id="toggle-git-tree", classes="secondary")
                yield Button("", id="expand-git-tree", classes="secondary")
                with GitScroll(id="git-scroll"):
                    yield Static("", id="git-history", markup=False)
                with Vertical(id="catalog"):
                    yield Static("ESPECIFICACIONES", id="specs-label", classes="section")
                    yield Button("Nueva especificación", id="create", classes="cta")
                    yield Static("", id="source", markup=False)
                    with Grid(classes="view-tabs", id="filters"):
                        yield Button("Todas", id="all")
                        yield Button("Cambios", id="changes")
                        yield Button("Vigentes", id="base")
                        yield Button("Pendientes", id="pending")
                    yield Input(id="spec-search")
                    with Vertical(classes="tabs", id="change-filters"):
                        for status in self.change_filters:
                            yield Button("", id="filter-" + status)
                    yield Static("", id="spec-header")
                    yield SpecList(id="specs")
                    yield Static("", classes="muted", id="empty-list")
            yield Divider("┃", name="left", id="split-left")
            with Vertical(id="center"):
                with Vertical(id="detail"):
                    yield Static("", id="spec-title", markup=False, classes="heading")
                    with Horizontal(id="git-row"):
                        yield Static("", id="branch", markup=False)
                        yield Button("Crear rama", id="make-branch", classes="secondary", tooltip="B")
                        yield Button("± Diff", id="diff", tooltip="F8")
                        yield Button("↑ Subir", id="upload", classes="cta", tooltip="Revisar y subir esta rama  U")
                        yield Link("", id="existing-pr")
                        yield Button("Pull request", id="pull-request", classes="secondary", tooltip="Pull request  P")
                    with Horizontal(id="controls"):
                        yield Button("Modificar", id="edit", classes="secondary", tooltip="Modificar especificación  M")
                        yield Button("Desarrollar", classes="cta", id="develop", tooltip="Desarrollar especificación  D")
                        yield Button("Comprobar conflictos", classes="secondary", id="check-conflicts")
                        yield Button("Retomar", id="resume", classes="secondary")
                    with Horizontal(id="entry-actions"):
                        yield Button("Marcar como completada", id="complete", classes="secondary")
                        yield Button("Borrar", id="delete-spec", classes="secondary")
                    with Horizontal(classes="tabs", id="docs"):
                        yield Button("‹", id="prev")
                        yield Static("", id="document", markup=False)
                        yield Button("›", id="next")
                        yield Button("Copiar", id="copy-doc")
                        yield Button("Editar", id="edit-doc")
                    with VerticalScroll(id="reader"):
                        yield Document("", id="body", markup=False)
                with Vertical(id="welcome"):
                    yield Static("◇", id="glyph")
                    yield Static("", classes="heading", id="welcome-title")
                    with Center(id="welcome-copy"):
                        yield Static("", classes="muted", id="welcome-text")
                    with Center(classes="wrap", id="baseline-action"):
                        yield Button("Revisar con Codex", id="baseline", classes="cta", tooltip="R")
                    with Center(classes="wrap", id="welcome-action"):
                        yield Button("Crear una especificación", id="begin", tooltip="N")
                with Vertical(id="session"):
                    with Horizontal(classes="tabs", id="tools"):
                        yield Button("‹ F2", id="leave")
                        yield Static("", id="agent-title", markup=False)
                        yield Button("Copiar vista", id="copy-terminal")
                        yield Button("Pegar", id="paste-terminal", tooltip="Ctrl+V")
                        yield Button("Cerrar", id="close-dead")
                        yield Button("⛶ F6", id="expand")
                    yield Console(id="terminal", markup=False)
                with Vertical(id="shell-panel"):
                    with Horizontal(classes="tabs", id="shell-tools"):
                        yield Static("Terminal", id="shell-title")
                        yield Button("Copiar", id="copy-shell", tooltip="Ctrl+C")
                        yield Button("Pegar", id="paste-shell", tooltip="Ctrl+V")
                        yield Button("Ocultar", id="hide-shell", tooltip="F5")
                    yield Console(id="shell-terminal", markup=False)
            yield Divider("┃", name="right", id="split-right")
            with VerticalScroll(id="right"):
                yield Static("ACTIVIDAD", id="activity-label", classes="section")
                with MapScroll(id="map-scroll"):
                    yield Map(id="map")
                yield Static("", id="legend")
                with Vertical(id="trail"):
                    yield Static("", id="trail-heading", classes="heading")
                    yield Static("", id="trail-start")
                    yield Vertical(id="trail-tasks")
                    yield Static("", id="trail-push")
                    yield Static("", id="trail-pr")
                    yield Link("", id="trail-link")
                    yield Button("", id="trail-create")
                    yield Static("", id="trail-base")
                yield Static("PROGRESO", classes="section", id="progress-head")
                yield Static("", id="summary")
                yield Vertical(id="tasks")
                yield Static("", id="empty-plan", classes="muted")
            yield Divider("┃", name="files", id="split-files")
            with Vertical(id="files"):
                with Horizontal(id="file-head"):
                    yield Static("ARCHIVOS", id="files-label", classes="section")
                    yield Button("↗", id="open-path", tooltip="xdg-open  O")
                    yield Button("↻", id="reload-tree")
                    yield Button("×", id="hide-files")
                with Horizontal(id="tree-actions", classes="view-tabs"):
                    yield Button("Rama", id="tree-branch")
                    yield Button("Proyecto", id="tree-project")
                yield Static("Sin archivos", id="no-files", classes="muted")
                yield FileTree(id="tree")
            yield Divider("┃", name="services", id="split-services")
            with Vertical(id="services"):
                with Horizontal(id="service-head"):
                    yield Static("SERVICIOS", id="services-label", classes="section")
                    yield Button("↻", id="reload-services")
                    yield Button("×", id="hide-services")
                with Horizontal(classes="view-tabs", id="port-filter"):
                    yield Button("Desarrollo", id="dev-ports")
                    yield Button("Todos", id="all-ports")
                yield Services(id="service-list")
        with Horizontal(id="footer"):
            for id in FOOTER_ACTIONS:
                yield Button("", id=id)
            yield Static("", id="keys")
            yield Static("", id="credit", markup=False)
            yield AlertBell("🔔", id="agent-alert", name=self.tr("Avisos"))

    async def on_mount(self):
        self.web.start()
        self.terminal = self.w("terminal")
        try:
            jobs.recover(self.store)
        except ERRORS as exc:
            self.notify(str(exc), severity="error")
        self.bottom = self.w("shell-terminal")
        self.w("scenery").start_playback()
        self.labels = {}
        for id in ("home", "settings", "quit", "add", "first", "create", "edit", "develop", "resume", "complete", "delete-spec",
                   "close-dead", "upload", "begin", "projects-label",
                   "all", "changes", "base", "pending", "first-copy", "hint", "specs-label", "activity-label", "progress-head",
                   "copy-shell", "paste-shell", "hide-shell",
                   "files-label", "no-files", "services-label", "dev-ports", "all-ports", "clone", "free", "no-recent"):
            widget = self.w(id)
            self.labels[id] = str(widget.label) if isinstance(widget, Button) else str(widget.content)
        self.apply_palette(self.prefs.theme)
        self.localize()
        self.show_dashboard()
        self.restore_pages()
        # Legacy tmux sessions have no record of an open tab. They remain available in F3.
        opened = self.store.free_tabs()
        for agent in reversed(self.agents):
            if agent.standalone and agent.name in opened and not any(t.session == agent.name for t in self.pages):
                self.pages.append(ProjectTab(session=agent.name))
        self.w("tabstrip").draw()
        self.set_interval(1, self.poll)
        self.set_interval(0.10, self.paint)
        self.set_interval(.16, self.animate_work)
        await self.control.open()
        self.call_after_refresh(self.first_view)

    def _display(self, screen, renderable):
        super()._display(screen, renderable)
        for dirty in self.web.views:
            dirty.set()

    def first_view(self):
        if self.ready_fd is not None:
            try:
                os.write(self.ready_fd, b"1")
            finally:
                os.close(self.ready_fd)
                self.ready_fd = None
        if os.environ.pop("TRAMA_ROLLBACK", ""):
            self.notify(self.tr("No se pudo iniciar la actualización. Se recuperó la versión anterior."),
                        severity="error")
        if updates.managed(self.free_root):
            self.set_timer(5, self.start_release_check)

    def start_release_check(self):
        self.release_check = asyncio.create_task(self.check_releases())

    async def check_releases(self):
        offer = await releases.check()
        if offer and self.is_running and self.terminal.is_attached:
            self.offer = offer
            self.layout_panels()

    def action_update_trama(self):
        if not self.offer or self.updating or len(self.screen_stack) != 1:
            return
        self.updating = True
        self.layout_panels()
        self.run_worker(self.install_update())

    async def install_update(self):
        try:
            prepared = await asyncio.to_thread(updates.prepare, self.free_root, self.offer)
        except Exception:
            self.updating = False
            self.layout_panels()
            self.notify(self.tr("No se pudo actualizar Trama. Vuelve a intentarlo."), severity="error")
            return
        self.exit((prepared, self.page_state()))

    @property
    def bar_width(self):
        width = self.size.width
        if self.offer:
            width -= 25 if width >= 145 else 4
        return width

    def _end_update(self):
        # Keep the graphics inside Textual's synchronized terminal update.
        try:
            if self.graphics and hasattr(self, "scenery"):
                layout = self.scenery.graphics_layout()
                self.graphics.paint(self._driver, layout, self.scenery.repaint_art)
                self.scenery.repaint_art = False
        finally:
            super()._end_update()

    async def on_unmount(self):
        await self.web.close()
        await self.control.close()
        if self.release_check:
            self.release_check.cancel()
            await asyncio.gather(self.release_check, return_exceptions=True)
        await self.connections.close()
        self.sync_terminal(None)
        await self.close_alerts()
        self.activity_pool.shutdown(wait=False, cancel_futures=True)
        self.history_pool.shutdown(wait=False, cancel_futures=True)
        self.store.db.close()

    def w(self, id):
        return self.screen_stack[0].query_one("#" + id)

    def show(self, **widgets):
        for id, display in widgets.items():
            self.w(id.replace("_", "-")).display = display

    def change(self, id, value):
        if isinstance(value, str) and id not in ("crumb", "spec-title", "agent-title", "branch"):
            value = self.tr(value)
        if self.last.get(id) != value:
            self.w(id).update(value)
            self.last[id] = value

    def options(self, id, rows, selected=None):
        widget = self.w(id)
        if rows != self.last.get(id):
            index = widget.highlighted or 0
            widget.clear_options().add_options(rows)
            if rows:
                widget.highlighted = min(index, len(rows) - 1)
            self.last[id] = rows
        if selected is not None and widget.highlighted != selected:
            widget.highlighted = selected

    def layout_panels(self):
        home = self.at_home
        free = self.active_page.free
        width = self.size.width
        independent = self.agent and self.agent.independent
        scheduled = self.active_page.jobs
        self.w("jobs").tooltip = self.tr("Tareas programadas") + "  Alt+J"
        self.w("jobs").label = self.tr("Tareas") + " Alt+J" if width >= 80 else "Alt+J"
        self.show(dashboard=home, job_panel=scheduled, work=not home and not scheduled, show_specs=bool(self.project), progress=bool(self.project),
                  shell=bool(self.project), free=True, issue=bool(self.project), leave=not free, expand=not free,
                  detail=not self.agent and bool(self.current),
                  session=bool(self.agent), welcome=not self.agent and not self.current,
                  left=not free and (self.view == "left" or (self.view == "main" and width >= (111 if self.agent else 80))),
                  center=self.view in ("main", "full"),
                  right=self.view == "right" or (self.view == "main" and not independent and width >= (76 if self.agent else 80)))
        self.show(show_files=bool(self.project), show_services=bool(self.project), credit=home)
        self.w("footer").set_class(home, "home")
        self.w("bar").set_class(home and self.size.height < 21, "low")
        if home or free or scheduled:
            self.show(files=False, services=False, split_left=False, split_right=False,
                      split_files=False, split_services=False)
        else:
            if self.view == "main":
                for side in self.active_page.hidden:
                    self.w(side).display = False
            self.arrange_sidebars()
        self.w("expand-git-tree").label = self.tr("Reducir" if self.view == "left" else "Ampliar")
        self.draw_alerts()
        self.w("tabstrip").draw()
        compact = not home and self.w("work").has_class("compact")
        if compact != self.last.get("compact"):
            self.w("create").label = self.tr("＋ Nueva  N" if compact else "Nueva especificación")
            self.last["compact"] = compact
        self.layout_bar()
        reading = self.agent and not independent and self.current
        if reading:
            self.w("leave").label = "‹ " + self.tr("F2 Leer spec" if self.w("center").has_class("tight")
                                                   else "F2 Volver a leer la especificación")
        else:
            self.w("leave").label = "‹ " + self.tr("F2 Especificaciones")
        self.w("leave").tooltip = self.tr("F2 Volver a leer la especificación" if reading else "F2 Especificaciones")
        self.w("copy-doc").label = self.tr("Copiar")
        self.w("edit-doc").label = self.tr("Editar")
        self.w("copy-terminal").label = self.tr("Copiar vista")
        self.w("paste-terminal").label = self.tr("Pegar")
        self.w("copy-terminal").display = free or not self.w("center").has_class("narrow")
        self.w("detail").set_class(self.size.height > 26, "spacious")
        if home:
            self.size_library()
        hint = "A Carpeta  C Clonar  S Recientes" if home else (
            "F6 Ampliar" if self.agent else "N Crear   M Modificar   D Desarrollar")
        if not home and not self.agent and width < 110:
            hint = "N · M · D" if width < 96 else "N Crear  M Modificar  D Desarrollar"
        if not home and not self.agent and not self.current and not any(s.kind == "specs" for s in self.items):
            hint = "R Revisar   N Crear"
        if self.project and not self.agent and specs.read_only(self.project, self.items):
            hint = "Git · Solo lectura"
        if scheduled:
            hint = "Tab · Enter"
        if free:
            hint = "Ctrl+N Nueva sesión"
        self.layout_footer(reading, hint if self.view in ("main", "full") else "Esc Volver")

    def layout_bar(self):
        width = self.size.width
        update = self.w("update-trama")
        update.display = bool(self.offer)
        if self.offer:
            label = self.tr("Actualizando…" if self.updating else "Actualizar y reiniciar")
            update.label = label if width >= 145 else "…" if self.updating else "⇧"
            update.tooltip = f"{label} · Trama {self.offer.version}  Alt+U"
            update.disabled = self.updating
        width = self.bar_width
        with_base = bool(self.project) and not specs.read_only(self.project, self.items)
        self.w("bar").set_class(with_base, "with-base")
        self.w("bar").set_class(bool(self.offer) and width < 50, "tight-update")
        self.show(git_base=with_base, update_base=with_base)
        # Reserve the actual branch and update widths before expanding labels.
        available = width - 2 - 3  # Bar padding and browser button.
        if with_base:
            available -= self.render_base(width)
        if not self.project:
            # The issue and terminal buttons are only present in a project.
            available += 34
        self.w("bar").set_class(available < 98, "compact")
        self.w("home").label = "F1" if available < 62 else self.tr("F1 Proyectos")
        self.w("free").label = self.tr("＋ Sesión libre") if available >= 80 else "＋ AI" if available >= 32 else "＋"
        self.w("free").tooltip = self.tr("＋ Sesión libre") + "  Ctrl+N"
        issue = self.w("issue")
        issue.disabled = not self.project or self.busy
        issue.tooltip = self.tr("Resolver incidencia")
        issue.label = self.tr("Resolver incidencia" if available >= 70 else "Incidencia") if available >= 52 else "!"
        self.w("shell").label = "F5 Terminal" if available >= 88 else "F5 >_" if available >= 32 else "F5"
        connections = self.w("connections")
        connections.tooltip = self.tr("Conexiones") + "  Alt+C"
        connections.label = self.tr("Conexiones") if available >= 105 else "⇄"
        self.w("settings").label = self.tr("F9 Ajustes") if available >= 98 else "⚙ F9"
        self.w("quit").display = width >= 80
        self.w("crumb").display = not self.at_home and available >= 106
        self.w("brand").display = available >= 122

    def layout_footer(self, reading, hint):
        bell = self.w("agent-alert")
        bell_width = max(5, cell_len(str(bell.label)) + bell.styles.padding.width)
        bell.styles.width = bell_width
        available = self.size.width - self.w("footer").styles.padding.width - bell_width - bell.styles.margin.width
        labels = {}
        for id, (icon, label) in FOOTER_ACTIONS.items():
            button = self.w(id)
            if not button.display:
                continue
            available -= cell_len(icon + " ") + button.styles.margin.width
            if id == "show-specs" and reading:
                label = "F2 Leer especificación"
            labels[id] = self.tr(label)

        credit = self.w("credit")
        if credit.display:
            available -= cell_len(str(credit.content)) + 1
        # Shorten the document hint before abbreviating the main actions.
        full_width = sum(map(cell_len, labels.values()))
        if hint.startswith("N Crear ") and full_width + cell_len(self.tr(hint)) > available:
            hint = "N · M · D"
        self.change("keys", hint)
        hint_width = cell_len(self.last["keys"])
        keys = {id: label.partition(" ")[0] for id, label in labels.items()}
        self.w("keys").display = sum(map(cell_len, keys.values())) + hint_width <= available
        if self.w("keys").display:
            available -= hint_width

        def fits(extra=0):
            return sum(map(cell_len, labels.values())) + extra * len(labels) <= available

        padding = 2 if fits(2) else 0
        if not fits() and "show-specs" in labels:
            labels["show-specs"] = self.tr("F2 Leer spec") if reading else "F2 Specs"
        for id in ("show-history", "show-services"):
            if not fits() and id in labels:
                labels[id] = keys[id]
        if not fits():
            labels = keys

        for id, label in labels.items():
            icon, _ = FOOTER_ACTIONS[id]
            key, space, name = label.partition(" ")
            text = Text.assemble(icon + " ", (key, "bold"), space + name)
            button = self.w(id)
            button.label = text
            button.styles.width = text.cell_len + padding

    def on_resize(self):
        self.call_after_refresh(self.refresh_layout)

    def refresh_layout(self):
        if hasattr(self, "terminal") and self.terminal.is_attached:
            self.layout_panels()
            if self.project:
                self.render_specs(self.current)
            elif self.at_home:
                self.dashboard(resizing=True)

    @property
    def current(self):
        return specs.locate(self.items, self.key)

    @property
    def local_agents(self):
        return [a for a in self.agents if a.project == self.project and not a.standalone]

    def linked(self, item):
        return [a for a in self.local_agents if specs.locate(self.items, a.key) == item]

    def development(self, item):
        return next((a for a in self.linked(item) if a.mode == "develop" and a.name not in self.failed), None)

    def development_state(self, item):
        running = any(a.mode == "develop" and (a.name in self.working or a.name in self.waiting)
                      for a in self.linked(item))
        return item.state(running)

    def state(self, item):
        if any(a.name in self.waiting for a in self.linked(item)):
            return "Espera respuesta"
        return item.state(any(a.name in self.working for a in self.linked(item)))

    def resume_agent(self, item):
        name = self.active_page.read_session
        if name:
            for agent in self.linked(item):
                if agent.name == name:
                    return agent
        return self.preferred_agent(item)

    def catalog_order(self, item):
        # Use OpenSpec progress before transient agent badges or translation.
        progress = item.state()
        state = self.git_states.get(item.branch)
        if item.kind == "draft":
            priority = 3
        elif progress == "Pendiente":
            priority = 0
        elif (progress == "Hecha" and item.branch and state
              and state.integrated is False and state.pending_push is True):
            priority = 1
        else:
            priority = 2
        # Keep the previous archive-last order within each stable group.
        return priority, item.kind == "archive"

    def preferred_agent(self, item):
        linked = self.linked(item)
        for group in (self.waiting, self.working, self.completed):
            for agent in linked:
                if agent.name in group:
                    return agent
        return self.development(item) or next(iter(linked), None)

    def is_working(self, agent):
        return agent is not None and agent.name in self.working

    def matches_change(self, item, status):
        if status == "working":
            return self.is_working(self.preferred_agent(item))
        if status == "push":
            return self.pending_push(item.branch)
        if status == "pr":
            return self.needs_pr(item.branch)
        return True

    spin_index = 0
    frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def animate_work(self):
        if not self.is_running or not self.working or not self.project or len(self.screen_stack) > 1:
            return
        self.spin_index = (self.spin_index + 1) % len(self.frames)
        frame = self.frames[self.spin_index]
        if self.w("left").display:
            self.w("specs").refresh_spinners()
        if not self.agent and self.current:
            agent = self.resume_agent(self.current)
            if agent and agent.name in self.working:
                self.w("resume").label = frame + " " + self.tr("Retomar")

    def dashboard(self, resizing=False):
        self.draw_alerts()
        self.w("tabstrip").draw()
        logo = Text()
        for line, color in zip(("▀▀█▀▀  █▀▀█  ▄▀▀▄  █▄ ▄█  ▄▀▀▄", "  █    █▄▄▀  █▄▄█  █ ▀ █  █▄▄█", "  ▀    ▀  ▀  ▀  ▀  ▀   ▀  ▀  ▀"),
                               ("logo-top", "logo-mid", "accent")):
            logo.append(line + "\n", "bold " + self.tones[color])
        self.change("wordmark", logo)
        # A drag can generate dozens of resize events between regular polls.
        if not resizing:
            self.projects = self.store.projects()
            self.catalogs = {p: self.store.catalog(p, self.store.branches(p), include_tasks=False)
                             for p in self.projects}
        rows = []
        for path in self.projects:
            items = self.catalogs[path]
            count = sum(item.kind == "changes" for item in items)
            bases = sum(item.kind == "specs" for item in items)
            live = sum(a.project == path and not a.standalone for a in self.agents)
            status = f"{count} cambio{'s' if count != 1 else ''} · {bases} vigente{'s' if bases != 1 else ''}"
            if not path.is_dir():
                status = "Carpeta no disponible"
            elif specs.read_only(path, items):
                status += " · Git (solo lectura)"
            if self.prefs.language == "en":
                status = (f"{count} changes · {bases} current" + (" · Git (read only)" if specs.read_only(path, items) else "")) if path.is_dir() else self.tr("Carpeta no disponible")
            badge = self.tab_badge(path, [a for a in self.agents if a.project == path and not a.standalone])
            icon = (" " + badge[0] + "  ", badge[1]) if badge else (" ▰  ", self.tones["accent"])
            row = Text.assemble(icon, (path.name or "/", "bold"))
            if live:
                row.append(f"  ● {live}", self.tones["primary"])
            if self.size.width >= 90:
                row.truncate(29, overflow="ellipsis", pad=True)
                row.append(status, self.tones["muted"])
                if items and row.cell_len < 60:
                    row.pad_right(61 - row.cell_len)
                    for item in items[:12]:
                        row.append("▪", self.state_colors[item.state()])
            else:
                row.append("   " + status, self.tones["muted"])
            row.truncate(self.row_width(),overflow="ellipsis")
            if self.size.height >= 32:
                directory = Text("    " + short(path), self.tones["muted"])
                directory.truncate(self.row_width(),overflow="ellipsis")
                row.append("\n")
                row.append_text(directory)
            rows.append(row)
        self.options("projects", rows)
        self.render_history()
        self.show(projects=bool(rows), empty_project=not rows)
        count = len(rows)
        live = len(self.agents)
        if self.prefs.language == "en":
            summary = f"{count} folder{'s' if count != 1 else ''} · {live} session{'s' if live != 1 else ''}"
        else:
            summary = f"{count} carpeta{'s' if count != 1 else ''} · {live} " + ("sesión" if live == 1 else "sesiones")
        self.change("count", summary)

    def session_title(self, title):
        badge = self.agent_badge(self.agent)
        label = Text()
        if badge:
            label.append(badge[0] + " " + self.tr(badge[2]) + "  ·  ", "bold " + badge[1])
        label.append(title)
        self.change("agent-title", label)

    def poll_free_tab(self):
        tab = self.active_page
        agent = next((a for a in self.agents if a.name == tab.session), None)
        if not agent:
            self.store.set_free_tab(tab.session, False)
            tab.session = ""
            self.notify(self.tr("La sesión ha terminado."))
            self.show_dashboard()
            return
        if self.agent != agent:
            self.agent = agent
            self.terminal.connect(self.mux, agent.name)
            self.show(close_dead=False)
            self.terminal.focus()
        label = self.tr(agent.tab_label)
        self.change("crumb", " / " + label)
        self.session_title(TOOLS[agent.tool] + "  /  " + label + " · " + agent.name[-5:])
        self.layout_panels()

    def poll(self):
        if not self.is_running or not self.terminal.is_attached:
            return
        try:
            sessions = self.mux.sessions()
        except ERRORS:
            sessions = {a.name for a in self.agents}
        self.agents = self.store.active(sessions)
        if self.bottom.name_id and self.bottom.name_id not in sessions:
            self.hide_shell()
        self.control.prune(sessions)
        self.update_activity()
        self.poll_bases()
        if self.active_page.jobs:
            self.render_jobs()
            self.layout_panels()
            return
        if self.active_page.free:
            self.poll_free_tab()
            return
        if not self.project:
            self.dashboard()
            return
        self.branches = self.store.branches(self.project)
        self.items = self.store.catalog(self.project, self.branches,
                                        active_keys={a.key for a in self.local_agents},
                                        include_inactive_drafts=self.category == "changes")
        self.update_git()
        if self.active_page.git_tree:
            self.refresh_git_tree()
        self.store.associate(self.local_agents, self.items)
        self.agents = self.store.active(sessions)
        if self.agent:
            reviewing = self.agent.mode == "baseline"
            self.agent = next((a for a in self.local_agents if a.name == self.agent.name), None)
            if self.agent:
                if not self.agent.independent:
                    self.key = self.agent.key
                current = self.current
                title = self.agent.title
                if not self.agent.independent and current and current.branch and current.kind != "draft":
                    title = title.partition(" · ")[0] + " · " + current.title
                mode, _, name = title.partition(" · ")
                if self.agent.native:
                    name = next((s.title for s in self.saved if s.key == self.agent.native), name)
                prefix = "" if self.agent.mode == "shell" else TOOLS[self.agent.tool] + "  /  "
                self.session_title(prefix + self.tr(mode) + " · " + self.tr(name))
            else:
                self.view = "main"
                if reviewing:
                    available = any(s.kind == "specs" for s in self.items)
                    self.category = "base" if available else "all"
                    self.key = ""
                    self.notify(self.tr("Especificaciones vigentes creadas." if available else
                                        "No se crearon especificaciones."))
                else:
                    self.notify(self.tr("La sesión ha terminado."))
        self.filter_specs()

    @on(Input.Changed, "#spec-search")
    def search_changed(self, event):
        if self.project and not self.active_page.git_tree and event.value == event.input.value:
            self.active_page.query = event.value
            self.agent = None
            self.filter_specs()

    def in_category(self, item):
        if self.category == "pending":
            return item.kind != "specs" and self.state(item) == "Pendiente"
        if self.category == "changes":
            return item.kind in ("draft", "changes")
        return self.category == "all" or item.kind == "specs"

    def filter_specs(self):
        item = self.current
        if item:
            self.key = item.key
            if self.category == "changes" and item.kind == "archive":
                # Archiving removes the row without switching the filter to All.
                item = None
            elif self.category != "pending" and not self.in_category(item):
                self.category = "all"
        if self.category == "all":
            category = sorted(self.items, key=self.catalog_order)
        else:
            category = [s for s in self.items if self.in_category(s)]
        self.listed = specs.search(category, self.active_page.query, self.search_cache)
        filtered = self.category == "changes" and self.change_filter != "all"
        if filtered:
            self.listed = [s for s in self.listed if self.matches_change(s, self.change_filter)]
        # Keep an emptied search visible after deletion, but preserve the
        # welcome actions when searching a project that was already empty.
        page = self.active_page
        if self.listed or page.deleted_search != (self.category, page.query):
            page.deleted_search = None
        self.no_matches = bool(filtered or category or page.deleted_search) and not self.listed
        self.selected_index = next((i for i, s in enumerate(self.listed) if s.key == self.key), None)
        keep_document = filtered and item and not self.active_page.query.strip()
        if self.selected_index is None and not self.agent and not keep_document:
            if self.listed:
                self.selected_index = 0
                item = self.listed[0]
            else:
                item = None
            if self.key or item:
                self.w("reader").scroll_home(animate=False)
                self.w("right").scroll_home(animate=False)
            self.key = item.key if item else ""
            self.doc = 0
        self.layout_panels()
        self.render_specs(item)

    def render_spec_table(self, item):
        widget = self.w("specs")
        widget.layout_header(bool(self.listed))
        states = [self.state(s) for s in self.listed]
        index = self.selected_index
        start = (index or 0) // SPEC_PAGE_SIZE * SPEC_PAGE_SIZE
        page = self.listed[start:start + SPEC_PAGE_SIZE]
        rows, keys = [], []
        if start:
            keys.append("page:" + self.listed[start - 1].key)
            rows.append(Text("  ‹ " + self.tr("Anterior"), self.tones["accent"]))
        for i, s in enumerate(page, start):
            keys.append(s.key)
            state = states[i]
            agent = self.preferred_agent(s)
            status = "Borrador" if s.kind == "draft" else state
            mark = {"Hecha": "✓", "Espera respuesta": "?"}.get(state, "●" if agent else "▪")
            color = self.state_colors[state]
            working = self.is_working(agent)
            if working:
                mark, color, status = self.frames[0], self.tones["accent"], "Trabajando"
            elif agent and agent.name in self.completed and s.kind != "archive":
                mark, color, status = "✓", self.tones["finished"], "Turno listo"
            elif agent and agent.name in self.failed:
                mark, color, status = "!", self.tones["error"], "Error"
            label = Text.assemble((mark + " ", color), (self.tr(status), color if agent else self.tones["muted"]))
            git_info = Text("⑂ " + self.tr(self.git_label(s)), self.tones["muted"])
            if s.branch:
                git_info.append("\n").append(self.integration_label(s))
            rows.append(widget.compose_row(len(rows), s, label, git_info, working))
        end = start + len(page)
        if end < len(self.listed):
            keys.append("page:" + self.listed[end].key)
            rows.append(Text("  " + self.tr("Siguiente") + " ›", self.tones["accent"]))
        opened = item.key if item and index is not None else None
        if widget.opened != opened or index != self.w("map").selected:
            self.call_after_refresh(self.w("map").reveal_selection)
        if rows != self.last.get("specs") or keys != self.last.get("spec-keys"):
            widget.set_rows(keys, rows, opened)
            self.last["specs"] = rows
            self.last["spec-keys"] = keys
        elif index is not None and widget.opened != opened:
            widget.highlighted = keys.index(opened)
        widget.opened = opened
        self.show(specs=bool(rows), empty_list=not rows)
        return states, index

    def refresh_catalog(self):
        self.filter_specs()

    def show_catalog_mode(self):
        tree = self.active_page.git_tree
        self.show(catalog=not tree, git_scroll=tree, map_scroll=not tree, legend=not tree,
                  activity_label=not tree)
        self.show(expand_git_tree=tree)
        self.w("catalog").disabled = tree
        self.w("toggle-git-tree").label = self.tr("Especificaciones" if tree else "Árbol Git")

    def toggle_git_tree(self):
        tab = self.active_page
        if not tab.git_tree:
            self.remember_catalog()
        tab.git_tree = not tab.git_tree
        self.show_catalog_mode()
        self.w("toggle-git-tree").focus()
        if tab.git_tree:
            self.w("git-scroll").scroll_home(animate=False)
            self.refresh_git_tree()
        else:
            self.tree_context = self.tree_request = self.tree_result = None
            self.poll()
            self.call_after_refresh(self.restore_catalog, tab)

    def render_specs(self, item):
        self.show_catalog_mode()
        locked = specs.read_only(self.project, self.items)
        offer = not locked and not any(s.kind == "specs" for s in self.items)
        self.show(create=not locked, source=locked, welcome_action=not locked and not self.no_matches,
                  baseline_action=offer and not self.no_matches, map=not self.no_matches and not self.active_page.git_tree)
        title = "Sin especificaciones"
        description = "Describe tu idea y el agente preparará la propuesta y sus tareas."
        if locked:
            rev = self.items[0].source.revision[:8] if self.items and self.items[0].source else "sin copia local"
            self.change("source", f"Git · {self.tr(rev)}\n" + self.tr("Solo lectura"))
            title = "Repositorio sin copia de trabajo"
            description = "Abre una copia de trabajo con los archivos del proyecto para usar el agente."
        elif offer:
            title = "Sin especificaciones vigentes"
            description = "Codex documentará solo las funciones ya implementadas. El código se mantiene intacto."
            reviewing = any(a.mode == "baseline" for a in self.local_agents)
            self.w("baseline").label = self.tr("Retomar revisión" if reviewing else "Revisar con Codex")
            installed = reviewing or bool(shutil.which("codex"))
            self.w("baseline").disabled = not installed or self.busy
            if not installed:
                description = "Instala Codex para generar las especificaciones del código existente."
        if self.no_matches:
            title = "Sin coincidencias."
            description = "Prueba con otro texto o borra la búsqueda."
        self.change("welcome-title", title)
        self.change("welcome-text", description)
        self.w("change-filters").display = self.category == "changes"
        if self.category == "changes":
            for status, label in self.change_filters.items():
                button = self.w("filter-" + status)
                selected = status == self.change_filter
                button.set_class(selected, "selected")
                button.label = ("✓" if selected else "") + self.tr(label)
        states, index = self.render_spec_table(item)
        empty = {"base": "Sin especificaciones vigentes.", "pending": "Sin cambios pendientes."}
        self.change("empty-list", "Sin coincidencias." if self.no_matches else empty.get(self.category, "Aún no hay cambios."))
        for category in ("all", "base", "changes", "pending"):
            self.w(category).set_class(self.category == category, "selected")
        grid = ([s.key for s in self.listed], states, index)
        if grid != self.last.get("map"):
            self.w("map").draw(*grid)
            self.last["map"] = grid
        legend = Text()
        labels = [("Pendiente","Pendiente"),("En curso","Curso"),("En revisión","Revisión"),("Hecha","Hecha")]
        if self.category == "base":
            labels = []
        elif self.category == "changes":
            labels.remove(("Hecha", "Hecha"))
        if "Espera respuesta" in states:
            labels.append(("Espera respuesta", "Espera respuesta"))
        if "Vigente" in states:
            labels.append(("Vigente", "Vigente"))
        for i, (state, label) in enumerate(labels):
            if i:
                legend.append("  " if i % 2 else "\n")
            legend.append("■ ", self.state_colors[state])
            legend.append(self.tr(label), self.tones["muted"])
        self.change("legend", legend)
        self.track_change(item)
        self.render_trail(item)
        self.render_tasks(item)
        can_close = bool(item and not locked and item.kind == "changes" and item.plan_complete)
        can_delete = bool(item and not locked and not self.agent
                          and ((item.kind == "draft" and item.branch in self.branches)
                               or item.deletion_target(self.document_root(item))))
        self.show(entry_actions=can_close or can_delete, complete=can_close, delete_spec=can_delete)
        if can_close:
            self.w("complete").disabled = item.path.parents[2].resolve() in self.closing_roots
        if not item:
            self.w("edit-doc").display = False
            self.change("summary", Text(self.tr("Esperando especificación…" if self.agent else "Sin selección"), self.tones["muted"]))
            self.change("spec-title", "")
            self.change("document", "")
            self.last.pop("markdown", None)
            if self.w("body").source:
                self.w("body").show_markdown("")
            return
        total = len(item.tasks)
        state = self.state(item)
        color = self.state_colors[state]
        summary = Text.assemble((item.title + "\n", "bold"), (self.tr(state), color))
        if total:
            blocks = round(item.done * 20 / total)
            summary.append(f"   {item.done / total:.0%}", "bold")
            summary.append("\n" + "━" * blocks, color)
            summary.append("━" * (20 - blocks), self.tones["line"])
            summary.append(f"\n\n{self.tr('TAREAS')}    {item.done} / {total}", self.tones["muted"])
        self.change("summary", summary)
        ready = not locked and item.kind != "draft"
        self.render_review(item.branch if ready else "")
        if self.agent:
            return
        self.change("spec-title", item.title)
        agent = self.resume_agent(item)
        linked = bool(agent)
        if agent:
            badge = self.agent_badge(agent)
            button = self.w("resume")
            title = self.tr("Responder" if agent.name in self.waiting else "Retomar")
            button.label = (self.frames[self.spin_index] + " " if agent.name in self.working else
                            badge[0] + " " if badge else "") + title
            button.styles.color = badge[1] if badge else self.tones["primary"]
            button.tooltip = self.tr(badge[2]) + " · " + TOOLS[agent.tool] if badge else TOOLS[agent.tool]
        editable = not locked and item.kind not in ("archive", "draft")
        self.show(git_row=not locked, make_branch=ready and not item.branch,
                  upload=ready and (item.kind != "archive" or bool(item.branch)))
        narrow = self.w("center").has_class("tight")
        self.w("make-branch").label = "⑂ " + self.tr("Rama") if narrow else self.tr("Crear rama")
        self.w("diff").label = "Diff" if narrow else "± Diff"
        self.w("upload").label = self.tr("Subir" if narrow else "↑ Subir")
        self.w("make-branch").tooltip = self.tr("Crear rama") + "  B"
        self.w("pull-request").label = "PR" if narrow else "Pull request"
        self.w("branch").display = bool(item.branch) or not narrow
        label = "⑂ " + (item.branch or self.tr("Sin rama propia"))
        self.change("branch", "⑂ —" if not item.branch and self.w("center").has_class("narrow") else label)
        path = self.document_root(item)
        self.w("branch").tooltip = Text(label + "\n" + str(path))
        for button in ("upload", "make-branch", "pull-request"):
            self.w(button).disabled = self.busy
        checkable = ready and bool(self.checkable_review(item))
        self.show(controls=editable or linked or checkable, edit=editable,
                  develop=editable and not self.development(item),
                  check_conflicts=checkable, resume=linked)
        self.w("controls").set_class(linked and editable and not checkable, "linked")
        self.w("controls").set_class(checkable, "conflict")
        button = self.w("check-conflicts")
        button.label = self.tr("Comprobar conflictos")
        button.disabled = self.busy
        button.tooltip = self.tr("La comprobación no modifica tus archivos.")
        docs = item.documents()
        self.show(docs=bool(docs), prev=len(docs) > 1, next=len(docs) > 1)
        file = None
        if docs:
            self.doc %= len(docs)
            label, file = docs[self.doc]
            self.change("document", f"{self.tr(label)}   {self.doc + 1}/{len(docs)}")
            content = item.content(file)
        else:
            content = ("_No OpenSpec documents are linked to this entry yet._"
                       if self.prefs.language == "en" else
                       "_Esta entrada aún no tiene documentos de OpenSpec asociados._")
        self.w("edit-doc").display = not locked and item.editable(path, file, documents=docs)
        if self.last.get("markdown") != (item.key, file, content):
            self.w("body").show_markdown(content)
            self.last["markdown"] = (item.key, file, content)

    def document_root(self, item):
        return self.branches[item.branch].folder if item.branch else self.project

    def check_action(self, action, parameters):
        if action == "update_trama":
            return bool(self.offer) and len(self.screen_stack) == 1
        # Priority bindings run before Textual's modal key handling.
        if self.screen_stack and isinstance(self.screen, (MarkdownEditor, DeleteSpec)):
            return action in ("copy_selection", "select_field", "system_paste", "focus_next", "focus_previous")
        return super().check_action(action, parameters)

    def edit_document(self):
        item = self.current
        if not item or self.agent or len(self.screen_stack) != 1 or not self.w("edit-doc").display:
            return
        key, path, _ = self.last["markdown"]
        if item.key != key or not path:
            return
        try:
            document = specs.MarkdownFile.load(item, self.document_root(item), path)
        except (OSError, UnicodeError):
            self.notify(self.tr("No se pudo leer el archivo. Comprueba los permisos y la codificación UTF-8."),
                        severity="error")
            return

        def return_to_reader(_):
            self.key = key
            self.poll()
            if self.current and self.key == key:
                docs = self.current.documents()
                self.doc = next((i for i, (_, file) in enumerate(docs) if file == path), 0)
                self.render_specs(self.current)
                self.w("reader").focus()

        self.push_screen(MarkdownEditor(document, item.kind == "specs"), return_to_reader)

    def show_dashboard(self):
        self.next_history = 0
        self.project = self.agent = None
        self.reset_git()
        self.show(git_note=False)
        self.view = "main"
        self.key = ""
        self.items = []
        self.change("crumb", "")
        self.layout_panels()
        self.poll()
        self.w("projects" if self.projects else "recent" if self.recent else "add").focus()

    def action_diff(self):
        if self.project and self.current and len(self.screen_stack) == 1 and not specs.read_only(self.project, self.items):
            self.push_screen(DiffViewer(self.project, self.branches.get(self.current.branch), self.current.title))

    def open_document(self, item, root, document, origin=None):
        from .agent_protocol import Rejected
        index = dict(item.available(root)).get(document)
        if index is None or origin is not None and origin != item.origin(root):
            raise Rejected("target", "document")
        self.select(item.key, resume=False, document=index)
        if (not self.current or self.current.key != item.key or self.agent or
                dict(self.current.available(root)).get(document) != self.doc):
            raise Rejected("changed")
        return {"entry": item.key, "document": document, "origin": item.origin(root)}

    def select(self, key, *, resume=True, keep_list=False, document=0):
        if key != self.key:
            self.active_page.read_session = ""
        elif self.agent and not self.agent.independent:
            self.active_page.read_session = self.agent.name
        self.agent = None
        if not keep_list:
            self.view = "main"
        target = specs.locate(self.items, key) if key else None
        if target and not self.in_category(target):
            self.category = {"specs": "base", "archive": "all"}.get(target.kind, "changes")
        if key and not any(s.key == key for s in self.listed):
            self.change_filter = "all"
            if self.active_page.query:
                self.active_page.query = ""
                with self.w("spec-search").prevent(Input.Changed):
                    self.w("spec-search").value = ""
        self.key = key
        self.doc = document
        self.w("reader").scroll_home(animate=False)
        self.w("right").scroll_home(animate=False)
        self.poll()
        if (resume and key == self.key and self.current and self.current.kind not in ("archive", "draft")
                and not self.current.plan_complete):
            agent = self.preferred_agent(self.current)
            if (agent and not self.checkable_review(self.current)
                    and (agent.name in self.waiting or agent.mode == "develop" and agent.name not in self.failed)):
                self.connect(agent)
                return
        self.focus_specs()

    def focus_specs(self):
        if self.active_page.git_tree and self.w("left").display:
            self.w("toggle-git-tree").focus()
        elif self.selected_index is not None and self.w("left").display:
            self.w("specs").highlighted = self.w("specs").get_option_index(self.key)
            self.w("specs").focus()
        elif self.current:
            self.w("reader").focus()
        elif self.w("left").display and self.active_page.query:
            self.w("spec-search").focus()
        else:
            self.w("begin").focus()

    def action_clone(self):
        if self.at_home and len(self.screen_stack) == 1:
            parent = self.start.parent if self.start == Path(__file__).resolve().parents[1] else self.start
            self.choose_project(Clone(parent))

    def action_add(self):
        if self.at_home and len(self.screen_stack) == 1:
            self.choose_project(Folder(self.start))

    def choose_project(self, picker):
        def chosen(path):
            self.w("library").display = True
            if path:
                self.open_project(path)
            else:
                self.w("projects" if self.projects else "recent" if self.recent else "add").focus()

        self.w("library").display = False
        self.push_screen(picker, chosen)

    def action_specs(self):
        if not self.project or len(self.screen_stack) > 1:
            return
        self.active_page.hidden.discard("left")
        if self.view == "left":
            self.action_back()
        elif self.active_page.git_tree:
            if not self.w("left").display:
                self.view = "left"
                self.layout_panels()
            self.w("git-scroll").focus()
        elif self.view == "main" and self.w("left").display and self.current and not self.agent:
            if self.selected_index is None:
                self.w("specs" if self.listed else "spec-search").focus()
                return
            self.focus_specs()
            self.w("specs").scroll_to_highlight()
        elif self.size.width >= 80 or (self.agent and not self.agent.independent and self.current):
            self.select(self.key, resume=False)
        else:
            self.view = "left"
            self.layout_panels()
            self.w("specs" if self.listed else "spec-search").focus()

    def action_progress(self):
        if self.project and len(self.screen_stack) == 1:
            self.active_page.hidden.discard("right")
            if self.view == "right":
                self.action_back()
            else:
                self.layout_panels()
                if not self.w("right").display:
                    self.view = "right"
                self.layout_panels()
                self.render_specs(self.current)
                self.call_after_refresh(self.focus_progress)

    def focus_progress(self):
        viewport = self.w("map-scroll")
        (viewport if viewport.display and viewport.max_scroll_y else self.w("right")).focus()

    def action_expand(self):
        if self.project and len(self.screen_stack) == 1:
            self.view = "main" if self.view == "full" else "full"
            self.layout_panels()
            (self.terminal if self.agent else self.w("reader")).focus()

    def action_back(self):
        if self.view != "main":
            self.view = "main"
            self.layout_panels()
            target = "toggle-git-tree" if self.active_page.git_tree else "specs"
            (self.terminal if self.agent else self.w(target)).focus()
        elif self.agent:
            self.terminal.focus()
        else:
            self.action_home()

    def action_agent_links(self):
        if len(self.screen_stack) == 1:
            self.push_screen(Links())

    def action_connections(self):
        if len(self.screen_stack) == 1:
            self.push_screen(ConnectionPanel())

    def action_agents(self):
        if isinstance(self.screen, SessionHistory):
            self.screen.dismiss()
        elif len(self.screen_stack) == 1:
            self.poll()
            self.push_screen(SessionHistory(), lambda entry: self.resume_recent(entry) if entry else None)

    def action_shell(self):
        if not self.project or len(self.screen_stack) != 1:
            return
        if self.bottom.name_id:
            if self.focused is self.bottom:
                self.hide_shell()
            else:
                if self.view != "full":
                    self.view = "main"
                    self.layout_panels()
                self.bottom.focus(scroll_visible=False)
            return
        self.open_independent("shell", self.project, "shell")

    def action_free(self):
        if len(self.screen_stack) != 1:
            return
        choices, selected = self.prefs.free_tools()
        if not choices:
            self.notify(self.tr("No hay agentes disponibles."), severity="warning")
            return
        self.push_screen(FreeSessionFolder(self.project, self.free_root, choices, selected),
                         lambda choice: self.open_independent("free", *choice) if choice else None)

    def action_issue(self):
        if not self.project or self.busy or len(self.screen_stack) != 1:
            return
        project, tool = self.project, self.prefs.tool

        async def submit(draft):
            if not draft or self.busy:
                return
            self.busy = True
            try:
                if not project.is_dir() or not os.access(project, os.R_OK | os.X_OK):
                    raise OSError(self.tr("Carpeta no disponible") + " · " + str(project))
                for executable in (tool, "tmux"):
                    if not shutil.which(executable):
                        raise RuntimeError(TOOLS.get(executable, executable) + " · " + self.tr("No instalado"))
                try:
                    message, images = await asyncio.to_thread(prepare_inputs, self.store.home, *draft,
                                                              self.prefs.language, issue=True)
                except ERRORS as exc:
                    raise RuntimeError(self.tr("No se pudieron preparar los adjuntos") + " · " + str(exc)) from exc
                agent = self.start_issue(project, tool, message, images)
            except ERRORS + (sqlite3.Error,) as exc:
                self.push_screen(NewSpec(*draft, issue_project=project), submit)
                self.notify(str(exc), title=self.tr("No se pudo abrir la sesión"), severity="error")
            else:
                self.open_free_tab(agent)
            finally:
                self.busy = False

        self.push_screen(NewSpec(issue_project=project), submit)

    def start_issue(self, project, tool, message, images):
        name = None
        try:
            name = self.mux.start(project, "issue", "", message, tool=tool, language=self.prefs.language,
                                  images=images, full_permissions=self.prefs.full_permissions)
            if name not in self.mux.sessions():
                raise RuntimeError(self.tr("La sesión ha terminado."))
            with self.store.db:
                self.store.db.execute("BEGIN")
                self.store.remember(name, project, "issue", "", [], tool)
                return self.store.active({name})[0]
        except ERRORS + (sqlite3.Error,) as exc:
            if name:
                self.mux.close(name)
            raise RuntimeError(self.tr("No se pudo iniciar la incidencia en tmux") + " · " + str(exc)) from exc

    def action_baseline(self):
        if not self.project or self.agent or self.busy or len(self.screen_stack) != 1:
            return
        self.poll()
        if (self.current or specs.read_only(self.project, self.items)
                or any(s.kind == "specs" for s in self.items)):
            return
        self.open_independent("baseline", self.project, "codex")

    def warn_permissions(self, name):
        message = self.tr("No se pudieron verificar los permisos totales. {agent} usará sus permisos habituales.")
        self.notify(message.format(agent=name), severity="warning", timeout=8)

    def schedule_conversation(self):
        if not self.active_page.jobs:
            return
        folder = self.active_page.origin or self.free_root
        message = self.tr("Ayuda a programar una tarea en Trama. Espera a que la persona explique el encargo. "
                          "No lo ejecutes. Pregunta solo por lo que falte para concretar instrucciones, "
                          "directorio, fecha futura y zona horaria. Para repetir, concreta el primer inicio "
                          "y el intervalo. Solo con todos los datos sigue la skill indicada una vez y comunica "
                          "el identificador y el próximo inicio devueltos.")
        skill = self.free_root / ".agents/skills/trama-schedule/SKILL.md"
        message += f"\nSkill: {skill}\nCLI: {self.free_root / 'trama'} jobs create"
        tool = self.prefs.tool
        if (self.store.home / "settings.json").exists():
            tool = Preferences.load(self.store.home, fallback=False).tool
        self.open_independent("free", folder, tool, initial=message)

    def open_independent(self, mode, folder, tool, *, initial=""):
        if folder is None or len(self.screen_stack) != 1:
            return
        try:
            if mode == "free" and (not folder.is_dir() or not os.access(folder, os.R_OK | os.X_OK)):
                raise OSError(self.tr("Carpeta no disponible") + " · " + str(folder))
            agent = None
            if mode in ("shell", "baseline"):
                agent = next((a for a in self.store.active(self.mux.sessions())
                              if a.project == folder and a.mode == mode), None)
            if not agent:
                name = self.mux.start(folder, mode, "", tool=tool, language=self.prefs.language,
                                      full_permissions=mode == "free" and self.prefs.full_permissions,
                                      **({"description": initial} if initial else {}))
                self.store.remember(name, folder, mode, "", [], tool)
                if mode == "free":
                    self.control.associate(name, mode, folder)
                agent = self.store.active({name})[0]
            if mode == "free":
                self.open_free_tab(agent)
                if initial or self.agent != agent:
                    return
                self.prefs.free_tool = tool
                try:
                    self.prefs.save(self.store.home)
                except OSError:
                    self.notify(self.tr("No se pudo guardar el agente de las sesiones libres."), severity="warning")
            elif mode == "shell":
                self.present_shell(agent)
            else:
                self.connect(agent)
        except ERRORS as exc:
            self.notify(self.tr(str(exc)), title=self.tr("No se pudo abrir la sesión"), severity="error")

    def present_shell(self, agent):
        if self.prefs.shell_layout == "center":
            self.hide_shell(refocus=False)
            self.connect(agent)
            return
        if self.terminal.name_id == agent.name:
            self.agent = None
            self.terminal.connect(self.mux, "", clear_selection=False)
        if self.view != "full":
            self.view = "main"
        panel = self.w("shell-panel")
        if self.bottom.name_id != agent.name:
            self.bottom.connect(self.mux, agent.name, clear_selection=False)
            panel.display = True
            panel.styles.height = 1
            # Compacting the toolbar before the panel takes up space briefly
            # enlarges the reader and clamps its scroll position near the end.
            panel.styles.animate("height", Scalar.parse("30vh"), duration=.18, easing="out_cubic",
                                 on_complete=lambda: self.w("center").set_class(panel.display, "split"))
        self.poll()
        self.bottom.focus(scroll_visible=False)

    def hide_shell(self, *, refocus=True):
        if self.bottom.name_id:
            self.bottom.connect(self.mux, "", clear_selection=False)
            self.w("shell-panel").display = False
            self.w("center").remove_class("split")
            if refocus and self.w("center").display:
                upper = self.terminal if self.agent else self.w("reader" if self.current else "begin")
                upper.focus(scroll_visible=False)

    def connect(self, agent):
        self.agent = agent
        if not agent.independent:
            self.key = agent.key
            if self.category != "pending":
                self.category = "all"
        self.view = "main"
        self.terminal.connect(self.mux, agent.name)
        self.show(close_dead=False)
        self.w("right").scroll_home(animate=False)
        self.poll()
        self.terminal.focus()

    def on_click(self, event):
        # Textual's native toast holds the notification through both click and expiry.
        notification = getattr(event.widget, "_notification", None)
        if isinstance(notification, AlertNotification):
            event.stop()
            self.activate_alert(notification.alert_id)

    def paint(self):
        if not self.is_running or not self.terminal.is_attached:
            return
        if self.deferred_alerts and len(self.screen_stack) == 1:
            self.activate_alert(self.deferred_alerts.pop(0))
        if self.at_home and self.history_scan and self.history_scan.done():
            self.finish_history()
        if not self.terminal.is_attached or len(self.screen_stack) != 1 or not self.w("center").display:
            return
        if self.bottom.name_id:
            self.bottom.paint()
        if self.agent:
            self.terminal.paint()
            if self.terminal.dead:
                self.show(close_dead=True)

    async def launch(self, mode, description="", attachments=()):
        if not self.project or self.busy:
            return
        if specs.read_only(self.project, self.items):
            self.notify(self.tr("Abre una copia de trabajo con los archivos de OpenSpec para iniciar el agente."), severity="warning")
            return
        if mode == "create" and not description and not attachments:
            self.push_screen(NewSpec(), self.submit_spec)
            return
        if mode == "resolve":
            if not description or not self.checkable_review(self.current) or self.agent or len(self.screen_stack) != 1:
                return
        elif mode != "create" and (not self.current or self.current.kind in ("archive", "draft")):
            return
        if mode == "develop" and (running := self.development(self.current)):
            self.connect(running)
            return running.name
        tool = self.prefs.tool_for(mode)
        key = "" if mode == "create" else self.key
        project = self.project
        for agent in self.local_agents:
            if (key.startswith("branch/") and agent.key == key and agent.mode == mode
                    and agent.tool == tool and agent.name not in self.failed):
                self.connect(agent)
                return agent.name
        self.busy = True
        self.change("crumb", " /  " + TOOLS[tool] + "…")
        try:
            for executable in (tool, "tmux"):
                if not shutil.which(executable):
                    raise RuntimeError(TOOLS.get(executable, executable) + " · " + self.tr("No instalado"))
            identity = git.identity(project)
            if not all(identity):
                self.setup_git(identity, required=True)
                return
            item = self.current if mode != "create" else None
            branch = await self.workspace(item)
            if mode == "resolve":
                generated = ()
            else:
                generated = await asyncio.to_thread(specs.prepare, branch.folder, tool, self.prefs.language)
            exclude = tuple(str(path.relative_to(branch.tree)) for path in generated
                            if ".agents" in path.relative_to(branch.folder).parts or path.name == ".gitkeep")
            if exclude:
                branch = replace(branch, generated=branch.generated + exclude)
                self.store.save_branch(project, branch)
            native_key = item.native_key if item else ""
            message, images = await asyncio.to_thread(prepare_inputs, self.store.home, description,
                                                      attachments, self.prefs.language)
            if mode == "develop":
                prior = archives(branch.folder)
            name = self.mux.start(branch.folder, mode, native_key, message, tool, self.prefs.language,
                                  images=images, full_permissions=self.prefs.full_permissions)
            self.store.remember(name, project, mode, branch.key, [], tool)
            self.control.associate(name, mode, branch.folder)
            if mode == "develop":
                self.store.track_development(name, branch.folder, native_key, prior)
                self.ensure_watcher()
            if self.project == project:
                self.connect(self.store.active({name})[0])
            return name
        except ERRORS as exc:
            if mode == "create" and self.project == project:
                self.push_screen(NewSpec(description, attachments), self.submit_spec)
            self.notify(self.tr(str(exc)), title=self.tr("No se pudo iniciar el agente"), severity="error", timeout=8)
        finally:
            self.busy = False
            if self.project == project:
                self.change("crumb", " /  " + project.name)

    async def submit_spec(self, draft):
        if draft:
            await self.launch("create", *draft)

    async def action_create(self):
        await self.launch("create")

    async def action_edit(self):
        await self.launch("edit")

    async def action_develop(self):
        await self.launch("develop")

    def on_option_list_option_selected(self, event):
        i = event.option_index
        if event.option_list.id == "tree":
            self.w("tree").choose()
        elif event.option_list.id == "recent" and i < len(self.recent):
            self.resume_recent(self.recent[i])
        elif event.option_list.id == "projects":
            self.open_project(self.projects[i])
        elif event.option_list.id == "specs" and not self.active_page.git_tree and event.option_id in self.last.get("spec-keys", ()):
            if event.option_id.startswith("page:"):
                self.select(event.option_id.removeprefix("page:"), resume=False, keep_list=True)
            else:
                self.select(event.option_id)

    def on_map_selected(self, event):
        if not self.active_page.git_tree:
            self.select(event.key)

    def delete_blocker(self, item, root):
        if root in self.closing_roots:
            return "Hay un cierre en curso en esta copia."
        if item.kind == "draft":
            try:
                agents = self.store.active(self.mux.sessions())
            except ERRORS:
                return "No se pudo comprobar el estado de la sesión."
            if any(a.key == item.key for a in agents):
                return "Cierra la sesión del borrador antes de borrarlo."
        # Editors are modal across all project tabs. Match by path even when
        # another tab opened the worktree directly instead of via its branch.
        for screen in self.screen_stack:
            if isinstance(screen, MarkdownEditor) and screen.document.root == root:
                path = screen.document.path
                if (path.is_relative_to(item.path) if item.kind == "changes" else path == item.path / "spec.md"):
                    if screen.query_one("#markdown-source").text != screen.document.text:
                        return "Hay una edición sin guardar."
        for agent in self.agents:
            if not self.is_working(agent):
                continue
            if agent.key == item.native_key and agent.project == root:
                return "Hay un agente trabajando en esta entrada."
            if agent.key.startswith("branch/"):
                branch = self.store.branches(agent.project).get(agent.key.partition("/")[2])
                if branch and branch.folder == root:
                    linked = self.store.branch_item(branch)
                    if linked and linked.path == item.path:
                        return "Hay un agente trabajando en esta entrada."
        return ""

    def delete_spec(self):
        item = self.current
        if not item or self.agent or self.pending_delete or specs.read_only(self.project, self.items):
            return
        reason = self.delete_blocker(item, self.document_root(item))
        if reason:
            self.notify(self.tr(reason), severity="error")
            return
        if len(self.screen_stack) != 1:
            return
        try:
            if item.kind == "draft":
                request = DraftDeletion(self.store, self.project, self.branches[item.branch], item)
            else:
                request = specs.Deletion.prepare(item, self.document_root(item))
        except (OSError, specs.DocumentConflict):
            self.notify(self.tr("Revisa de nuevo el destino."), severity="error")
            self.poll()
            return

        self.pending_delete = request

        def confirmed(answer):
            if answer:
                self.confirm_delete(request)
            elif self.pending_delete is request:
                self.pending_delete = None

        self.push_screen(DeleteSpec(request), confirmed)

    def confirm_delete(self, request):
        if self.pending_delete is not request:
            return
        self.pending_delete = None
        reason = self.delete_blocker(request.item, request.root)
        if reason:
            self.notify(self.tr(reason), severity="error")
            return
        # Consume the confirmation and perform the operation in the same
        # event-loop turn, sharing the worktree lock with complete_change.
        self.closing_roots.add(request.root)
        try:
            request.delete()
        except specs.DocumentConflict:
            self.notify(f"{request.target} · {self.tr('El destino ha cambiado o ya no es editable.')} "
                        + self.tr("Revisa de nuevo el destino."), severity="error")
        except sqlite3.Error as error:
            self.notify(f"{request.target} · {self.tr('No se pudo borrar el borrador.')} {error}", severity="error")
        except OSError as error:
            path = error.filename or request.target
            reason = ("No se puede escribir en esta ruta. Comprueba los permisos."
                      if isinstance(error, PermissionError) else "Error de entrada/salida.")
            self.notify(f"{path} · {self.tr(reason)} {error.strerror or error} "
                        + self.tr("Revisa de nuevo el destino."), severity="error")
        else:
            self.notify(f"{request.target} · {self.tr('Borrado completado.')}")
            # Avoid locate's normal archive fallback for a deleted change.
            for page in self.pages:
                if page.path is None or page.jobs:
                    continue
                key = self.key if page is self.active_page else page.key
                if isinstance(request, DraftDeletion):
                    if page.path != request.project or key != request.item.key:
                        continue
                elif key.startswith("branch/"):
                    branch = self.store.branches(page.path).get(key.partition("/")[2])
                    if not branch or branch.folder != request.root:
                        continue
                elif page.path != request.root or key != request.item.native_key:
                    continue
                if page.query.strip():
                    category = self.category if page is self.active_page else page.category
                    page.deleted_search = (category, page.query)
                page.key, page.doc, page.scroll = "", 0, (0, 0)
                if page is self.active_page:
                    self.key, self.doc = "", 0
        finally:
            self.closing_roots.discard(request.root)
        self.search_cache.clear()
        self.poll()

    def complete_change(self):
        item = self.current
        if (not item or item.kind != "changes" or not item.plan_complete or self.agent
                or specs.read_only(self.project, self.items)):
            return
        root = item.path.parents[2].resolve()
        if root in self.closing_roots:
            return
        self.closing_roots.add(root)
        self.w("complete").disabled = True
        self.run_worker(self.finish_change(root, item.name))

    async def finish_change(self, root, name):
        try:
            await asyncio.to_thread(completion.complete, root, name)
        except ERRORS as error:
            self.notify(f"{name} · {self.tr('No se pudo completar el cambio.')} {self.tr(str(error))}",
                        severity="error")
        else:
            self.notify(f"{name} · {self.tr('Cambio archivado.')}")
        finally:
            self.closing_roots.discard(root)
            self.poll()

    async def on_button_pressed(self, event):
        id = event.button.id
        match id:
            case "expand-git-tree":
                self.view = "main" if self.view == "left" else "left"
                self.layout_panels()
                self.draw_git_tree()
                if not self.w("left").display:
                    (self.terminal if self.agent else self.w("reader")).focus()
            case "toggle-git-tree":
                self.toggle_git_tree()
            case "prev-tab" | "next-tab":
                self.action_cycle(-1 if id == "prev-tab" else 1)
            case "delete-spec":
                self.delete_spec()
            case "complete":
                self.complete_change()
            case "history-filter":
                self.cycle_history()
            case "edit-doc":
                self.edit_document()
            case "copy-doc":
                if self.current and self.w("body").source:
                    key, path, preview = self.last["markdown"]
                    if path and key == self.current.key:
                        try:
                            self.copy_to_clipboard(self.current.copy_source(path, preview))
                        except OSError:
                            self.notify(self.tr("No se pudo leer el archivo completo."), severity="error")
            case "copy-terminal" | "copy-shell":
                console = self.bottom if id == "copy-shell" else self.terminal
                self.copy_to_clipboard(str(console.content).rstrip())
                console.focus()
            case "hide-shell":
                self.hide_shell()
            case "paste-terminal" | "paste-shell":
                console = self.bottom if id == "paste-shell" else self.terminal
                self.screen.set_focus(console)
                await self.action_system_paste()
            case "agent-alert":
                if len(self.screen_stack) == 1:
                    self.push_screen(AlertHistory(), self.open_alert_target)
            case "schedule":
                self.schedule_conversation()
            case "jobs":
                self.action_jobs()
            case "new-tab":
                self.action_new_tab()
            case "browser":
                self.run_worker(self.web.open_browser())
            case "connections":
                self.action_connections()
            case "settings":
                self.action_settings()
            case "git-base":
                self.action_choose_base()
            case "update-trama":
                self.action_update_trama()
            case "update-base":
                self.action_update_base()
            case "make-branch":
                await self.action_branch()
            case "pull-request" | "trail-create":
                if id == "pull-request" or (event.button.display and self.w("trail").display):
                    await self.action_pull_request()
            case "diff":
                self.action_diff()
            case "show-files" | "hide-files":
                self.action_files()
            case "show-history":
                self.action_agents()
            case "all-ports" | "dev-ports":
                self.w("service-list").filter_ports(id == "all-ports")
            case "show-services" | "hide-services":
                self.action_services()
            case "reload-services":
                self.w("service-list").check(force=True)
            case "reload-tree":
                self.w("tree").action_refresh_tree()
            case "open-path":
                self.w("tree").action_open()
            case "tree-branch" | "tree-project":
                self.active_page.original = id == "tree-project"
                self.arrange_sidebars()
            case "filter-all" | "filter-working" | "filter-push" | "filter-pr":
                self.change_filter = id.removeprefix("filter-")
                self.refresh_catalog()
            case "all" | "base" | "changes" | "pending":
                self.change_filter = "all"
                self.category = id
                self.agent = None
                self.key = ""
                self.doc = 0
                self.poll()
                self.focus_specs()
            case "baseline":
                self.action_baseline()
            case "check-conflicts":
                self.action_check_conflicts()
            case "begin" | "create" | "edit" | "develop":
                await self.launch("create" if id == "begin" else id)
            case "home" | "clone" | "add" | "expand" | "progress" | "quit" | "free" | "issue" | "shell" | "upload":
                await self.run_action(id)
            case "first":
                self.action_add()
            case "leave" | "show-specs":
                self.action_specs()
            case "resume":
                if self.current and (agent := self.resume_agent(self.current)):
                    self.connect(agent)
            case "close-dead":
                if self.agent and self.terminal.dead:
                    self.mux.close(self.agent.name)
                    self.poll()
            case "prev" | "next":
                self.doc += 1 if id == "next" else -1
                self.w("reader").scroll_home(animate=False)
                self.poll()


    def filter_catalog(self, category, status="all", query=None):
        self.category = category
        self.change_filter = status
        if query is not None:
            self.active_page.query = query
            field = self.w("spec-search")
            with field.prevent(Input.Changed):
                field.value = query
        self.select("")
        if self.size.width < 80:
            self.action_specs()
