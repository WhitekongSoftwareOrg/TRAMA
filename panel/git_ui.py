"""Git configuration, branch indicators and the explicit publication action."""
import asyncio
from time import monotonic
import re

from rich.cells import set_cell_size, cell_len
from rich.text import Text
from textual import work
from textual.containers import Vertical, Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Input, OptionList, Static

from . import repository as git, specs
from .pulls import Forge, PullRequest, Review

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
                    yield Button("Pull request" if item.branch else self.app.tr("Crear rama"), id="git-spec")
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


class GitPanel:
    def reset_git(self):
        self.base_ref = ""
        self.checkout = "HEAD"
        self.next_checkout = 0
        self.branches = {}
        self.git_states = {}
        self.remote_url = ""
        self.forge = None
        self.review_cache = {}
        self.review_pending = set()
        self.review = Review()
        self.review_verified = False
        self.integration_key = self.integrated = None
        self.next_integration = 0
        self.access = git.Access()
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
        name = git.base_name(self.base_ref) if self.base_ref else self.checkout
        label = "⑂ Base " if width >= 62 else "⑂ "
        limit = 13 if width >= 80 else 8
        if width >= 135:
            limit = min(34, width - 125)
        elif width >= 118:
            limit = min(20, width - 108)
        short = set_cell_size(name, limit - 1) + "…" if cell_len(name) > limit else name
        button.label = Text(label + short + " ▾")
        button.styles.width = cell_len(label + short + " ▾") + 2
        button.tooltip = Text(self.tr("Rama base") + " · " + name + "\n" +
                              self.tr("Solo se aplicará a las ramas nuevas de este proyecto."))

    def action_choose_base(self):
        if not self.project or self.busy or specs.read_only(self.project, self.items):
            return
        project = self.project

        def choose(ref):
            if ref is not None and self.project == project:
                self.store.set_base_ref(project, ref)
                self.base_ref = ref
                self.poll()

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
                self.checkout = git.current_branch(self.project)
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
        if self.branches and not self.reading_status and now >= self.next_status:
            self.reading_status = True
            self.next_status = now + 3
            self.branch_states(self.git_epoch, self.branches, self.access)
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
        self.review_cache.clear()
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
            self.checking = False
            self.next_status = 0
            self.update_git()

    @work(exclusive=True, group="git-status", exit_on_error=False)
    async def branch_states(self, epoch, branches, access):
        states = await asyncio.to_thread(
            lambda: {name: b.inspect(access) for name, b in branches.items()})
        if self.is_running and epoch == self.git_epoch:
            self.reading_status = False
            if access != self.access:
                self.next_status = 0
                self.update_git()
                return
            self.git_states = states
            self.track_change(self.current)
            self.render_trail(self.current)

    def track_change(self, item):
        branch = self.branches.get(item.branch) if item and item.kind in ("changes", "archive") else None
        self.review = Review()
        self.review_verified = False
        if not branch or not self.w("right").display:
            self.integration_key = self.integrated = None
            return
        state = self.git_states.get(branch.name, git.BranchState())
        now = monotonic()
        context = (self.git_epoch, branch.name, state.head)
        if self.forge:
            self.review = self.store.review(self.project, branch.name, self.forge)
            expires, checked = self.review_cache.get((context, self.review), (0, False))
            self.review_verified = checked and now < expires
            if state.head and now >= expires and context not in self.review_pending:
                self.review_cache = {k:v for k,v in self.review_cache.items() if v[0] > now}
                self.review_pending.add(context)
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
            self.review_pending.discard(context)
        item = self.current
        if (not self.is_running or not item or not self.w("right").display or url != self.remote_url
                or context != (self.git_epoch, item.branch, head)
                or self.store.review(self.project, branch.name, forge) != known):
            return
        if result and result.number:
            self.store.save_review(self.project, branch.name, forge, result)
            known = result
        # A form is only a hint, even if the API has not found its PR yet.
        checked = result is not None and (bool(result.number) or not known.base)
        self.review_cache[context, known] = (monotonic() + REVIEW_TTL, checked)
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
        return state.label if state else "Rama local"

    async def workspace(self, item):
        if item and item.branch:
            branch = self.branches[item.branch]
            await asyncio.to_thread(branch.check)
        else:
            project = self.project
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

    async def action_pull_request(self):
        item = self.current
        if not item or specs.read_only(self.project, self.items) or item.kind == "draft" or self.busy:
            return
        if not item.branch:
            self.notify(self.tr("Primero crea la rama con B."), severity="warning")
            return
        if not self.access.remote:
            self.action_git()
            return
        self.busy = True
        epoch = self.git_epoch
        try:
            plan = await asyncio.to_thread(git.preview, self.branches[item.branch], self.access.remote)
            if epoch == self.git_epoch and self.current and self.current.key == item.key:
                self.push_screen(PullRequest(plan, item), lambda _: self.poll())
        except (git.GitError, OSError, ValueError) as exc:
            self.notify(self.tr(str(exc)), severity="warning", timeout=8)
        finally:
            self.busy = False

    async def action_upload(self):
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
            branch = await self.workspace(item)
            self.select(branch.key)
            plan = await asyncio.to_thread(git.preview, branch, self.access.remote)
            self.push_screen(ReviewPush(plan), lambda ok: self.send_branch(plan) if ok else None)
        except (git.GitError, OSError, ValueError) as exc:
            self.notify(self.tr(str(exc)), severity="warning", timeout=8)
        finally:
            self.busy = False

    def published(self, project, plan, head, forge=None, review=None):
        name = plan.branch.name
        if review and (review.number or not self.store.review(project, name, forge).number):
            self.store.save_review(project, name, forge, review)
        if (self.project == project and self.access.remote == plan.remote
                and self.remote_url == plan.url):
            self.invalidate_git()
            heads = dict(self.access.heads or {})
            heads[name] = head
            self.access = git.Access(plan.remote, heads=heads)
            if review and review.number:
                self.review_cache[(self.git_epoch, name, head), review] = (monotonic() + REVIEW_TTL, True)

    @work(exclusive=True, group="publish")
    async def send_branch(self, plan):
        project = self.project
        self.busy = True
        self.git_warning = self.tr("Subiendo") + " " + plan.branch.name + "…"
        self.update_git()
        try:
            head = await asyncio.to_thread(git.publish, plan)
        except (git.GitError, OSError, ValueError) as exc:
            self.notify(self.tr(str(exc)), severity="warning", title=self.tr("No se pudo subir la rama"), timeout=10)
            if self.project == project:
                self.git_warning = "⚠ Falló la subida. Revisa los permisos y el estado del remoto · F9"
        else:
            self.notify(self.tr("Rama subida") + " · " + plan.branch.name)
            if self.project == project:
                self.git_warning = ""
                self.published(project, plan, head)
        finally:
            self.busy = False
            if self.project == project:
                self.next_probe = self.next_status = 0
                self.poll()
