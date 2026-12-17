"""Review and submit a specification's branch using the host's authenticated CLI."""
import asyncio
from dataclasses import dataclass
from http.client import HTTPException
import json
import re
import shutil
import subprocess
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import urlopen

from rich.text import Text
from textual import work
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Link, Static, TextArea

from . import repository as git


@dataclass(frozen=True)
class Review:
    url: str
    source: str
    target: str
    head: str
    state: str
    merge_commit: str = ""

    @property
    def number(self):
        return self.url.rsplit("/", 1)[-1]


@dataclass(frozen=True)
class ReviewStatus:
    """Last verified association for the selected change, or a proposed base only."""
    base: str = ""
    number: int = 0
    state: str = ""
    head: str = ""


@dataclass(frozen=True)
class Forge:
    host: str
    repo: str
    cli: str

    @classmethod
    def parse(cls, url):
        if "://" in url:
            parts = urlsplit(url)
            host, path = parts.hostname or "", parts.path
        else:
            match = re.fullmatch(r"(?:[^/@:\s]+@)?([\w.-]+):(.+)", url)
            host, path = match.groups() if match else ("", "")
        host = host.lower()
        repo = path.strip("/").removesuffix(".git")
        if host == "ssh.github.com":
            host = "github.com"
        # Never pass credentials or the raw push URL to a web link or provider CLI.
        if (not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", host)
                or not re.fullmatch(r"[\w.-]+(?:/[\w.-]+)+", repo)
                or any(p in (".", "..") for p in repo.split("/"))):
            raise git.GitError("El remoto no tiene un proveedor de pull requests compatible.")
        if host == "github.com" and repo.count("/") == 1:
            return cls(host, repo, "gh")
        if host == "gitlab.com":
            return cls(host, repo, "glab")
        # For self-hosted instances use the web form, without passing local tokens.
        if host.startswith(("github.", "gitlab.")) or host == "bitbucket.org":
            return cls(host, repo, "")
        raise git.GitError("El remoto no tiene un proveedor de pull requests compatible.")

    @property
    def github(self):
        return self.host.startswith("github.")

    def form(self, source, base, title, body):
        root = f"https://{self.host}/{self.repo}"
        if self.github:
            return (f"{root}/compare/{quote(base)}...{quote(source)}?" +
                    urlencode(dict(quick_pull=1, title=title, body=body)))
        if self.host == "bitbucket.org":
            return root + "/pull-requests/new?" + urlencode(dict(source=source, dest=base))
        fields = dict(source_branch=source, target_branch=base, title=title, description=body)
        return root + "/-/merge_requests/new?" + urlencode({f"merge_request[{k}]":v for k,v in fields.items()})

    def api(self, endpoint, payload=None):
        command = [self.cli, "api", "--hostname", self.host, endpoint]
        data = b""
        if payload is not None:
            command.extend(["--method", "POST", "--input", "-"])
            data = json.dumps(payload).encode()
        try:
            result = subprocess.run(command, input=data, capture_output=True, timeout=35,
                                    env=dict(git.git_env(), GH_PROMPT_DISABLED="1", NO_COLOR="1"))
            if not result.returncode:
                return json.loads(result.stdout)
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        raise git.GitError("Comprueba los permisos del repositorio y la sesión de la CLI.")

    @property
    def endpoint(self):
        if self.github:
            return f"repos/{self.repo}/pulls"
        return f"projects/{quote(self.repo, safe='')}/merge_requests"

    def link(self, number):
        path = "pull" if self.github else "-/merge_requests"
        return f"https://{self.host}/{self.repo}/{path}/{number}"

    def number(self, url):
        if isinstance(url, str):
            tail = url.rsplit("/", 1)[-1]
            if re.fullmatch("[1-9][0-9]{0,15}", tail) and url == self.link(tail):
                return int(tail)
        raise git.GitError("Respuesta inesperada del proveedor.")

    def review_url(self, result):
        key = "html_url" if self.github else "web_url"
        url = result.get(key) if isinstance(result, dict) else None
        self.number(url)
        return url

    def read(self, query):
        try:
            return self.api(query)
        except git.GitError:
            # Public repositories also work without a configured gh/glab session.
            root = "https://api.github.com/" if self.github else "https://gitlab.com/api/v4/"
            try:
                with urlopen(root + query, timeout=8) as response:
                    return json.load(response)
            except (OSError, ValueError, HTTPException):
                raise git.GitError("No se pudo comprobar si ya existe una PR.") from None

    def parse_review(self, row):
        if not isinstance(row, dict):
            raise git.GitError("Respuesta inesperada del proveedor.")
        state = row.get("state")
        if self.github:
            head, base = row.get("head"), row.get("base", {})
            if not isinstance(head, dict) or not isinstance(base, dict):
                raise git.GitError("Respuesta inesperada del proveedor.")
            repo = head.get("repo")
            if not isinstance(repo, dict) or str(repo.get("full_name")).casefold() != self.repo.casefold():
                return None
            source, target, oid = head.get("ref"), base.get("ref"), head.get("sha")
            if row.get("merged") or row.get("merged_at"):
                state = "merged"
        else:
            if not row.get("source_project_id") or row["source_project_id"] != row.get("target_project_id"):
                return None
            source, target, oid = row.get("source_branch"), row.get("target_branch"), row.get("sha")
            if state == "opened":
                state = "open"
        if not isinstance(source, str):
            raise git.GitError("Respuesta inesperada del proveedor.")
        return Review(self.review_url(row), source, target or "", oid or "", state or "",
                      row.get("merge_commit_sha") or row.get("squash_commit_sha") or "")

    def verified_status(self, row, source):
        review = self.parse_review(row)
        if (not review or review.source != source or not isinstance(review.target, str)
                or not review.target or review.target == source or not isinstance(review.head, str)
                or not review.head or review.state not in ("open", "merged", "closed")):
            return None
        number = self.number(review.url)
        if number != row.get("number" if self.github else "iid"):
            return None
        if self.github and row["base"]["repo"]["full_name"].casefold() != self.repo.casefold():
            return None
        return ReviewStatus(review.target, number, review.state, review.head)

    def lookup(self, source, known=ReviewStatus()):
        """Only report a verified destination for an unambiguous association."""
        if not self.cli or not shutil.which(self.cli):
            return None
        try:
            if known.number:
                review = self.verified_status(self.api(f"{self.endpoint}/{known.number}"), source)
                if review and review.number == known.number and review.base == known.base:
                    return review
                return None
            filters = dict(state="all", per_page=100)
            if self.github:
                filters["head"] = self.repo.split("/")[0] + ":" + source
            else:
                filters.update(source_branch=source, scope="all")
            rows = self.api(self.endpoint + "?" + urlencode(filters))
            if not isinstance(rows, list) or len(rows) >= 100:
                return None
            candidates = [self.verified_status(row, source) for row in rows]
            if any(r is None for r in candidates):
                return None
            if known.base:
                candidates = [r for r in candidates if r.base == known.base]
            choices = [r for r in candidates if r.state == "open"] or candidates
            if not choices:
                return ReviewStatus()
            return choices[0] if len(choices) == 1 else None
        except (git.GitError, KeyError, TypeError, AttributeError, ValueError):
            return None

    def detail(self, number, source):
        if not self.cli or not re.fullmatch(r"[0-9]+", number):
            raise git.GitError("Respuesta inesperada del proveedor.")
        review = self.parse_review(self.read(f"{self.endpoint}/{number}"))
        if not review or review.source != source or review.number != number:
            raise git.GitError("La solicitud ha cambiado. Vuelve a comprobarla.")
        return review

    def list_reviews(self, **filters):
        if not self.github:
            filters["scope"] = "all"
        rows = self.read(self.endpoint + "?" + urlencode(dict(state="all", **filters)))
        if not isinstance(rows, list):
            raise git.GitError("Respuesta inesperada del proveedor.")
        return [self.parse_review(row) for row in rows]

    def reviews(self, sources):
        """Batch recent requests and only query missing branches on large repositories."""
        result = {}
        rows = self.list_reviews(per_page=100)
        for review in rows:
            if review and review.source in sources and review.source not in result:
                result[review.source] = review
        if len(rows) == 100:
            for source in sources - result.keys():
                if review := self.by_source(source):
                    result[source] = review
        return result

    def by_source(self, source):
        if self.github:
            filters = dict(head=self.repo.split("/")[0] + ":" + source)
        else:
            filters = dict(source_branch=source)
        return next((r for r in self.list_reviews(**filters) if r and r.source == source), None)

    def find(self, source):
        """A Trama branch identifies one change, even after a merge or a target change."""
        review = self.by_source(source) if self.cli else None
        return review.url if review else ""

    def request(self, source, base, title, body):
        existing = self.find(source)
        if existing:
            return "Ya existe una solicitud para esta rama.", existing
        if self.github:
            payload = dict(head=source, base=base, title=title, body=body)
        else:
            payload = dict(source_branch=source, target_branch=base, title=title, description=body)
        row = self.api(self.endpoint, payload)
        try:
            review = self.verified_status(row, source)
        except (KeyError, TypeError, AttributeError):
            review = None
        if not review or review.base != base or review.state != "open":
            raise git.GitError("Respuesta inesperada del proveedor.")
        return "Solicitud creada.", self.link(review.number)


def default_base(plan):
    ref = git.git(plan.branch.tree, "symbolic-ref", "--quiet", f"refs/remotes/{plan.remote}/HEAD", optional=True)
    return ref.removeprefix(f"refs/remotes/{plan.remote}/")


def remote_base(plan):
    result = git.git(plan.branch.tree, "ls-remote", "--symref", "--", plan.url, "HEAD", timeout=12)
    return next((line.split("\t")[0].removeprefix("ref: refs/heads/") for line in result.splitlines()
                 if line.startswith("ref: refs/heads/")), "")


def push_for_review(plan, base):
    branch = plan.branch
    if not base or base == branch.name or base.startswith("-"):
        raise git.GitError("Elige otra rama de destino.")
    if git.git(branch.tree, "check-ref-format", "--branch", base, optional=True) != base:
        raise git.GitError("Elige otra rama de destino.")
    target = git.git(branch.tree, "ls-remote", "--heads", "--", plan.url, f"refs/heads/{base}", timeout=15)
    oid = next((line.split("\t")[0] for line in target.splitlines() if line.endswith("\trefs/heads/" + base)), "")
    if not oid:
        raise git.GitError("La rama de destino no existe en el remoto.")
    if not plan.files and (oid == plan.head or git.git(branch.tree, "--no-lazy-fetch", "merge-base",
                                                      oid, plan.head, optional=True) == plan.head):
        raise git.GitError("No hay commits ni cambios para enviar a esa rama.")
    return git.publish(plan)


class PullRequest(ModalScreen):
    control_review = None
    BINDINGS = [("escape", "cancel", "Cancelar")]
    submitting = False

    def __init__(self, plan, item):
        super().__init__()
        self.plan = plan
        self.forge = Forge.parse(plan.url)
        self.unverified = False
        self.direct = bool(self.forge.cli and shutil.which(self.forge.cli))
        self.title_text = "OpenSpec · " + item.title
        self.spec_path = str(item.path.relative_to(plan.branch.tree))

    def compose(self):
        tr, plan = self.app.tr, self.plan
        with Vertical(classes="dialog", id="pr-panel"):
            yield Static("Pull request  /  " + self.forge.host + "/" + self.forge.repo, classes="heading", markup=False)
            yield Static(Text("⑂ " + plan.branch.name + "  →  " + tr("Rama de destino"), self.app.tones["primary"]),
                         id="pr-source")
            yield Input(default_base(plan), id="pr-base", placeholder=tr("Rama de destino"))
            yield Input(self.title_text, id="pr-title", placeholder=tr("Título"))
            yield TextArea(f"{tr('Especificación')} · `{self.spec_path}`", id="pr-body")
            yield Static(tr("Se enviarán los commits de esta rama.") + " " +
                         tr("Archivos pendientes") + f" · {len(plan.files)}", id="pr-summary")
            with VerticalScroll(id="pr-files"):
                yield Static("\n".join(plan.files) or tr("Sin cambios pendientes de commit."), markup=False)
            note = self.forge.cli if self.direct else tr("Completa la solicitud en el formulario web tras subir la rama.")
            yield Static(tr("No se pudo comprobar si ya existe una PR.") if self.unverified else note,
                         id="pr-note", markup=False)
            yield Link("", id="pr-link")
            with Horizontal(classes="row"):
                yield Button(tr("Cancelar  Esc"), id="pr-cancel")
                yield Button(tr("Subir y crear PR" if self.direct else "Subir y ver enlace"), id="pr-submit", classes="cta")

    def on_mount(self):
        self.project = self.app.project
        self.query_one("#pr-link").display = False
        if not self.query_one("#pr-base", Input).value:
            self.find_base()

    @work
    async def find_base(self):
        try:
            target = await asyncio.to_thread(remote_base, self.plan)
        except (git.GitError, OSError):
            return
        field = self.query_one("#pr-base", Input)
        if not field.value and not self.submitting:
            field.value = target

    def action_cancel(self):
        if not self.submitting:
            if self.control_review:
                self.control_review.complete("cancelled")
            self.app.review_cache.pop(self.forge, None)
            self.app.review_due.pop((self.forge, self.plan.branch.name), None)
            self.dismiss()

    def on_button_pressed(self, event):
        event.stop()
        if event.button.id == "pr-cancel":
            self.action_cancel()
            return
        if self.submitting or self.query_one("#pr-panel").has_class("submitted"):
            return
        base = self.query_one("#pr-base", Input).value.strip()
        title = self.query_one("#pr-title", Input).value.strip()
        body = self.query_one(TextArea).text
        if not title or not base:
            self.query_one("#pr-note").update(self.app.tr("Indica el título y la rama de destino."))
            return
        self.submitting = True
        for widget in self.query("Input, TextArea, Button"):
            widget.disabled = True
        self.submit(base, title, body)

    @work
    async def submit(self, base, title, body):
        tr = self.app.tr
        note = self.query_one("#pr-note")
        source = self.plan.branch.name
        try:
            # The web form may have been completed while this dialog was open.
            try:
                existing = await self.app.lookup_review(self.forge, source)
            except git.GitError:
                if not self.unverified:
                    raise
                # Only the manual web form is available after the warning.
                existing = ""
            if existing:
                self.show_result(base, tr("Ya existe una solicitud para esta rama."), existing, confirmed=True)
                return
            if self.control_review and not self.control_review.valid():
                self.control_review.complete("failed")
                self.submitting = False
                self.action_cancel()
                return
            note.update(tr("Subiendo") + "…")
            head = await asyncio.to_thread(push_for_review, self.plan, base)
        except (git.GitError, OSError, ValueError) as exc:
            if self.control_review:
                self.control_review.complete("failed")
            note.update(tr(str(exc)))
            for widget in self.query("Input, TextArea, Button"):
                widget.disabled = False
        else:
            review = ReviewStatus(base)
            url = self.forge.form(source, base, title, body)
            message = tr("Rama subida. Completa la solicitud en el navegador.")
            confirmed = False
            if self.direct:
                note.update(tr("Rama subida") + " · " + self.forge.cli + "…")
                try:
                    status, link_url = await asyncio.to_thread(self.forge.request, source, base, title, body)
                    if status != "Ya existe una solicitud para esta rama.":
                        review = ReviewStatus(base, self.forge.number(link_url), "open")
                    url = link_url
                    message = tr(status)
                    self.app.store.remember_review(self.forge, source, url)
                    confirmed = True
                except git.GitError as exc:
                    message = tr("Rama subida") + ". " + tr(str(exc)) + " " + self.forge.cli + " auth login"
            self.app.published(self.project, self.plan, head, self.forge, review)
            self.show_result(base, message, url, confirmed=confirmed)
        finally:
            self.submitting = False
            self.app.next_probe = self.app.next_status = 0

    def show_result(self, base, message, url, *, confirmed):
        if self.control_review:
            self.control_review.complete("succeeded", {"confirmed": confirmed})
        source = self.plan.branch.name
        if confirmed:
            self.app.render_review(source)
        self.query_one("#pr-panel").add_class("submitted")
        self.query_one("#pr-source").update(Text("⑂ " + source + "  →  " + base, self.app.tones["primary"]))
        self.query_one("#pr-note").update(message)
        link = self.query_one(Link)
        link.url = url
        link.text = url if confirmed else self.app.tr("Abrir formulario web") + " ↗"
        link.display = True
        self.query_one("#pr-submit").display = False
        cancel = self.query_one("#pr-cancel", Button)
        cancel.disabled = False
        cancel.label = self.app.tr("Cerrar") + "  Esc"
        link.focus()
