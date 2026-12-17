"""Review and submit a specification's branch using the host's authenticated CLI."""
import asyncio
from dataclasses import dataclass
import json
import re
import shutil
import subprocess
from urllib.parse import quote, urlencode, urlsplit

from rich.text import Text
from textual import work
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Link, Static, TextArea

from . import repository as git


@dataclass(frozen=True)
class Review:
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

    def parse_review(self, data, source):
        if self.github:
            number = self.number(data["html_url"])
            head, base = data["head"], data["base"]
            if (number != data["number"] or head["ref"] != source
                    or any(side["repo"]["full_name"].lower() != self.repo.lower()
                           for side in (head, base))):
                return None
            target, sha = base["ref"], head["sha"]
            state = "merged" if data.get("merged_at") or data.get("merged") else data["state"]
        else:
            number = self.number(data["web_url"])
            if (number != data["iid"] or data["source_branch"] != source
                    or not data["source_project_id"] or data["source_project_id"] != data["target_project_id"]):
                return None
            target, sha = data["target_branch"], data["sha"]
            state = "open" if data["state"] == "opened" else data["state"]
        if (state not in ("open", "closed", "merged") or not isinstance(target, str)
                or not target or target == source or not isinstance(sha, str)):
            return None
        return Review(target, number, state, sha)

    def lookup(self, source, known=Review()):
        """GET only. None means unverified, an empty Review means no matching PR."""
        if not self.cli or not shutil.which(self.cli):
            return None
        try:
            if known.number:
                review = self.parse_review(self.api(f"{self.endpoint}/{known.number}"), source)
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
            candidates = [self.parse_review(row, source) for row in rows]
            if any(r is None for r in candidates):
                return None
            if known.base:
                candidates = [r for r in candidates if r.base == known.base]
            opened = [r for r in candidates if r.state == "open"]
            choices = opened or candidates
            if not choices:
                return Review()
            return choices[0] if len(choices) == 1 else None
        except (git.GitError, KeyError, TypeError, AttributeError, ValueError):
            return None

    def request(self, source, base, title, body):
        if self.github:
            url_key = "html_url"
            filters = dict(state="open", head=self.repo.split("/")[0] + ":" + source, base=base)
            payload = dict(head=source, base=base, title=title, body=body)
        else:
            url_key = "web_url"
            filters = dict(state="opened", source_branch=source, target_branch=base)
            payload = dict(source_branch=source, target_branch=base, title=title, description=body)
        opened = self.api(self.endpoint + "?" + urlencode(filters))
        if not isinstance(opened, list):
            raise git.GitError("Respuesta inesperada del proveedor.")
        result = opened[0] if opened else self.api(self.endpoint, payload)
        url = result.get(url_key) if isinstance(result, dict) else None
        try:
            review = self.parse_review(result, source)
        except (KeyError, TypeError, AttributeError):
            review = None
        if not review or review.base != base or review.state != "open" or len(opened) > 1:
            raise git.GitError("Respuesta inesperada del proveedor.")
        return ("Ya existe una solicitud abierta." if opened else "Solicitud creada."), url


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
    BINDINGS = [("escape", "cancel", "Cancelar")]
    submitting = False

    def __init__(self, plan, item):
        super().__init__()
        self.plan = plan
        self.forge = Forge.parse(plan.url)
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
            yield Static(self.forge.cli if self.direct else tr("Completa la solicitud en el formulario web tras subir la rama."),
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
        note.update(tr("Subiendo") + "…")
        try:
            head = await asyncio.to_thread(push_for_review, self.plan, base)
        except (git.GitError, OSError, ValueError) as exc:
            note.update(tr(str(exc)))
            for widget in self.query("Input, TextArea, Button"):
                widget.disabled = False
        else:
            source = self.plan.branch.name
            review = Review(base)
            url = self.forge.form(source, base, title, body)
            message = tr("Rama subida. Completa la solicitud en el navegador.")
            if self.direct:
                note.update(tr("Rama subida") + " · " + self.forge.cli + "…")
                try:
                    status, link_url = await asyncio.to_thread(self.forge.request, source, base, title, body)
                    review = Review(base, self.forge.number(link_url), "open")
                    url = link_url
                    message = tr(status)
                except git.GitError as exc:
                    message = tr("Rama subida") + ". " + tr(str(exc)) + " " + self.forge.cli + " auth login"
            self.app.published(self.project, self.plan, head, self.forge, review)
            self.query_one("#pr-panel").add_class("submitted")
            self.query_one("#pr-source").update(Text("⑂ " + source + "  →  " + base, self.app.tones["primary"]))
            note.update(message)
            link = self.query_one(Link)
            link.url = url
            link.text = url if "?" not in url else tr("Abrir formulario web") + " ↗"
            link.display = True
            self.query_one("#pr-submit").display = False
            cancel = self.query_one("#pr-cancel", Button)
            cancel.disabled = False
            cancel.label = tr("Cerrar") + "  Esc"
            link.focus()
        finally:
            self.submitting = False
            self.app.next_probe = self.app.next_status = 0
