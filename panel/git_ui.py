"""Git configuration, branch indicators and the explicit publication action."""
import asyncio
from dataclasses import dataclass
from pathlib import Path
from time import monotonic
import re

from rich.cells import set_cell_size, cell_len, chop_cells
from rich.text import Text
from textual import work
from textual.containers import Vertical, Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Input, OptionList, Static

from . import base, repository as git, specs
from .pulls import Forge, PullRequest, ReviewStatus
from .conflicts import ConflictDialog

REVIEW_TTL = 45


class BasePicker(ModalScreen[str]):
    BINDINGS = [("escape", "cancel", "Cancelar")]

    def __init__(self, refs, selected, checkout):
        super().__init__()
        self.refs = ["", *refs]
        self.checkout = checkout
        self.selected = selected

    def compose(self):
        tr = self.app.tr
        with Vertical(classes="dialog", id="base-picker"):
            yield Static("⑂  " + tr("Rama base"), classes="heading")
            yield Static(tr("Solo se aplicará a las ramas nuevas de este proyecto."), classes="muted")
            yield Input(placeholder=tr("Buscar rama…"), id="base-filter")
            yield OptionList(id="base-options")
            yield Static(tr("Intro para elegir · Esc para cancelar"), classes="muted")

    def on_mount(self):
        self.filter_refs("")
        self.query_one(Input).focus()

    def filter_refs(self, query):
        tr = self.app.tr
        options = self.query_one(OptionList)
        rows = []
        self.matches = []
        for ref in self.refs:
            name = git.base_name(ref) if ref else self.checkout
            kind = tr("Remota") if ref.startswith("refs/remotes/") else "Local" if ref else tr("Seguir HEAD")
            if query and query.casefold() not in name.casefold():
                continue
            self.matches.append(ref)
            selected = ref == self.selected
            rows.append(Text.assemble(("✓  " if selected else "   ", self.app.tones["accent"]),
                                      (kind.ljust(15), self.app.tones["muted"]), name))
        options.clear_options().add_options(rows)
        if rows:
            options.highlighted = self.matches.index(self.selected) if self.selected in self.matches else 0

    def on_input_changed(self, event):
        self.filter_refs(event.value.strip())

    def on_key(self, event):
        if event.key in ("up", "down") and self.query_one(Input).has_focus:
            event.stop()
            self.query_one(OptionList).focus()

    def on_input_submitted(self, event):
        index = self.query_one(OptionList).highlighted
        if index is not None:
            self.dismiss(self.matches[index])

    def on_option_list_option_selected(self, event):
        event.stop()
        self.dismiss(self.matches[event.option_index])

    def action_cancel(self):
        self.dismiss()


class GitSetup(ModalScreen[bool]):
    BINDINGS = [("escape", "cancel", "Cancelar")]

    def __init__(self, path, identity, target, required):
        super().__init__()
        self.path = path
        self.identity = identity
        self.target = target
        self.required = required
        self.ssh_option = git.github_ssh_option(path, target)
        self.saving = False

    def compose(self):
        with Vertical(classes="dialog", id="git-config"):
            yield Static(self.app.tr("Identidad de Git"), classes="heading")
            note = "Nombre y correo obligatorios para trabajar con Git." if self.required else "Los datos se guardan solo en este repositorio."
            if not git.root(self.path) and not specs.bare(self.path):
                note = self.app.tr(note) + self.app.tr(" Al guardar se iniciará Git en esta carpeta.")
            yield Static(self.app.tr(note), classes="muted")
            yield Static(self.app.tr("Nombre"))
            yield Input(self.identity[0], id="git-name", placeholder=self.app.tr("Nombre para los commits"))
            yield Static(self.app.tr("Correo"))
            yield Input(self.identity[1], id="git-email", placeholder=self.app.tr("nombre@ejemplo.com"))
            if self.target:
                yield Static(f"Git · {self.target}", markup=False)
                if self.ssh_option:
                    yield Checkbox(self.app.tr("Usar SSH solo para subir a GitHub"),
                                   value=self.ssh_option.enabled, id="git-ssh")
            else:
                yield Static(self.app.tr("Remoto origin · opcional"))
                yield Input(id="git-url", placeholder=self.app.tr("URL SSH o HTTPS sin contraseña"))
            yield Static(self.app.tr("Git usa tus credenciales SSH o HTTPS para acceder al remoto."), id="git-feedback", markup=False)
            with Horizontal(classes="row"):
                item = self.app.current
                if not self.required and item and not item.source and item.kind != "draft":
                    button = Button("Pull request" if item.branch else self.app.tr("Crear rama"), id="git-spec")
                    button.display = not item.branch or self.app.can_request(item.branch)
                    yield button
                yield Button(self.app.tr("Volver" if self.required else "Cancelar"), id="cancel")
                yield Button(self.app.tr("Guardar y comprobar"), id="save-git", classes="cta")

    def action_cancel(self):
        if not self.saving:
            self.dismiss(False)

    def on_input_submitted(self, event):
        if event.input.id == "git-name":
            self.query_one("#git-email").focus()
        else:
            self.save()

    async def on_button_pressed(self, event):
        event.stop()
        if event.button.id == "git-spec":
            if self.app.current and self.app.current.branch:
                if not self.target:
                    self.query_one("#git-feedback").update(self.app.tr("Configura un remoto de Git."))
                    return
                await self.app.action_pull_request()
            else:
                await self.app.action_branch()
                if self.app.current and self.app.current.branch:
                    event.button.label = "Pull request"
                    event.button.display = self.app.can_request(self.app.current.branch)
        elif event.button.id == "save-git":
            self.save()
        else:
            self.action_cancel()

    @work
    async def save(self):
        if self.saving:
            return
        self.saving = True
        url = "" if self.target else self.query_one("#git-url", Input).value.strip()
        name = self.query_one("#git-name", Input).value.strip()
        email = self.query_one("#git-email", Input).value.strip()
        feedback = self.query_one("#git-feedback", Static)
        try:
            change = None
            if self.ssh_option and self.query_one("#git-ssh", Checkbox).value != self.ssh_option.enabled:
                change = self.ssh_option
                feedback.update(self.app.tr("Comprobando el acceso a GitHub…"))
            for widget in self.query("Input, Checkbox, Button"):
                widget.disabled = True
            await asyncio.to_thread(git.configure, self.path, name, email, url, ssh_change=change)
        except (git.GitError, OSError, ValueError) as exc:
            feedback.update(self.app.tr(str(exc)))
            for widget in self.query("Input, Checkbox, Button"):
                widget.disabled = False
            return
        finally:
            self.saving = False
        self.dismiss(True)


class ReviewPush(ModalScreen[bool]):
    BINDINGS = [("escape", "cancel", "Cancelar")]

    def __init__(self, plan):
        super().__init__()
        self.plan = plan

    def compose(self):
        plan = self.plan
        with Vertical(classes="dialog", id="review"):
            yield Static(self.app.tr("Subir rama"), classes="heading")
            url = re.sub(r"(https?://)[^/]*@", r"\1", plan.url)
            yield Static(Text.assemble((plan.branch.name, self.app.tones["accent"]), ("  →  " + plan.remote + "\n" + url, self.app.tones["muted"])))
            info = self.app.tr("Se enviarán los commits de esta rama.")
            if plan.files:
                info += " " + self.app.tr("Archivos para el nuevo commit") + f" · {len(plan.files)}"
            yield Static(info, classes="muted")
            with VerticalScroll(id="file-list"):
                yield Static("\n".join(plan.files) or self.app.tr("Sin cambios pendientes de commit."), markup=False)
            with Horizontal(classes="row"):
                yield Button(self.app.tr("Cancelar  Esc"), id="cancel")
                yield Button(self.app.tr("Subir rama"), id="publish", classes="cta")

    def action_cancel(self):
        self.dismiss(False)

    def on_button_pressed(self, event):
        event.stop()
        self.dismiss(event.button.id == "publish")


@dataclass(frozen=True)
class BranchContext:
    epoch: int
    project: Path
    selected: str
    checkout: str
    access: git.Access
    forge: Forge | None

    def revision(self):
        try:
            revision = git.git(self.project, "--no-lazy-fetch", "rev-parse", "--verify",
                               "--end-of-options", (self.selected or "HEAD") + "^{commit}", optional=True)
        except (git.GitError, OSError):
            revision = None
        return revision


def history_lanes(edges, spacing):
    """Walk children before parents. Each active lane waits for one revision."""
    lanes = []

    def allocate(oid, start=0):
        try:
            index = lanes.index(None, start)
        except ValueError:
            index = len(lanes)
            lanes.append(None)
        lanes[index] = oid
        return index

    def rails():
        return (" " * (spacing - 1)).join("│" if lane else " " for lane in lanes)

    def junction(indices, opening):
        row = list(rails())
        start, end = indices[0] * spacing, indices[-1] * spacing
        row[start], row[end] = "├", "╮" if opening else "╯"
        for x in range(start + 1, end):
            row[x] = "┼" if row[x] == "│" else "─"
        for index in indices[1:-1]:
            row[index * spacing] = "┬" if opening else "┴"
        return "".join(row)

    for oid, parents in edges.items():
        incoming = [i for i, lane in enumerate(lanes) if lane == oid]
        index = incoming[0] if incoming else allocate(oid)
        above = junction(incoming, False) if len(incoming) > 1 else ""
        for other in incoming[1:]:
            lanes[other] = None
        lanes[index] = parents[0] if parents else None
        outgoing = [index] + [allocate(parent, index + 1) for parent in parents[1:]]
        # Attach bends directly to the dot. Only a simultaneous fork and merge
        # needs an extra row to keep the two sets of edges distinct.
        opening = junction(outgoing, True) if len(outgoing) > 1 else ""
        node = list(opening or above or rails())
        node[index * spacing] = "●"
        yield oid, above if opening else "", "".join(node), rails()
        while lanes and lanes[-1] is None:
            lanes.pop()


def graph_line(line, spacing, colors):
    """Horizontal segments take the colour of the side branch they lead to."""
    result = Text()
    for x, glyph in enumerate(line):
        lane = x // spacing
        if glyph == "─":
            lane += 1
        color = colors[lane % len(colors)]
        result.append(glyph, "bold " + color if glyph == "●" else color)
    return result


def commit_messages(tree, oid, names, width, color, tr):
    """Keep short refs, subject and branch state together, folding at field boundaries."""
    commit = tree.commits.get(oid)
    subject = (commit.subject if commit else "") or oid[:7]
    if not names:
        return [Text(part) for part in chop_cells(subject, width)]

    messages = []
    statuses = {True: "Integrada", False: "Sin integrar", None: "Sin verificar"}
    for index, name in enumerate(names):
        label = " " + name + " "
        messages.extend(Text().append(part, "bold reverse " + color) for part in chop_cells(label, width))
        if index == 0:
            if cell_len(label + " " + subject) <= width:
                messages[-1].append(" " + subject)
            else:
                messages.extend(Text(part) for part in chop_cells(subject, width))
        if tree.heads.get(name) != oid:
            continue
        status = tr(statuses[tree.integrated[name]])
        links = [item.native_key for item in tree.linked[name]] or [tr("Sin especificación")]
        info = " · ".join([status, *links])
        if messages[-1].cell_len + 2 + cell_len(info) <= width:
            messages[-1].append("  " + info, "dim")
        else:
            fields = [info] if cell_len(info) <= width else [status, *links]
            for field in fields:
                messages.extend(Text(part, "dim") for part in chop_cells(field, width))
    return messages


def render_history(tree, width, tr, expanded=False, *,
                   colors=("bright_blue", "bright_magenta", "green", "yellow", "red")):
    columns = expanded and width >= 64
    longest = max((cell_len(c.author) for c in tree.commits.values()), default=0)
    author_width = min(26, width // 4, max(12, longest))
    subject_end = width - author_width - 23 if columns else width
    spacing = 2 if width < 50 else 3
    rows = list(history_lanes(tree.parents, spacing))
    graph_width = max(len(node) for _, _, node, _ in rows)
    if graph_width + 12 > subject_end:
        spacing = 1
        rows = list(history_lanes(tree.parents, spacing))
        graph_width = max(len(node) for _, _, node, _ in rows)
    # Reserve a fixed gutter, including on rows with fewer active branches.
    gutter = max(7, graph_width + 2) if columns else graph_width + 1
    message_width = max(8, subject_end - gutter)
    labels = {oid: [] for oid in tree.parents}
    for name, oid in tree.heads.items():
        labels[oid].append(name)
    text = Text().append("\n".join(chop_cells(tr("Rama base") + " · " + tree.base, width)), "bold")
    if not tree.revision:
        text.append("\n" + tr("Sin verificar"))
    if columns:
        text.append("\n" + set_cell_size(tr("Grafo"), gutter) + set_cell_size(tr("Asunto"), message_width)
                    + "  " + set_cell_size(tr("Autor"), author_width) + "  " +
                    set_cell_size(tr("Fecha"), 10) + "  Hash", "bold dim")

    for oid, above, node, rails in rows:
        if above:
            text.append("\n").append(graph_line(above, spacing, colors))
        dot = graph_line(node.ljust(gutter), spacing, colors)
        continuation = graph_line(rails.ljust(gutter), spacing, colors)
        color = colors[(node.index("●") // spacing) % len(colors)]
        commit = tree.commits.get(oid)
        names = labels[oid]
        if oid == tree.revision and tree.base not in names:
            names.insert(0, tree.base)
        messages = commit_messages(tree, oid, names, message_width, color, tr)
        if expanded and not columns and commit:
            metadata = f"{commit.author} · {commit.date} · {oid[:7]}"
            messages.extend(Text(part, "dim") for part in chop_cells(metadata, message_width))
        authors = chop_cells(commit.author, author_width) if columns and commit else []
        for i in range(max(len(messages), len(authors))):
            part = messages[i] if i < len(messages) else Text()
            text.append("\n").append(dot if i == 0 else continuation).append(part)
            if columns and (i == 0 or i < len(authors)):
                text.append(" " * (message_width - part.cell_len))
                author = authors[i] if i < len(authors) else ""
                text.append("  " + set_cell_size(author, author_width))
                if i == 0:
                    text.append("  " + (commit.date if commit else "—".ljust(10)), "dim")
                    text.append("  " + oid[:7], color)
    if tree.unassigned:
        text.append("\n\n" + "\n".join(chop_cells(tr("Sin rama propia"), width)), "bold")
        for item in tree.unassigned:
            text.append("\n" + "\n".join(chop_cells("• " + item.native_key, width)))
    return text


class GitScroll(VerticalScroll):
    history_width = 0

    def on_resize(self):
        width = self.content_size.width
        if width and width != self.history_width:
            self.history_width = width
            if self.app.active_page.git_tree:
                self.app.draw_git_tree()


class GitPanel:
    tree_request = None
    tree_context = None
    tree_result = None

    def draw_git_tree(self):
        tree = self.tree_result
        tr = self.tr
        if not isinstance(tree, git.GitTree):
            self.change("git-history", tree or "Leyendo historial…")
            return
        if not tree.parents:
            self.change("git-history", "Repositorio sin commits.")
            return
        # Reserve the scrollbar gutter so folding stays stable as the height changes.
        width = max(10, self.w("git-scroll").content_size.width - 1)
        theme = self.current_theme
        colors = (theme.primary, theme.secondary, theme.success, theme.warning, theme.error)
        history = render_history(tree, width, tr, self.view == "left", colors=colors)
        self.change("git-history", history)

    def refresh_git_tree(self):
        context = (self.project, self.base_ref, self.checkout if not self.base_ref else "")
        if self.tree_context != context:
            self.tree_context = context
            self.tree_result = None
            self.change("git-history", "Leyendo historial…")
        elif self.tree_request is not None:
            return
        self.tree_request = object()
        self.load_git_tree(self.tree_request, context, self.items, self.branches, self.reviews.copy())

    @work(group="git-tree")
    async def load_git_tree(self, request, context, items, branches, reviews):
        def stale():
            return request is not self.tree_request or not self.is_running

        if stale():
            return
        previous = self.tree_result if isinstance(self.tree_result, git.GitTree) else None
        try:
            result = await asyncio.to_thread(git.git_tree, *context[:2], items, branches, reviews,
                                             previous=previous, cancelled=stale)
        except (git.GitError, OSError):
            result = "No se pudo leer el historial."
        if not stale():
            self.tree_request = None
            result = result or "Esta carpeta no es un repositorio Git."
            if self.tree_result != result:
                self.tree_result = result
                self.draw_git_tree()

    def reset_git(self):
        self.tree_context = self.tree_request = self.tree_result = None
        self.base_ref = ""
        self.checkout = "HEAD"
        self.next_checkout = 0
        self.branches = {}
        self.git_states = {}
        self.status_context = None
        self.branch_details = {}
        self.publication = {}
        self.publication_access = None
        self.remote_url = ""
        self.status_cache = {}
        self.status_pending = set()
        self.review = ReviewStatus()
        self.review_verified = False
        self.integration_key = self.integrated = None
        self.next_integration = 0
        self.main_states = {}
        self.comparisons = {}
        self.reviews = {}
        self.review_cache = getattr(self, "review_cache", {})
        self.access = git.Access()
        self.forge = None
        self.review_due = {}
        self.review_pending = set()
        self.next_status = self.next_probe = 0
        self.git_epoch = getattr(self, "git_epoch", 0) + 1
        self.git_warning = ""
        self.checking = False
        self.reading_status = False

    def inspect_git(self):
        self.reset_git()
        try:
            self.base_ref = self.store.base_ref(self.project)
            target = git.remote(self.project)
            self.access = git.Access(target)
            identity = git.identity(self.project)
        except git.GitError as exc:
            self.git_warning = str(exc)
            return
        if not all(identity) and not specs.read_only(self.project, self.items):
            self.setup_git(identity, required=True)

    def setup_git(self, identity, required=False):
        project = self.project

        def saved(ok):
            if not ok and required:
                self.action_home()
            elif ok and self.project == project:
                self.inspect_git()
                self.poll()

        self.push_screen(GitSetup(project, identity, self.access.remote, required), saved)

    def action_git(self):
        if self.project and not self.busy:
            try:
                identity = git.identity(self.project)
                self.setup_git(identity, required=not all(identity))
            except git.GitError as exc:
                self.notify(self.tr(str(exc)), severity="error")

    def render_base(self, width):
        button = self.w("git-base")
        tab = self.active_page
        status = tab.base_status
        update = self.w("update-base")
        action = self.tr("Actualizar base")
        text = "↻"
        detail = ""
        if tab.checking_base:
            text = "…"
            detail = self.tr("Actualizando la base…" if tab.updating_base else "Comprobando la base…")
        elif status:
            detail = self.tr(status.message)
            if status.error:
                text += " !"
            elif status.behind:
                text += (" ⇅" if status.ahead else " ↓") + str(status.behind)
            elif status.ahead:
                text += " ↑" + str(status.ahead)
        if text == "↻" and width >= 160:
            text += " " + self.tr("Actualizar")
        update.label = Text(text)
        update.styles.width = cell_len(text) + 2
        update.set_class(bool(status and (status.behind or status.error)), "pending")
        update.disabled = tab.checking_base or self.busy
        button.disabled = tab.updating_base
        name = git.base_name(self.base_ref) if self.base_ref else self.checkout
        update.tooltip = Text(action + " · " + name + "\n" + detail)
        label = "⑂ Base " if width >= 62 else "⑂ "
        limit = 13 if width >= 80 else 8
        if width >= 135:
            limit = min(34, max(10, width - 141))
        elif width >= 118:
            limit = min(20, width - 108)
        limit = max(4, limit - (cell_len(text) - 1))
        if width < 54:
            limit = max(2, min(limit, width - 41 - cell_len(text)))
        short = set_cell_size(name, limit - 1) + "…" if cell_len(name) > limit else name
        button.label = Text(label + short + " ▾")
        button.styles.width = cell_len(label + short + " ▾") + 2
        button.tooltip = Text(self.tr("Rama base") + " · " + name + "\n" +
                              self.tr("Solo se aplicará a las ramas nuevas de este proyecto."))
        return button.styles.width.value + update.styles.width.value + 2  # left margins

    def poll_bases(self):
        now = monotonic()
        for tab in self.pages:
            if not tab.path or tab.checking_base or now < tab.base_due:
                continue
            if tab is self.active_page and specs.read_only(tab.path, self.items):
                continue
            tab.checking_base = True
            self.sync_base(tab, self.store.base_ref(tab.path))

    def action_update_base(self):
        tab = self.active_page
        if not self.project or self.busy or tab.checking_base or specs.read_only(self.project, self.items):
            return
        tab.checking_base = tab.updating_base = True
        self.layout_bar()
        return self.sync_base(tab, self.base_ref, apply=True, checkout=self.checkout)

    @work
    async def sync_base(self, tab, selected, apply=False, checkout=None):
        project = tab.path
        try:
            if not apply and tab is not self.active_page:
                items = await asyncio.to_thread(specs.scan, project, include_tasks=False)
                if specs.read_only(project, items):
                    tab.base_due = monotonic() + 60
                    return
            result = await asyncio.to_thread(base.sync, project, selected, apply=apply, checkout=checkout)
        except (git.GitError, OSError, ValueError) as exc:
            result = base.Status(error=str(exc))
        finally:
            tab.checking_base = tab.updating_base = False
        if tab.path != project or self.store.base_ref(project) != selected:
            tab.base_due = 0
            return
        tab.base_due = monotonic() + 60
        advanced = apply and result.behind and not result.ahead
        tab.base_status = base.Status() if advanced else result
        if apply:
            message = self.tr("Base actualizada.") if advanced else self.tr(result.message)
            self.notify(message, title=project.name, markup=False,
                        severity="warning" if result.error or (result.ahead and result.behind) else "information")
        if self.active_page is tab:
            if advanced:
                self.poll()
            else:
                self.layout_bar()

    def choose_base(self, ref):
        self.store.set_base_ref(self.project, ref)
        self.base_ref = ref
        self.active_page.base_due = 0
        self.active_page.base_status = None
        self.poll()

    def action_choose_base(self):
        if not self.project or self.busy or self.active_page.updating_base or specs.read_only(self.project, self.items):
            return
        project = self.project

        def choose(ref):
            if ref is not None and self.project == project:
                self.choose_base(ref)

        try:
            self.checkout = git.current_branch(project)
            self.push_screen(BasePicker(git.base_options(project), self.base_ref, self.checkout), choose)
        except git.GitError as exc:
            self.notify(self.tr(str(exc)), severity="error")

    def update_git(self):
        now = monotonic()
        if not self.base_ref and now >= self.next_checkout:
            self.next_checkout = now + 3
            try:
                checkout = git.current_branch(self.project)
                if self.checkout != checkout and self.checkout != "HEAD":
                    self.active_page.base_due = 0
                    self.active_page.base_status = None
                self.checkout = checkout
            except git.GitError:
                self.checkout = "HEAD"
        if now >= self.next_probe or (self.branches and now >= self.next_status and not self.reading_status):
            try:
                target = git.remote(self.project)
                url = self.push_url(self.project, target)
                if (target, url) != (self.access.remote, self.remote_url):
                    self.invalidate_git()
                    self.access = git.Access(target)
                    self.remote_url = url
                    try:
                        self.forge = Forge.parse(url)
                    except (git.GitError, ValueError):
                        self.forge = None
                if now >= self.next_probe and not self.checking:
                    self.next_probe = now + 60
                    if target:
                        self.checking = True
                        self.probe_access(self.git_epoch, self.project, target)
            except git.GitError as exc:
                self.git_warning = str(exc)
                self.next_probe = now + 60
        context = self.branch_context()
        if context != self.status_context:
            self.status_context = context
            self.git_states.clear()
            self.next_status = 0
            self.reading_status = False
        if self.branches and not self.reading_status and now >= self.next_status:
            self.reading_status = True
            self.next_status = now + 3
            self.branch_states(self.status_context, self.branches)
        warning = self.git_warning or self.access.warning
        if not warning and not self.access.remote:
            warning = ("⚠ Sin remoto · F9 Ajustes → Git" if (self.project / ".git").exists() or specs.bare(self.project)
                       else "Git se iniciará al crear una rama · F9 Ajustes → Git")
        if warning:
            self.change("git-note", Text(self.tr(warning), self.tones["warning"]))
        self.show(git_note=bool(warning))

    @staticmethod
    def push_url(project, target):
        try:
            return git.destination(project, target) if target else ""
        except (git.GitError, ValueError, OSError):
            return ""

    def invalidate_git(self):
        self.git_epoch += 1
        self.checking = self.reading_status = False
        self.next_probe = self.next_status = 0
        self.git_states.clear()
        self.branch_details.clear()
        self.publication.clear()
        self.status_cache.clear()
        self.main_states.clear()
        self.comparisons.clear()
        self.reviews.clear()
        self.review_due.clear()
        self.review_pending.clear()
        if self.forge:
            self.review_cache.pop(self.forge, None)
        self.integration_key = self.integrated = None

    @work(exclusive=True, group="git-access", exit_on_error=False)
    async def probe_access(self, epoch, project, target):
        access = await asyncio.to_thread(git.probe, project, target)
        url = await asyncio.to_thread(self.push_url, project, target)
        if self.is_running and epoch == self.git_epoch:
            if url != self.remote_url:
                self.invalidate_git()
                return
            self.access = access
            if access.heads is not None:
                for name, result in list(self.comparisons.items()):
                    if access.heads.get(name) != result.head or access.heads.get(result.target) != result.base:
                        del self.comparisons[name]
            self.checking = False
            self.next_status = 0
            self.update_git()
            if self.branches and self.forge and self.forge.cli:
                self.refresh_reviews(epoch, self.forge, set(self.branches), access.heads)

    @work(exclusive=True, group="git-reviews")
    async def refresh_reviews(self, epoch, forge, names, heads):
        cached = self.review_cache.get(forge)
        revision = (frozenset(names), heads)
        if cached and monotonic() < cached[0] and revision == cached[1]:
            due, _, reviews = cached
        else:
            try:
                reviews = await asyncio.to_thread(forge.reviews, names)
            except (git.GitError, OSError):
                return
            due = monotonic() + 240
        if (epoch != self.git_epoch or self.forge != forge or names != self.branches.keys()
                or heads != self.access.heads):
            return
        self.review_cache[forge] = due, revision, reviews
        self.reviews = reviews
        for name, review in reviews.items():
            result = self.comparisons.get(name)
            if result and (review.state != "open" or review.target != result.target or review.url != result.url):
                del self.comparisons[name]
            if self.store.review(forge, name) != review.url:
                self.store.remember_review(forge, name, review.url)
        for name in names:
            self.review_due[forge, name] = due, True
        self.next_status = 0
        self.refresh_publication_filter()

    def refresh_publication_filter(self):
        if self.project and self.category == "changes" and self.change_filter in ("push", "pr"):
            self.refresh_catalog()

    def pending_push(self, name):
        return (self.publication_access == self.access
                and self.publication.get(name, (False, False))[0])

    def needs_pr(self, name):
        if (self.publication_access != self.access or not self.publication.get(name, (False, False))[1]
                or not self.forge or name in self.reviews or self.store.review(self.forge, name)):
            return False
        cached = self.review_cache.get(self.forge)
        return bool(cached and monotonic() < cached[0]
                    and cached[1] == (self.branches.keys(), self.access.heads)
                    and name not in cached[2])

    def branch_context(self):
        return BranchContext(self.git_epoch, self.project, self.base_ref, "" if self.base_ref else self.checkout,
                             self.access, self.forge)

    @work(exclusive=True, group="git-status", exit_on_error=False)
    async def branch_states(self, context, branches):
        reviews = self.reviews.copy()
        access = context.access
        known = {}
        for name in branches:
            review = reviews.get(name)
            if review:
                known[name] = ReviewStatus(review.target, int(review.number), review.state, review.head)
            elif self.forge:
                known[name] = self.store.review_status(self.project, name, self.forge)
            else:
                known[name] = ReviewStatus()
        verified = {name for name, review in known.items()
                    if (entry := self.status_cache.get(((context.epoch, name, review.head), review)))
                    and entry[1] and monotonic() < entry[0]}

        def inspect():
            revision = context.revision()
            github = bool(context.forge and context.forge.github)
            states = {name: b.inspect(access) for name, b in branches.items()}
            catalog = {name: b.state(access, reviews.get(name), revision=revision,
                                     github=github, details=states[name]) for name, b in branches.items()}
            publication = {name: git.publication_work(b, states[name], access, known[name],
                                                       name in reviews or name in verified)
                           for name, b in branches.items()}
            return states, catalog, publication

        try:
            states, catalog, publication = await asyncio.to_thread(inspect)
        finally:
            if context is self.status_context:
                self.reading_status = False
        if self.is_running and context is self.status_context and context == self.branch_context():
            if branches != self.branches or reviews != self.reviews:
                self.next_status = 0
                return
            self.publication = publication
            self.publication_access = access
            self.branch_details = states
            self.main_states = {name: state.main for name, state in catalog.items()}
            self.git_states = catalog
            self.refresh_publication_filter()
            self.track_change(self.current)
            self.render_trail(self.current)

    def track_change(self, item):
        branch = self.branches.get(item.branch) if item and item.kind in ("changes", "archive") else None
        self.review = ReviewStatus()
        self.review_verified = False
        if not branch or not self.w("right").display:
            self.integration_key = self.integrated = None
            return
        state = self.branch_details.get(branch.name, git.BranchState())
        now = monotonic()
        context = (self.git_epoch, branch.name, state.head)
        if self.forge:
            self.review = self.store.review_status(self.project, branch.name, self.forge)
            url = self.store.review(self.forge, branch.name)
            if self.review.number and url != self.forge.link(self.review.number):
                self.review = ReviewStatus()
            expires, checked = self.status_cache.get((context, self.review), (0, False))
            self.review_verified = checked and now < expires
            if state.head and now >= expires and context not in self.status_pending:
                self.status_cache = {k:v for k,v in self.status_cache.items() if v[0] > now}
                self.status_pending.add(context)
                self.read_review(context, branch, self.forge, self.review, self.access.remote)
        key = (context, state, self.access, self.review, self.review_verified)
        if key != self.integration_key or now >= self.next_integration:
            if key != self.integration_key:
                self.integrated = None
            self.integration_key = key
            self.next_integration = float("inf")
            self.read_integration(key, branch)

    @work(group="review-status", exit_on_error=False)
    async def read_review(self, context, branch, forge, known, remote):
        def read():
            try:
                result = forge.lookup(branch.name, known)
            except (git.GitError, OSError, ValueError):
                result = None
            branch.check()
            return result, git.git(branch.tree, "rev-parse", "HEAD"), self.push_url(branch.tree, remote)

        try:
            result, head, url = await asyncio.to_thread(read)
        except (git.GitError, OSError):
            return
        finally:
            self.status_pending.discard(context)
        item = self.current
        if (not self.is_running or not item or not self.w("right").display or url != self.remote_url
                or context != (self.git_epoch, item.branch, head)
                or self.review != known):
            return
        if result and result.number:
            current_url = self.store.review(forge, branch.name)
            if current_url and current_url != forge.link(result.number):
                result = None
        if result and result.number:
            self.store.save_review(self.project, branch.name, forge, result)
            self.refresh_publication_filter()
            self.render_review(branch.name)
            known = result
        # A form is only a hint, even if the API has not found its PR yet.
        checked = result is not None and (bool(result.number) or not known.base)
        self.status_cache[context, known] = (monotonic() + REVIEW_TTL, checked)
        self.track_change(item)
        self.render_trail(item)

    @work(exclusive=True, group="integration", exit_on_error=False)
    async def read_integration(self, key, branch):
        _, state, access, review, verified = key
        _, included = await asyncio.to_thread(git.integration, branch, state, access, review, verified)
        if self.is_running and key == self.integration_key:
            self.integrated = included
            self.next_integration = monotonic() + 3
            self.render_trail(self.current)

    def git_label(self, item):
        if item.source:
            return "Solo lectura"
        if not item.branch:
            return "Sin rama propia"
        state = self.git_states.get(item.branch)
        status = state.status if state else "Rama local"
        if status == "Sin publicar" and item.branch in self.reviews:
            return "Sin rama remota"
        return status

    def checkable_review(self, item):
        if not item or not item.branch or not self.forge or not self.forge.cli:
            return ""
        review = self.reviews.get(item.branch)
        if review and review.state in ("closed", "merged"):
            return ""
        return self.store.review(self.forge, item.branch)

    def action_check_conflicts(self):
        item = self.current
        url = self.checkable_review(item)
        if not url or self.agent or self.busy or len(self.screen_stack) != 1:
            return
        branch = self.branches[item.branch]
        epoch, remote = self.git_epoch, self.access.remote
        self.comparisons.pop(branch.name, None)

        async def open_agent(result):
            if (result and epoch == self.git_epoch and self.current and self.current.branch == branch.name
                    and self.checkable_review(self.current) == result.url and remote == self.access.remote):
                await self.launch("resolve", result.context(remote))

        self.push_screen(ConflictDialog(branch, remote, self.forge, url, self.reviews.get(branch.name)), open_agent)

    def integration_label(self, item):
        state = self.git_states.get(item.branch)
        main = self.main_states.get(item.branch, state.main if state else "main sin comprobar")
        label = Text("✓ " if main == "En main" else "· ")
        label.append(self.tr(main), self.tones["finished" if main == "En main" else "muted"])
        review = self.reviews.get(item.branch)
        url = self.store.review(self.forge, item.branch) if self.forge else ""
        if url:
            state = {"open": "Abierta", "closed": "Cerrada", "merged": "Fusionada"}.get(
                review.state if review else "", "")
            label.append("\nPR #" + url.rsplit("/", 1)[-1], self.tones["primary"])
            result = self.comparisons.get(item.branch)
            if result and result.files:
                label.append(" ⚠ " + self.tr("Conflictos"), "bold " + self.tones["error"])
                if not result.confirmed:
                    label.append(" · " + result.target, self.tones["muted"])
            elif result and result.confirmed:
                label.append(" ✓ " + self.tr("Sin conflictos"), self.tones["finished"])
            elif state:
                label.append(" · " + self.tr(state), self.tones["muted"])
        elif item.kind == "archive" and self.forge and main != "En main":
            # A retry deadline alone is not proof that the branch has no PR.
            due, checked = self.review_due.get((self.forge, item.branch), (0, False))
            known = self.store.review_status(self.project, item.branch, self.forge)
            head = self.branch_details.get(item.branch, git.BranchState()).head
            context = self.git_epoch, item.branch, head
            expires, verified = self.status_cache.get((context, known), (0, False))
            now = monotonic()
            pending = not known.base and ((checked and now < due) or (verified and now < expires))
            label.append("\n" + self.tr("Pendiente de PR" if pending else "PR sin comprobar"),
                         self.tones["warning" if pending else "muted"])
        return label

    async def workspace(self, item):
        if item and item.branch:
            branch = self.branches[item.branch]
            await asyncio.to_thread(branch.check)
        else:
            project = self.project
            if self.active_page.updating_base:
                raise git.GitError("Actualizando la base…")
            branch = await asyncio.to_thread(git.create_branch, project, self.store.home, item, self.base_ref)
            self.store.save_branch(project, branch)
            self.next_probe = self.next_status = 0
        return branch

    async def action_branch(self):
        item, project = self.current, self.project
        if not item or item.source or item.branch or item.kind == "draft" or self.busy:
            return
        self.busy = True
        try:
            if not all(git.identity(project)):
                self.setup_git(git.identity(project), required=True)
                return
            branch = await self.workspace(item)
            if self.project == project:
                self.select(branch.key)
            self.notify(self.tr("Rama creada") + " · " + branch.name)
        except (git.GitError, OSError, ValueError) as exc:
            self.notify(self.tr(str(exc)), severity="warning", timeout=8)
        finally:
            self.busy = False
            if self.project == project:
                self.poll()

    def can_request(self, branch):
        return not self.forge or ((self.forge, branch) not in self.review_pending
                                  and not self.store.review(self.forge, branch))

    def render_review(self, branch):
        forge = self.forge
        url = self.store.review(forge, branch) if forge and branch else ""
        key = forge, branch
        if (branch and forge and forge.cli and not url and key not in self.review_pending
                and monotonic() >= self.review_due.get(key, (0, False))[0]):
            self.review_pending.add(key)
            self.probe_review(self.git_epoch, forge, branch)
        link = self.w("existing-pr")
        link.display = bool(url)
        if url:
            link.url = link.tooltip = url
            link.text = "PR #" + url.rsplit("/", 1)[-1] + " ↗"
        visible = bool(branch) and not url and key not in self.review_pending
        self.w("pull-request").display = visible
        for screen in self.screen_stack:
            if isinstance(screen, GitSetup):
                for button in screen.query("#git-spec"):
                    button.display = visible if branch else True

    async def lookup_review(self, forge, branch):
        url = self.store.review(forge, branch)
        if not url:
            url = await asyncio.to_thread(forge.find, branch)
            if url:
                self.store.remember_review(forge, branch, url)
        return url

    @work
    async def probe_review(self, epoch, forge, branch):
        try:
            await self.lookup_review(forge, branch)
            checked = True
        except git.GitError:
            # Retry later. Opening the dialog always runs a fresh check and reports failures.
            checked = False
        if epoch == self.git_epoch:
            key = forge, branch
            self.review_pending.discard(key)
            self.review_due[key] = monotonic() + 120, checked
            self.refresh_publication_filter()
            if self.current and self.current.branch == branch and self.forge == forge:
                self.render_review(branch)
                self.render_trail(self.current)

    async def action_pull_request(self, *, review=None):
        item = self.current
        if not item or specs.read_only(self.project, self.items) or item.kind == "draft" or self.busy:
            return
        if not item.branch:
            self.notify(self.tr("Primero crea la rama con B."), severity="warning")
            return
        if not self.access.remote:
            self.action_git()
            return
        if not self.can_request(item.branch):
            return
        self.busy = True
        epoch = self.git_epoch
        try:
            plan = await asyncio.to_thread(git.preview, self.branches[item.branch], self.access.remote)
            if epoch != self.git_epoch or not self.current or self.current.key != item.key:
                return
            dialog = PullRequest(plan, item)
            self.forge = dialog.forge
            try:
                url = await self.lookup_review(dialog.forge, item.branch)
            except git.GitError:
                dialog.unverified = True
                dialog.direct = False
                url = ""
            if epoch != self.git_epoch or not self.current or self.current.key != item.key:
                return
            if url:
                self.render_review(item.branch)
                self.notify(self.tr("Ya existe una solicitud para esta rama."))
                return
            if review:
                dialog.control_review = review
            return self.push_screen(dialog, lambda _: self.poll())
        except (git.GitError, OSError, ValueError) as exc:
            self.notify(self.tr(str(exc)), severity="warning", timeout=8)
        finally:
            self.busy = False

    async def action_upload(self, *, review=None):
        item = self.current
        if (not item or self.busy or item.source or item.kind == "draft"
                or (item.kind == "archive" and not item.branch)):
            return
        if not self.access.remote:
            self.action_git()
            return
        self.busy = True
        try:
            if not all(git.identity(self.project)):
                self.setup_git(git.identity(self.project), required=True)
                return
            project, remote = self.project, self.access.remote
            branch = await self.workspace(item)
            if self.project != project or self.key != item.key:
                return
            self.select(branch.key, resume=False)
            plan = await asyncio.to_thread(git.preview, branch, remote)
            if self.project != project or self.key != branch.key or remote != self.access.remote:
                return
            def confirmed(ok):
                if ok:
                    self.send_branch(plan, review=review)
                elif review:
                    review.complete("cancelled")
            return self.push_screen(ReviewPush(plan), confirmed)
        except (git.GitError, OSError, ValueError) as exc:
            self.notify(self.tr(str(exc)), severity="warning", timeout=8)
        finally:
            self.busy = False

    def published(self, project, plan, head, forge=None, review=None):
        name = plan.branch.name
        if review and (review.number or not self.store.review_status(project, name, forge).number):
            self.store.save_review(project, name, forge, review)
        if (self.project == project and self.access.remote == plan.remote
                and self.remote_url == plan.url):
            self.invalidate_git()
            heads = dict(self.access.heads or {})
            heads[name] = head
            self.access = git.Access(plan.remote, heads=heads)
            if review and review.number:
                self.status_cache[(self.git_epoch, name, head), review] = (monotonic() + REVIEW_TTL, True)

    @work(exclusive=True, group="publish")
    async def send_branch(self, plan, *, review=None):
        project = self.project
        self.busy = True
        self.git_warning = self.tr("Subiendo") + " " + plan.branch.name + "…"
        self.update_git()
        try:
            if review and not review.valid():
                review.complete("failed")
                return
            head = await asyncio.to_thread(git.publish, plan)
        except (git.GitError, OSError, ValueError) as exc:
            if review:
                review.complete("failed")
            self.notify(self.tr(str(exc)), severity="warning", title=self.tr("No se pudo subir la rama"), timeout=10)
            if self.project == project:
                self.git_warning = "⚠ Falló la subida. Revisa los permisos y el estado del remoto · F9"
        else:
            if review:
                review.complete("succeeded")
            self.notify(self.tr("Rama subida") + " · " + plan.branch.name)
            if self.project == project:
                self.git_warning = ""
                self.published(project, plan, head)
        finally:
            self.busy = False
            if self.project == project:
                self.next_probe = self.next_status = 0
                self.poll()
