"""Git configuration, branch indicators and the explicit publication action."""
import asyncio
from dataclasses import dataclass
import json
from pathlib import Path
from time import monotonic
import re

from rich.cells import set_cell_size, cell_len
from rich.text import Text
from textual import work
from textual.containers import Vertical, Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Input, OptionList, Static

from . import base, repository as git, specs
from .pulls import Forge, PullRequest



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

    def read_states(self, branches, reviews):
        try:
            revision = git.git(self.project, "--no-lazy-fetch", "rev-parse", "--verify",
                               "--end-of-options", (self.selected or "HEAD") + "^{commit}", optional=True)
        except (git.GitError, OSError):
            revision = None
        github = bool(self.forge and self.forge.github)
        return {name: branch.state(self.access, reviews.get(name), revision=revision, github=github)
                for name, branch in branches.items()}


class GitPanel:
    def reset_git(self):
        self.base_ref = ""
        self.checkout = "HEAD"
        self.next_checkout = 0
        self.branches = {}
        self.git_states = {}
        self.status_context = None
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
            limit = min(34, width - 125)
        elif width >= 118:
            limit = min(20, width - 108)
        limit = max(4, limit - (cell_len(text) - 1))
        if width < 54:
            limit = max(2, min(limit, width - 38 - cell_len(text)))
        short = set_cell_size(name, limit - 1) + "…" if cell_len(name) > limit else name
        button.label = Text(label + short + " ▾")
        button.styles.width = cell_len(label + short + " ▾") + 2
        button.tooltip = Text(self.tr("Rama base") + " · " + name + "\n" +
                              self.tr("Solo se aplicará a las ramas nuevas de este proyecto."))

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
        self.render_base(self.size.width)
        self.sync_base(tab, self.base_ref, apply=True, checkout=self.checkout)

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
                self.status_context = None
                self.poll()
            else:
                self.render_base(self.size.width)

    def action_choose_base(self):
        if not self.project or self.busy or self.active_page.updating_base or specs.read_only(self.project, self.items):
            return
        project = self.project

        def choose(ref):
            if ref is not None and self.project == project:
                self.store.set_base_ref(project, ref)
                self.base_ref = ref
                self.active_page.base_due = 0
                self.active_page.base_status = None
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
                checkout = git.current_branch(self.project)
                if self.checkout != checkout and self.checkout != "HEAD":
                    self.active_page.base_due = 0
                    self.active_page.base_status = None
                self.checkout = checkout
            except git.GitError:
                self.checkout = "HEAD"
        if not self.checking and now >= self.next_probe:
            try:
                target = git.remote(self.project)
                try:
                    forge = Forge.parse(git.destination(self.project, target)) if target else None
                except (git.GitError, ValueError):
                    forge = None
                if target != self.access.remote or forge != self.forge:
                    self.access = git.Access(target)
                    self.forge = forge
                    self.reviews = {}
                if target:
                    self.checking = True
                    self.probe_access(self.git_epoch, self.project, target)
            except git.GitError as exc:
                self.git_warning = str(exc)
            self.next_probe = now + 60
        context = self.branch_context()
        if context != self.status_context:
            self.status_context = context
            self.git_states = {}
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

    @work(exclusive=True, group="git-access", exit_on_error=False)
    async def probe_access(self, epoch, project, target):
        access = await asyncio.to_thread(git.probe, project, target)
        if epoch == self.git_epoch:
            self.access = access
            self.checking = False
            self.next_status = 0
            self.update_git()
            if self.branches and self.forge and self.forge.cli:
                self.refresh_reviews(epoch, self.forge, set(self.branches), access.heads)

    @work(exclusive=True, group="git-reviews")
    async def refresh_reviews(self, epoch, forge, names, heads):
        cached = self.review_cache.get(forge)
        revision = {name: (heads or {}).get(name) for name in names | {"main"}}
        if cached and monotonic() < cached[0] and revision == cached[1]:
            due, _, reviews = cached
        else:
            try:
                reviews = await asyncio.to_thread(forge.reviews, names)
            except git.GitError:
                return
            due = monotonic() + 240
            self.review_cache[forge] = due, revision, reviews
        if epoch != self.git_epoch or self.forge != forge:
            return
        self.reviews = reviews
        for name, review in reviews.items():
            if self.store.review(forge, name) != review.url:
                self.store.remember_review(forge, name, review.url)
        for name in names:
            self.review_due[forge, name] = due
        self.next_status = 0

    def branch_context(self):
        return BranchContext(self.git_epoch, self.project, self.base_ref, "" if self.base_ref else self.checkout,
                             self.access, self.forge)

    @work(exclusive=True, group="git-status", exit_on_error=False)
    async def branch_states(self, context, branches):
        try:
            states = await asyncio.to_thread(context.read_states, branches, self.reviews.copy())
            if context is self.status_context and context == self.branch_context():
                self.git_states = states
        finally:
            if context is self.status_context:
                self.reading_status = False

    def git_label(self, item):
        if item.source:
            return "Solo lectura"
        if not item.branch:
            return "Sin rama propia"
        state = self.git_states.get(item.branch)
        return state.status if state else "Rama local"

    def conflict(self, item):
        review = self.reviews.get(item.branch) if item else None
        return review if review and review.state == "open" and review.conflict else None

    def integration_label(self, item):
        state = self.git_states.get(item.branch)
        main = state.main if state else "main sin comprobar"
        label = Text("✓ " if main == "En main" else "· ")
        label.append(self.tr(main), self.tones["finished" if main == "En main" else "muted"])
        review = self.reviews.get(item.branch)
        url = self.store.review(self.forge, item.branch) if self.forge else ""
        if url:
            state = {"open": "Abierta", "closed": "Cerrada", "merged": "Fusionada"}.get(
                review.state if review else "", "")
            label.append("\nPR #" + url.rsplit("/", 1)[-1], self.tones["primary"])
            if self.conflict(item):
                label.append(" ⚠ " + self.tr("Conflictos"), "bold " + self.tones["error"])
            elif state:
                label.append(" · " + self.tr(state), self.tones["muted"])
        return label

    async def resolution_context(self, branch, expected):
        remote = self.access.remote
        plan = await asyncio.to_thread(git.preview, branch, remote)
        forge = Forge.parse(plan.url)
        if forge != self.forge or branch.name != expected.source:
            raise git.GitError("La solicitud ha cambiado. Vuelve a comprobarla.")
        current = await asyncio.to_thread(forge.detail, expected.number, branch.name)
        self.review_cache.pop(forge, None)
        self.next_probe = 0
        if (current.url != expected.url or current.state != "open" or not current.conflict
                or current.target != expected.target or not current.target):
            self.reviews[branch.name] = current
            raise git.GitError("La solicitud ha cambiado. Vuelve a comprobarla.")
        if plan.files or plan.head != current.head:
            raise git.GitError("Sincroniza la rama de la PR antes de resolver los conflictos.")
        return json.dumps(dict(pr=current.url, remote=remote, source=branch.name,
                               target=current.target, head=current.head), ensure_ascii=False)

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
                and monotonic() >= self.review_due.get(key, 0)):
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
        except git.GitError:
            # Retry later. Opening the dialog always runs a fresh check and reports failures.
            pass
        if epoch == self.git_epoch:
            key = forge, branch
            self.review_pending.discard(key)
            self.review_due[key] = monotonic() + 120
            if self.current and self.current.branch == branch and self.forge == forge:
                self.render_review(branch)

    async def action_pull_request(self):
        item = self.current
        if not item or item.source or item.kind == "draft" or self.busy:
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
        try:
            plan = await asyncio.to_thread(git.preview, self.branches[item.branch], self.access.remote)
            dialog = PullRequest(plan, item)
            self.forge = dialog.forge
            try:
                url = await self.lookup_review(dialog.forge, item.branch)
            except git.GitError:
                dialog.unverified = True
                dialog.direct = False
                url = ""
            if url:
                self.render_review(item.branch)
                self.notify(self.tr("Ya existe una solicitud para esta rama."))
                return
            self.push_screen(dialog)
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
                if self.access.heads is not None:
                    heads = dict(self.access.heads)
                    heads[plan.branch.name] = head
                    self.access = git.Access(plan.remote, heads=heads)
        finally:
            self.busy = False
            if self.project == project:
                self.next_probe = self.next_status = 0
                self.poll()
