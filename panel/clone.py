"""Clone into a new local directory using the user's Git credential helpers."""
import asyncio
import os
from pathlib import Path
import re
import signal
import subprocess
from urllib.parse import unquote, urlsplit

from textual import work
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Static

from .attachments import read_clipboard
from .repository import GitError, git_env


def repo_name(url):
    invalid = GitError("Introduce una URL Git válida por HTTPS, SSH o git.")
    if not url or url.startswith("-") or any(ord(char) < 32 for char in url):
        raise invalid
    if "://" in url:
        try:
            parts = urlsplit(url)
            if parts.scheme not in {"https", "http", "ssh", "git", "file", "git+ssh", "ssh+git"}:
                raise invalid
            if (not parts.hostname and parts.scheme != "file") or parts.query or parts.fragment:
                raise invalid
            if parts.password is not None:
                raise GitError("Configura las credenciales fuera de la URL.")
            path = unquote(parts.path)
        except ValueError:
            raise invalid from None
    else:
        match = re.fullmatch(r"(?:[^/@:\s]+@)?(?:\[[0-9a-fA-F:]+\]|[\w.-]+):([^:].*)", url)
        if not match:
            raise invalid
        path = match[1]
    name = path.rstrip("/").split("/")[-1].removesuffix(".git")
    if name in {"", ".", "..", ".git"} or any(ord(char) < 32 for char in name):
        raise invalid
    return name


async def clone_repo(url, parent):
    dest = parent / repo_name(url)
    if not parent.is_dir():
        raise GitError("Selecciona una carpeta existente.")
    try:
        dest.mkdir()
    except FileExistsError:
        raise GitError("El destino ya existe. Elige otra carpeta o abre la copia local.") from None
    env = git_env()
    env.setdefault("GIT_ALLOW_PROTOCOL", "https:http:ssh:git:file:git+ssh:ssh+git")
    try:
        proc = await asyncio.create_subprocess_exec(
            "git", "clone", "--", url, str(dest), env=env, cwd=parent, start_new_session=True,
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        try:
            code = await proc.wait()
        except asyncio.CancelledError:
            if proc.returncode is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                await proc.wait()
            raise
        if code:
            raise GitError("No se pudo clonar. Comprueba la URL, la conexión y tus credenciales de Git.")
    except (OSError, GitError, asyncio.CancelledError):
        # Never recursively remove a destination, even if a checkout was partial.
        try:
            dest.rmdir()
        except OSError:
            pass
        raise
    return dest


class Clone(ModalScreen[Path]):
    BINDINGS = [
        ("escape", "cancel", "Cancelar"),
        Binding("ctrl+v,ctrl+shift+v,shift+insert", "clipboard", "Pegar", priority=True),
    ]
    worker = None

    def __init__(self, parent):
        super().__init__()
        self.parent_dir = parent

    def compose(self):
        tr = self.app.tr
        with Vertical(classes="dialog", id="clone-panel"):
            yield Static(tr("Clonar repositorio"), classes="heading")
            yield Static(tr("Pega la URL con Ctrl+V y pulsa Intro para clonar."), classes="muted")
            with Horizontal(id="clone-address"):
                yield Input(id="repo-url", placeholder="https://… / git@…")
                yield Button(tr("Pegar"), id="paste-url", classes="secondary", tooltip="Ctrl+V")
            yield Static(tr("Guardar en"))
            yield Input(value=str(self.parent_dir), id="repo-parent")
            yield Static("", id="clone-note", markup=False)
            with Horizontal(classes="row"):
                yield Button(tr("Cancelar"), id="cancel")
                yield Button(tr("Clonar y abrir"), id="clone-go", classes="cta")

    def values(self):
        url = self.query_one("#repo-url", Input).value.strip()
        parent = self.query_one("#repo-parent", Input).value.strip()
        if not parent:
            raise GitError("Selecciona una carpeta existente.")
        return url, (self.parent_dir / Path(parent).expanduser()).resolve()

    def on_input_changed(self):
        if self.worker or not self.is_mounted:
            return
        try:
            url, parent = self.values()
            message = "→ " + str(parent / repo_name(url))
        except (OSError, RuntimeError, ValueError):
            message = ""
        self.query_one("#clone-note").update(message)

    def action_cancel(self):
        if self.worker:
            self.worker.cancel()
        self.dismiss()

    def on_input_submitted(self):
        self.submit()

    async def action_clipboard(self, *, url_only=False):
        if self.worker:
            return
        field = self.query_one("#repo-url", Input)
        if not url_only and self.focused is self.query_one("#repo-parent"):
            field = self.focused
        try:
            text, _ = await asyncio.to_thread(read_clipboard, text_only=True)
        except (OSError, ValueError, subprocess.SubprocessError):
            text = ""
        if self.worker or not self.is_mounted:
            return
        lines = (text or self.app.clipboard).strip().splitlines()
        if not lines:
            self.notify(self.app.tr("No se pudo pegar. Para texto prueba Ctrl+Mayús+V."), severity="warning")
            return
        start, end = (0, len(field.value)) if url_only else field.selection
        field.replace(lines[0].strip(), start, end)
        field.focus()

    async def on_button_pressed(self, event):
        event.stop()
        if event.button.id == "paste-url":
            await self.action_clipboard(url_only=True)
        elif event.button.id == "clone-go":
            self.submit()
        else:
            self.action_cancel()

    def submit(self):
        if self.worker:
            return
        self.query_one("#clone-note").update(self.app.tr("Clonando…"))
        for widget in self.query("Input, #paste-url, #clone-go"):
            widget.disabled = True
        self.worker = self.run_clone()

    @work
    async def run_clone(self):
        try:
            result = await clone_repo(*self.values())
        except (RuntimeError, ValueError, OSError) as exc:
            self.query_one("#clone-note").update(self.app.tr(str(exc)))
            for widget in self.query("Input, #paste-url, #clone-go"):
                widget.disabled = False
            self.query_one("#repo-url").focus()
            self.worker = None
        else:
            self.dismiss(result)
