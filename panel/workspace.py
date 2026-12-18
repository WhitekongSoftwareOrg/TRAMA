"""Small, independent views over the same project list and detached agents."""
from dataclasses import dataclass, field
from uuid import uuid4
import json
import os
from pathlib import Path
import subprocess

from rich.text import Text
from textual.widgets import Input, OptionList, Static
from textual.binding import Binding
from textual.geometry import Region
from textual import work

from . import base, specs
from .preferences import TOOLS, Settings, ansi_palette, make_theme, open_font


@dataclass
class ProjectTab:
    path: Path | None = None
    key: str = ""
    category: str = "all"
    query: str = ""
    deleted_search: tuple[str, str] | None = None
    git_tree: bool = False
    catalog_cursor: str = ""
    catalog_scroll: tuple = (0, 0)
    doc: int = 0
    session: str = ""
    read_session: str = ""
    view: str = "main"
    files: bool = False
    services: bool = False
    last_panel: str = "files"
    original: bool = False
    expanded: set = field(default_factory=set)
    scroll: tuple = (0, 0)
    file_index: int = 0
    base_due: float = 0
    base_status: base.Status | None = None
    checking_base: bool = False
    updating_base: bool = False
    jobs: bool = False
    origin: Path | None = None
    hidden: set = field(default_factory=set)
    previous_focus: object = field(default=None, compare=False)
    id: str = field(default_factory=lambda: uuid4().hex)
    sections: dict = field(default_factory=dict, compare=False)

    @property
    def free(self):
        return self.path is None and bool(self.session)


class TabStrip(Static):
    def on_resize(self):
        self.draw()

    def draw(self):
        app = self.app
        n = len(app.pages)
        width = self.size.width
        self.hits = []
        if width < 9:
            self.update("")
            return
        capacity = max(1, width // 16)
        start = min(max(app.page - capacity + 1, 0), max(0, n - capacity))
        span = min(27, width // min(n, capacity))
        top, middle, bottom = Text(), Text(), Text()
        line = "─" * (span - 2)
        tone = app.tones
        for i in range(start, min(start + capacity, n)):
            tab = app.pages[i]
            path = tab.path
            active = i == app.page
            agents = [a for a in app.agents if (a.name == tab.session if tab.free else
                                                  a.project == path and not a.standalone)]
            dot = "●" if agents else "◆" if active else "◇"
            name = path.name if path else app.tr("Proyectos")
            if tab.jobs:
                name = app.tr("Tareas programadas")
            elif tab.free:
                tool = TOOLS[agents[0].tool] if agents else app.tr("Cerrada")
                if agents and agents[0].mode == "issue":
                    tool = app.tr("Incidencia")
                name = tool + " · " + tab.session[-5:]
            badge = app.tab_badge(path, agents)
            style = f"bold {tone['accent']} on {tone['selected-row']}" if active else tone['muted']
            left = middle.cell_len
            top.append("╭" + line + "╮", style)
            middle.append("│ ", style)
            middle.append(badge[0] if badge else dot, style)
            if badge:
                middle.stylize("bold " + badge[1], len(middle) - 1)
            title = Text(name.replace("\n", " ").expandtabs(1))
            title.truncate(span - 8, overflow="ellipsis", pad=True)
            middle.append(" " + title.plain, style)
            close = Region(middle.cell_len, 1, 3, 1)
            middle.append(" × │", style)
            bottom.append("│" + " " * (span - 2) + "│" if active else "└" + line + "┘", style)
            self.hits.append((i, Region(left, 0, span, 3), close))
        text = Text("\n", no_wrap=True, overflow="crop").join((top, middle, bottom))
        self.update(text)

    def on_click(self, event):
        for i, tab, close in self.hits:
            if tab.contains(event.x, event.y):
                if event.button == 2 or (event.button == 1 and close.contains(event.x, event.y)):
                    self.app.close_tab(i)
                elif event.button == 1:
                    self.app.switch_tab(i)
                break

    def on_mouse_scroll_up(self):
        self.app.action_cycle(-1)

    def on_mouse_scroll_down(self):
        self.app.action_cycle(1)


class Divider(Static):
    dragging = False

    def on_mouse_down(self, event):
        if event.button == 1:
            self.capture_mouse()
            self.dragging = True
            self.add_class("drag")
            self.origin = event.screen_x
            self.initial = self.app.w(self.name).region.width
            event.stop()

    def on_mouse_move(self, event):
        if self.dragging:
            delta = event.screen_x - self.origin
            size = self.initial + (delta if self.name == "left" else -delta)
            self.app.resize_columns(self.name, size)
            event.stop()

    def on_mouse_up(self, event):
        if self.dragging:
            self.dragging = False
            self.remove_class("drag")
            self.release_mouse()
            self.app.prefs.save(self.app.store.home)
            event.stop()


class FileTree(OptionList):
    BINDINGS = [Binding("right", "expand", "Expand"), Binding("left", "collapse", "Collapse"),
                Binding("o", "open", "Open"), Binding("r", "refresh_tree", "Refresh")]
    folder = None

    def display_root(self, folder, expanded):
        if self.folder != folder or self.expanded is not expanded:
            self.folder = folder
            self.expanded = expanded
            self.action_refresh_tree()
            self.highlighted = min(self.app.active_page.file_index, len(self.paths) - 1) if self.paths else None
        elif any(self.modified(path) != previous for path, previous in self.times.items()):
            self.action_refresh_tree()

    @staticmethod
    def modified(path):
        try:
            return path.stat().st_mtime_ns
        except OSError:
            return None

    def action_refresh_tree(self):
        if self.folder is None:
            return
        selected = self.selected()
        rows = []
        self.paths = []
        self.times = {}
        colors = self.app.tones

        def walk(directory, level):
            self.times[directory] = self.modified(directory)
            try:
                children = sorted((p for p in directory.iterdir() if p.name != ".git"),
                                  key=lambda p: (not p.is_dir(), p.name.casefold()))
            except OSError:
                return
            for path in children:
                self.paths.append(path)
                is_dir = path.is_dir()
                is_open = path in self.expanded
                symbol = ("▾ " if is_open else "▸ ") if is_dir else "· "
                row = Text("  " * level + symbol, colors["accent"] if is_dir else colors["muted"])
                row.append(path.name, colors["primary"] if is_dir else colors["foreground"])
                rows.append(row)
                if is_open and is_dir and not path.is_symlink():
                    walk(path, level + 1)
        walk(self.folder, 0)
        self.clear_options().add_options(rows)
        if rows:
            self.highlighted = self.paths.index(selected) if selected in self.paths else 0
        self.app.w("no-files").display = not rows

    def selected(self):
        i = self.highlighted
        if i is not None and i < len(getattr(self, "paths", ())):
            return self.paths[i]

    def action_expand(self):
        path = self.selected()
        if path and path.is_dir() and not path.is_symlink():
            self.expanded.add(path)
            self.action_refresh_tree()

    def action_collapse(self):
        path = self.selected()
        if path:
            target = path if path in self.expanded else path.parent
            if target != self.folder:
                self.expanded.discard(target)
                self.action_refresh_tree()
                if target in self.paths:
                    self.highlighted = self.paths.index(target)

    def choose(self):
        path = self.selected()
        if path and path.is_dir() and not path.is_symlink():
            self.action_collapse() if path in self.expanded else self.action_expand()
        elif path:
            self.action_open()

    def action_open(self):
        path = self.selected()
        if path:
            self.open_external(path)

    @work(thread=True)
    def open_external(self, path):
        try:
            proc = subprocess.Popen(["xdg-open", str(path.resolve(strict=True))], start_new_session=True,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if proc.wait(timeout=3):
                raise OSError("xdg-open")
            return True
        except subprocess.TimeoutExpired:
            # Some desktop handlers stay attached for as long as their window is open.
            return True
        except (OSError, RuntimeError, subprocess.SubprocessError):
            self.notify(self.app.tr("No se pudo abrir el archivo.") + " " + path.name, severity="warning")


class Workspace:
    @property
    def active_page(self):
        return self.pages[self.page]

    @property
    def at_home(self):
        return self.project is None and not self.active_page.free and not self.active_page.jobs

    def action_jobs(self):
        if len(self.screen_stack) != 1 or self.active_page.jobs:
            return
        index = next((i for i, t in enumerate(self.pages) if t.jobs), None)
        if index is None:
            index = len(self.pages)
            self.pages.append(ProjectTab(jobs=True))
        self.switch_tab(index)

    def open_free_tab(self, agent):
        if agent.standalone:
            self.store.set_free_tab(agent.name, True)
        self.remember_page()
        index = next((i for i, t in enumerate(self.pages) if t.free and t.session == agent.name), None)
        if index is None:
            index = len(self.pages)
            self.pages.append(ProjectTab(session=agent.name))
        self.switch_tab(index, remember=False)

    def remember_catalog(self):
        tab = self.active_page
        table = self.w("specs")
        option = table.highlighted_option
        tab.catalog_cursor = option.id if option else ""
        tab.catalog_scroll = table.scroll_y, self.w("map-scroll").scroll_y

    def restore_catalog(self, tab):
        if tab is not self.active_page or tab.git_tree:
            return
        table = self.w("specs")
        if tab.catalog_cursor in self.last.get("spec-keys", ()):
            table.highlighted = table.get_option_index(tab.catalog_cursor)
            if self.view == "left":
                table.scroll_to_highlight()
                return
            for widget, y in zip((table, self.w("map-scroll")), tab.catalog_scroll):
                widget.scroll_to(y=y, animate=False, immediate=True)

    def remember_page(self):
        tab = self.active_page
        if tab.jobs:
            tab.key = self.w("job-search").value
            return
        if self.project and not tab.git_tree:
            self.remember_catalog()
        tab.path, tab.key, tab.doc, tab.category = self.project, self.key, self.doc, self.category
        tab.session = self.agent.name if self.agent else ""
        tab.view = self.view
        tab.sections = self.section_states()
        tab.scroll = (self.w("reader").scroll_y, self.w("right").scroll_y)
        tab.file_index = self.w("tree").highlighted or 0

    def switch_tab(self, index, *, remember=True):
        if len(self.screen_stack) > 1:
            return
        if remember:
            if self.pages[index].jobs and not self.active_page.jobs:
                self.pages[index].origin = self.project
            self.remember_page()
        self.hide_shell(refocus=False)
        self.page = index
        tab = self.active_page
        self.search_cache.clear()
        field = self.w("spec-search")
        with field.prevent(Input.Changed):
            field.value = tab.query
            field.cursor_position = len(tab.query)
        if tab.free or tab.jobs:
            self.project = self.agent = None
            self.key, self.items, self.listed = "", [], []
            self.view = "main"
            self.reset_git()
            self.show(git_note=False)
            if tab.jobs:
                self.change("crumb", "")
                self.w("job-search").value = tab.key
            self.poll()
            if tab.jobs:
                self.w("job-search").focus()
            return
        if not tab.path or not tab.path.is_dir():
            tab.path, tab.session = None, ""
            self.show_dashboard()
            return
        self.project = tab.path
        self.items = specs.scan(self.project, include_tasks=False)
        self.agent = None
        self.change_filter = "all"
        self.key, self.doc, self.category = tab.key, tab.doc, tab.category
        self.view = tab.view
        self.inspect_git()
        self.change("crumb", " / " + self.project.name)
        self.poll()
        agent = next((a for a in self.local_agents if a.name == tab.session), None)
        if agent:
            self.connect(agent)
            self.view = tab.view
            self.layout_panels()
        else:
            self.focus_specs()
        self.call_after_refresh(self.restore_catalog, tab)
        for id, y in zip(("reader", "right"), tab.scroll):
            self.w(id).scroll_to(y=y, animate=False, immediate=False)

    def action_new_tab(self):
        if len(self.screen_stack) == 1:
            self.pages.append(ProjectTab())
            self.switch_tab(len(self.pages) - 1)

    def action_home(self):
        if len(self.screen_stack) > 1:
            return
        blank = next((i for i, t in enumerate(self.pages) if not t.path and not t.free and not t.jobs), None)
        if blank is None:
            self.action_new_tab()
        else:
            self.switch_tab(blank)

    def action_cycle(self, step=1):
        self.switch_tab((self.page + step) % len(self.pages))

    def action_close_tab(self):
        self.close_tab(self.page)

    def close_tab(self, index):
        if len(self.screen_stack) != 1:
            return
        self.remember_page()
        tab = self.pages[index]
        # A project agent whose folder disappeared can also be shown in a standalone tab.
        if tab.free and any(a.name == tab.session and a.standalone for a in self.agents):
            try:
                self.mux.close(tab.session)
                if tab.session in self.mux.sessions():
                    raise RuntimeError("No se pudo cerrar la sesión.")
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
                self.notify(self.tr(str(exc)), severity="error")
                return
            self.next_history = 0
        if tab.free:
            self.store.set_free_tab(tab.session, False)
        self.pages.pop(index)
        if not self.pages:
            self.pages.append(ProjectTab())
        self.switch_tab(min(self.page - int(index < self.page), len(self.pages) - 1), remember=False)

    def open_project(self, path, agent=None, *, read_key="", read_session=""):
        if agent and agent.standalone:
            self.open_free_tab(agent)
            return
        if not path or not path.is_dir():
            if path:
                self.notify(self.tr("Carpeta no disponible") + " · " + str(path), severity="error")
            return
        path = path if agent else self.normalize_project(path)
        self.remember_page()
        index = next((i for i, t in enumerate(self.pages) if t.path == path), None)
        if index is None:
            if not self.at_home:
                self.pages.append(ProjectTab())
                self.page = len(self.pages) - 1
            self.active_page.path = path
            self.active_page.query = ""
            index = self.page
        elif self.at_home:
            self.pages.pop(self.page)
            index -= int(self.page < index)
        if read_key:
            self.pages[index].session = ""
            self.pages[index].key = read_key
            self.pages[index].read_session = read_session
            self.pages[index].view = "main"
        elif agent:
            self.pages[index].session = agent.name
            self.pages[index].view = "main"
        self.store.add(path)
        self.switch_tab(index, remember=False)
        if read_key:
            self.select(read_key, resume=False)

    def action_files(self):
        self.toggle_side("files")

    def action_services(self):
        self.toggle_side("services")

    def toggle_side(self, name):
        if not self.project or len(self.screen_stack) != 1:
            return
        tab = self.active_page
        visible = self.w(name).display
        tab.last_panel = name
        self.view = "main"
        if self.size.width < 110:
            if not visible:
                self.view = name
            setattr(tab, name, False)
        else:
            setattr(tab, name, not visible)
        self.layout_panels()
        self.render_specs(self.current)
        if self.w(name).display:
            self.w("tree" if name == "files" else "service-list").focus()
        elif self.agent:
            self.terminal.focus()
        elif tab.git_tree:
            self.w("toggle-git-tree").focus()
        elif self.w("specs").display:
            self.w("specs").focus()

    def resize_columns(self, changed=None, requested=0):
        width = self.size.width
        if self.view not in ("main", "full"):
            self.w("filters").set_class(width < 40, "stacked")
            self.w("change-filters").set_class(width >= 62, "wide")
            for name in ("left", "right", "files", "services"):
                self.w(name).styles.width = "100%"
            self.layout_tab_labels(width, width, width)
            return
        visible = [key for key in ("left", "right", "files", "services") if self.w(key).display]
        minimum = {"left": 22, "right": 24, "files": 17, "services": 22}
        sizes = {k: max(minimum[k], getattr(self.prefs, k)) for k in visible}
        if changed in visible:
            sizes[changed] = max(minimum[changed], requested)
        allowed = width - len(visible) - (44 if self.agent and width >= 110 else 32)
        for k in sorted(visible, key=lambda x: x == changed):
            sizes[k] = max(minimum[k], sizes[k] - max(0, sum(sizes.values()) - allowed))
        for key, size in sizes.items():
            if changed:
                setattr(self.prefs, key, size)
            self.w(key).styles.width = size
        self.w("filters").set_class(sizes.get("left", 28) < 40, "stacked")
        self.w("change-filters").set_class(sizes.get("left", 28) >= 62, "wide")
        self.layout_tab_labels(sizes.get("left", 28), sizes.get("files", 27), sizes.get("services", 32))
        self.w("right").set_class(sizes.get("right", 30) < 28, "narrow")
        center_width = width - sum(sizes.values()) - len(visible)
        self.w("center").set_class(center_width < 54, "narrow")
        self.w("center").set_class(center_width < 76, "tight")

    def arrange_sidebars(self):
        tab = self.active_page
        wide = self.view == "main" and self.size.width >= 110
        both = self.size.width >= 142
        visible = self.view == "files" or (wide and tab.files and
                  (both or not tab.services or tab.last_panel == "files"))
        services = self.view == "services" or (wide and tab.services and
                   (both or not tab.files or tab.last_panel == "services"))
        self.show(files=visible, services=services)
        self.w("show-files").set_class(visible, "selected")
        self.w("show-services").set_class(services, "selected")
        if services:
            self.w("service-list").check()
        for k in ("left", "right", "files", "services"):
            self.w("split-" + k).display = self.view == "main" and self.w(k).display
        self.resize_columns()
        if visible:
            branch = self.branches.get(self.current.branch) if self.current and not (self.agent and self.agent.independent) else None
            available = bool(branch and branch.folder.is_dir())
            use_branch = available and not tab.original
            folder = branch.folder if use_branch else self.project
            self.w("tree").display_root(folder, self.active_page.expanded)
            self.w("tree-branch").disabled = not available
            self.w("tree-branch").set_class(use_branch, "selected")
            self.w("tree-project").set_class(not use_branch, "selected")
            self.w("tree-branch").tooltip = Text(self.tr("Rama") + (f" · {branch.folder}" if available else ""))
            self.w("tree-project").tooltip = Text(f"{self.tr('Proyecto')} · {self.project}")

    terminal_color = None

    def sync_terminal(self, color):
        """Match non-cell padding to the bars and reset it on normal shutdown."""
        if (self._driver is None or self.is_headless or color == self.terminal_color
                or os.getenv("TERM") == "dumb" or os.getenv("TRAMA_TERMINAL_BG") == "0"):
            return
        self._driver.write(f"\x1b]11;{color}\a" if color else "\x1b]111\a")
        self.terminal_color = color

    def apply_palette(self, name, accent=None):
        theme = make_theme(name, accent or self.prefs.accent)
        if theme.dark:
            self.ansi_theme_dark = ansi_palette(name)
        else:
            self.ansi_theme_light = ansi_palette(name)
        self.register_theme(theme)
        self.theme = theme.name
        self.tones = {**theme.variables, **{k: getattr(theme,k) for k in (
            "primary", "secondary", "accent", "success", "foreground", "warning", "error")}}
        self.tones.update(finished="#55D99A" if theme.dark else "#00753B",
                          question="#60ADFF" if theme.dark else "#0057C2")
        self.sync_terminal(self.tones["card"])
        self.state_colors = dict(zip(("Pendiente","En curso","En revisión","Hecha","Vigente","Espera respuesta"),
                                     (self.tones[k] for k in ("pending","secondary","warning","finished","success","question"))))

    def action_settings(self):
        if len(self.screen_stack) == 1:
            self.push_screen(Settings(), self.save_settings)

    def save_settings(self, prefs):
        if prefs is None:
            self.apply_palette(self.prefs.theme)
            self.last.pop("map", None)
            self.poll()
            self.layout_panels()
            return
        old_font = self.prefs.font, self.prefs.font_size
        try:
            prefs.save(self.store.home)
        except OSError:
            self.apply_palette(self.prefs.theme)
            self.notify(self.tr("No se pudieron guardar los ajustes."), severity="error")
            return False
        self.prefs = prefs
        self.apply_palette(prefs.theme)
        self.last.clear()
        self.localize()
        if self.project and self.w("files").display:
            self.w("tree").action_refresh_tree()
        if self.project and self.w("services").display:
            self.w("service-list").check(force=True)
        self.poll()
        self.layout_panels()
        if (prefs.font, prefs.font_size) != old_font:
            try:
                if open_font(prefs.font, prefs.font_size, self.page_state()):
                    self.notify(self.tr("Fuente aplicada en una ventana nueva."))
                else:
                    self.notify(self.tr("Fuente guardada. Se necesita un terminal compatible."), severity="warning")
            except OSError as exc:
                self.notify(str(exc), severity="error")

    def page_state(self):
        self.remember_page()
        return [[str(t.path) if t.path else "", t.key, t.session, t.jobs] for t in self.pages], self.page

    def restore_pages(self):
        raw = os.environ.pop("TRAMA_RESTORE", "")
        if not raw:
            return
        try:
            state, index = json.loads(raw)
            tabs = [ProjectTab(Path(p) if p else None, key, session=session, jobs=bool(extra and extra[0]))
                    for p, key, session, *extra in state]
            if not isinstance(index, int) or not 0 <= index < len(tabs):
                return
        except (TypeError, ValueError):
            return
        self.pages = tabs
        self.switch_tab(index, remember=False)

    def section_states(self):
        from .agent_protocol import SECTIONS
        dialogs = {"SessionHistory": "sessions", "Settings": "settings", "ConnectionPanel": "connections",
                   "DiffViewer": "diff", "NewSpec": "plan", "Clone": "clone", "Folder": "folder",
                   "FreeSessionFolder": "free", "GitSetup": "git", "BasePicker": "base"}
        states = dict.fromkeys(SECTIONS, False)
        for screen in self.screen_stack[1:]:
            if section := dialogs.get(type(screen).__name__):
                states[section] = True
        if self.project:
            states.update(files=self.w("files").display, services=self.w("services").display,
                          expanded=self.view == "full", progress=self.w("right").display,
                          specs=self.w("left").display, terminal=bool(self.w("center").display and
                          (self.bottom.name_id or self.agent and self.agent.mode == "shell")))
        return states

    async def set_section(self, section, opened, decision=None):
        from .agent_protocol import Rejected
        if self.section_states()[section] == opened:
            return
        tab = self.active_page
        if len(self.screen_stack) > 1:
            screen = self.screen
            if opened or len(self.screen_stack) != 2 or not self.section_states()[section]:
                raise Rejected("dialog")
            if section == "settings":
                if not decision and screen.values() != self.prefs:
                    raise Rejected("dialog")
                if decision == "save":
                    if screen.query_one("#save-settings").disabled:
                        raise Rejected("invalid")
                    if self.save_settings(screen.values()) is False:
                        raise Rejected("failed")
                    screen.dismiss()
                    return
            elif section in ("git", "plan", "folder", "clone", "free") and decision != "discard":
                raise Rejected("dialog")
            if section == "diff":
                screen.dismiss()
            else:
                screen.action_cancel()
            if self.screen is screen:
                raise Rejected("dialog")
            return
        if section in ("files", "services", "progress", "specs", "expanded"):
            if opened:
                tab.previous_focus = self.focused
            if section in ("files", "services"):
                self.toggle_side(section)
            elif section == "expanded":
                self.action_expand()
            else:
                side = "left" if section == "specs" else "right"
                if opened:
                    tab.hidden.discard(side)
                    self.view = "main"
                    self.layout_panels()
                    if not self.w(side).display:
                        self.view = side
                else:
                    tab.hidden.add(side)
                    self.view = "main"
                self.layout_panels()
                self.render_specs(self.current)
                if opened:
                    self.w("specs" if side == "left" else "right").focus()
            if not opened and tab.previous_focus and tab.previous_focus.is_attached:
                tab.previous_focus.focus(scroll_visible=False)
                tab.previous_focus = None
        elif section == "terminal":
            if opened:
                self.action_shell()
            elif self.bottom.name_id:
                self.hide_shell()
            else:
                self.select(self.key, resume=False)
        elif section == "plan":
            await self.action_create()
        else:
            actions = {"settings": self.action_settings, "connections": self.action_connections,
                       "sessions": self.action_agents, "diff": self.action_diff, "clone": self.action_clone,
                       "folder": self.action_add, "free": self.action_free, "git": self.action_git,
                       "base": self.action_choose_base}
            actions[section]()
        if self.section_states()[section] != opened:
            raise Rejected("unavailable", "section")
    def on_input_changed(self, event):
        if event.input.id == "job-search" and self.active_page.jobs:
            self.render_jobs()

    def render_jobs(self):
        tr = self.tr
        search = self.w("job-search")
        search.placeholder = tr("Nombre o ID")
        self.change("job-title", "Tareas programadas")
        self.w("schedule").label = tr("Programar tarea")
        self.change("job-list", job_list(self.store, search.value, tr, self.tones))


def job_list(store, query, tr, tones):
    from datetime import datetime
    from .jobs import rows

    jobs = rows(store, """SELECT j.id, j.name, j.directory, j.interval_seconds, j.next_run,
                          a.finished, a.error, active.pid
                          FROM jobs j LEFT JOIN job_attempts active
                          ON active.job_id=j.id AND active.finished IS NULL
                          LEFT JOIN job_attempts a ON a.rowid=(
                              SELECT rowid FROM job_attempts WHERE job_id=j.id AND finished IS NOT NULL
                              ORDER BY due DESC LIMIT 1)
                          ORDER BY j.rowid DESC""").fetchall()
    result = Text()
    needle = query.casefold()
    for job in jobs:
        if needle not in job["name"].casefold() and needle not in job["id"].casefold():
            continue
        if result:
            result.append("\n\n")
        error = job["error"]
        last = tr("Fallida" if error else "Completada") if job["finished"] else "—"
        if error:
            reason = {"agent": "Agente no disponible", "directory": "Carpeta no disponible",
                      "interrupted": "Interrupción"}.get(error)
            last += " · " + (tr(reason) if reason else tr("Código de salida") + " " + error.split()[-1])
        status = tr("En ejecución") if job["pid"] else tr("Programada") if job["next_run"] else last
        interval = job["interval_seconds"]
        mode = tr("Única")
        if interval:
            length = f"{interval // 60} min" if interval % 60 == 0 else f"{interval} s"
            mode = tr("Periódica") + " · " + length
        stamp = job["next_run"]
        date = datetime.fromisoformat(stamp).astimezone().isoformat(" ") if stamp else "—"
        result.append(job["name"], "bold " + tones["accent"])
        result.append("  ·  " + status + "\n")
        result.append(job["id"] + "  ·  " + mode + "\n", tones["muted"])
        result.append(job["directory"] + "\n")
        result.append(tr("Próxima ejecución") + "  " + date)
        if interval:
            result.append("\n" + tr("Último resultado") + "  " + last)
    return result or Text(tr("Sin coincidencias." if jobs else "No hay tareas programadas"))
