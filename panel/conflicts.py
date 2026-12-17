"""On-demand merge preview of the published revisions, outside the user's index."""
import asyncio
from dataclasses import dataclass
import json
import os
import re
import subprocess

from rich.text import Text
from textual import work
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from . import repository as git
from .pulls import Forge


@dataclass(frozen=True)
class Comparison:
    url: str
    source: str
    target: str
    head: str
    base: str
    files: tuple[str, ...]
    confirmed: bool

    def context(self, remote):
        return json.dumps(dict(pr=self.url, remote=remote, source=self.source, target=self.target,
                               head=self.head, base=self.base, files=self.files[:50],
                               confirmed=self.confirmed), ensure_ascii=False)


def merge_preview(tree, destination, source, target):
    refs = [f"refs/heads/{name}" for name in (source, target)]
    if source == target or any(git.git(tree, "check-ref-format", "--normalize", ref, optional=True) != ref
                               for ref in refs):
        raise git.GitError("La solicitud ha cambiado. Vuelve a comprobarla.")
    lines = git.git(tree, "ls-remote", "--heads", "--", destination, *refs, timeout=15)
    tips = {ref: oid for oid, ref in (line.split("\t") for line in lines.splitlines())}
    if not all(re.fullmatch(r"[a-f0-9]{40,64}", tips.get(ref, "")) for ref in refs):
        raise git.GitError("Falta la rama de origen o de destino en el remoto.")
    missing = [ref for ref in refs if not git.git(tree, "--no-lazy-fetch", "cat-file", "-t",
                                                 tips[ref], optional=True)]
    if missing:
        git.git(tree, "fetch", "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules",
                "--refmap=", "--", destination, *missing, timeout=45)
    head, base = (tips[ref] for ref in refs)
    # Exit 1 specifically means conflicts. Never interpret a Git failure as a clean merge.
    result = subprocess.run(["git", "-C", tree, "--no-lazy-fetch", "merge-tree", "--write-tree",
                             "--name-only", "--no-messages", "-z", base, head],
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=30, env=git.git_env())
    paths = tuple(os.fsdecode(path) for path in result.stdout.split(b"\0")[1:] if path)
    if result.returncode not in (0, 1) or (result.returncode == 1 and not paths):
        raise git.GitError("Git no pudo simular la fusión. Comprueba el historial y la versión de Git.")
    return head, base, paths


def check(branch, remote, forge, url, known):
    branch.check()
    destination = git.destination(branch.tree, remote)
    if Forge.parse(destination) != forge:
        raise git.GitError("La solicitud ha cambiado. Vuelve a comprobarla.")
    try:
        review = forge.detail(url.rsplit("/", 1)[-1], branch.name)
    except git.GitError:
        # A rate limit or unavailable API must not prevent a direct Git comparison.
        review = None
    if review and (review.state != "open" or review.url != url or not review.target):
        raise git.GitError("La solicitud ha cambiado. Vuelve a comprobarla.")
    target = review.target if review else (known.target if known and known.target else "main")
    head, base, files = merge_preview(branch.tree, destination, branch.name, target)
    if review and review.head and review.head != head:
        raise git.GitError("La solicitud ha cambiado. Vuelve a comprobarla.")
    return Comparison(url, branch.name, target, head, base, files, review is not None)


class ConflictDialog(ModalScreen[Comparison]):
    BINDINGS = [("escape", "cancel", "Cancelar")]

    def __init__(self, branch, remote, forge, url, known):
        super().__init__()
        self.branch, self.remote, self.forge = branch, remote, forge
        self.url, self.known = url, known
        self.result_check = None

    def compose(self):
        tr = self.app.tr
        with Vertical(classes="dialog", id="conflict-panel"):
            yield Static(tr("Comprobar conflictos") + " · PR #" + self.url.rsplit("/", 1)[-1],
                         classes="heading", markup=False)
            yield Static(self.branch.name, id="comparison-refs", classes="muted", markup=False)
            yield Static(tr("Comprobando las ramas publicadas…"), id="comparison-status", markup=False)
            with VerticalScroll(id="comparison-paths"):
                yield Static("", id="comparison-files", markup=False)
            yield Static("", id="comparison-note", markup=False)
            with Horizontal(classes="row"):
                yield Button(tr("Cerrar") + "  Esc", id="comparison-close")
                yield Button(tr("Abrir con") + " " + self.app.tool_name("resolve"), id="comparison-agent", classes="cta")

    def on_mount(self):
        self.query_one("#comparison-agent").display = False
        self.query_one("#comparison-close").focus()
        self.comparison_worker = self.compare()

    @work
    async def compare(self):
        tr = self.app.tr
        status = self.query_one("#comparison-status")
        try:
            result = await asyncio.to_thread(check, self.branch, self.remote, self.forge, self.url, self.known)
        except (git.GitError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
            status.update(Text(tr("No se pudo comprobar.") + " " + tr(str(exc)), self.app.tones["warning"]))
            self.app.review_cache.pop(self.forge, None)
            self.app.next_probe = 0
            return
        self.result_check = result
        self.query_one("#comparison-refs").update(f"{result.source} → {result.target}")
        if result.files:
            status.update(Text("⚠ " + tr("Conflictos") + f" · {len(result.files)}", "bold " + self.app.tones["error"]))
            self.query_one("#comparison-files").update("\n".join(result.files))
            self.query_one("#comparison-agent").display = True
        else:
            status.update(Text("✓ " + tr("Sin conflictos"), self.app.tones["finished"]))
        note = tr("La comprobación no modifica tus archivos.")
        if not result.confirmed:
            note = tr("Destino de la PR sin confirmar. Comparación de Git contra") + " " + result.target + "."
        self.query_one("#comparison-note").update(note)
        self.app.comparisons[result.source] = result

    def action_cancel(self):
        self.dismiss()

    def on_button_pressed(self, event):
        event.stop()
        if event.button.id == "comparison-agent" and self.result_check and self.result_check.files:
            self.dismiss(self.result_check)
        else:
            self.action_cancel()
