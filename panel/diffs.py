"""Read-only branch and working-copy comparisons."""
from dataclasses import dataclass
from difflib import unified_diff
from pathlib import Path
import os

from rich.text import Text
from textual.screen import ModalScreen
from textual.containers import Vertical, Horizontal, ScrollableContainer
from textual.widgets import OptionList, Button, Static

from .repository import git, root, GitError, private_file, stamp


@dataclass
class Comparison:
    tree: Path
    base: str
    files: list
    project: Path

    @classmethod
    def load(cls, project, branch, pending=False):
        if branch:
            branch.check()
        tree = branch.tree if branch else root(project)
        if not tree:
            raise GitError("Este proyecto aún no tiene repositorio Git.")
        head = git(tree, "rev-parse", "--verify", "HEAD", optional=True)
        base = head
        if branch and not pending:
            base = branch.base
            if not base:
                log = git(tree, "reflog", "show", "--format=%H", branch.name, optional=True)
                base = log.splitlines()[-1] if log else head
        changes = {}
        if base:
            records = git(tree, "--no-lazy-fetch", "diff", "--no-ext-diff", "--no-textconv",
                          "--no-renames", "--name-status", "-z", base, "--").split("\0")
            for kind, path in zip(records[::2], records[1::2]):
                changes[path] = kind
        # Tracked paths are already covered by diff, even when a pending edit
        # undoes a change in a commit. Add only genuinely untracked files.
        extra = git(tree, "ls-files", "-z", "--others", "--exclude-standard",
                    *([] if base else ["--cached"])).split("\0")
        seed = dict(branch.seed) if branch else {}
        for path in extra:
            if path and (path not in seed or stamp(tree / path) != seed[path]):
                changes.setdefault(path, "A")
        files = [(path, kind) for path, kind in sorted(changes.items())
                 if not private_file(Path(path)) and (not branch or path not in branch.generated)]
        return cls(tree, base, files, project)

    def patch(self, index):
        path, kind = self.files[index]
        new = self.tree / path
        if new.is_symlink() or not new.resolve().is_relative_to(self.tree):
            return "↗ " + path
        if self.base and kind != "A":
            size = git(self.tree, "--no-lazy-fetch", "cat-file", "-s", f"{self.base}:{path}", optional=True)
            if size.isdigit() and int(size) > 2_000_000:
                return "⚠ > 2 MB"
        if new.is_file() and new.stat().st_size > 2_000_000:
            return "⚠ > 2 MB"
        if self.base:
            result = git(self.tree, "--no-lazy-fetch", "diff", "--no-color", "--no-ext-diff",
                         "--no-textconv", "--no-renames", self.base, "--", path)
            if result:
                return result.encode(errors="replace").decode()
        if kind == "A" and new.is_file():
            data = new.read_bytes()
            if b"\0" in data[:8192]:
                return "Binary · " + path
            lines = data.decode(errors="replace").splitlines()
            return "\n".join(unified_diff([], lines, "/dev/null", "b/" + path, lineterm="")) or "∅"
        return "—"


class DiffViewer(ModalScreen):
    BINDINGS = [("escape", "dismiss", "Cerrar")]

    def __init__(self, project, branch, title):
        super().__init__()
        self.project = project
        self.branch = branch
        self.spec_name = title
        self.pending = False
        self.comparison = None

    def compose(self):
        tr = self.app.tr
        with Vertical(classes="dialog", id="diff-panel"):
            with Horizontal(id="diff-title"):
                yield Static(Text("±  " + tr("Diferencias") + "   /   " + self.spec_name), classes="heading")
                yield Button(tr("Cerrar") + "  Esc", id="dismiss-diff")
            with Horizontal(id="diff-bar"):
                with Horizontal(id="diff-choices", classes="view-tabs"):
                    yield Button(tr("Rama completa"), id="since-base", disabled=not self.branch)
                    yield Button(tr("Sin commit"), id="since-head")
                yield Button("↻", id="reload-diff")
            yield Static("", id="diff-info", markup=False)
            with Horizontal(id="patch-columns"):
                yield OptionList(id="patch-files")
                with ScrollableContainer(id="patch-scroll"):
                    yield Static("", id="patch", markup=False)

    def on_mount(self):
        self.pending = not self.branch
        self.reload()

    def reload(self):
        tr = self.app.tr
        options = self.query_one(OptionList)
        self.comparison = None
        options.clear_options()
        self.query_one("#patch").update("")
        self.query_one("#since-base").set_class(not self.pending, "selected")
        self.query_one("#since-head").set_class(self.pending, "selected")
        try:
            self.comparison = Comparison.load(self.project, self.branch, self.pending)
        except (GitError, OSError) as exc:
            self.query_one("#diff-info").update(tr(str(exc)))
            return
        c = self.comparison
        colors = self.app.tones
        styles = {"A": "success", "D": "error", "M": "warning"}
        label = self.branch.name if self.branch else tr("Proyecto entero")
        info = f"{label}  ·  {c.base[:9] or '∅'} → {tr('Copia de trabajo')}  ·  {len(c.files)} {tr('archivos')}"
        self.query_one("#diff-info").update(info)
        options.add_options([Text.assemble((kind+"  ", colors[styles.get(kind, "primary")]), path)
                             for path,kind in c.files])
        if c.files:
            options.highlighted = 0
            self.show_file(0)
        else:
            self.query_one("#patch").update(tr("Sin diferencias en esta comparación."))
        options.focus()

    def show_file(self, index):
        if self.comparison is None or index >= len(self.comparison.files):
            return
        colors = self.app.tones
        try:
            patch = self.comparison.patch(index)
        except (GitError, OSError) as exc:
            patch = str(exc)
        result = Text(no_wrap=True, overflow="ignore")
        for n, line in enumerate(patch.expandtabs(4).splitlines()):
            if n >= 6000:
                result.append("… " + self.app.tr("Vista limitada a 6000 líneas."), colors["warning"])
                break
            if line.startswith(("diff ", "index ", "--- ", "+++ ")):
                style = colors["muted"]
            elif line.startswith("@@"):
                style = "bold " + colors["secondary"]
            else:
                style = {"+": colors["success"], "-": colors["error"]}.get(line[:1], "")
            result.append(line + "\n", style)
        self.query_one("#patch").update(result)
        self.query_one("#patch-scroll").scroll_home(animate=False)

    def on_option_list_option_selected(self, event):
        event.stop()
        self.show_file(event.option_index)

    def on_button_pressed(self, event):
        event.stop()
        if event.button.id == "dismiss-diff":
            self.dismiss()
            return
        if event.button.id != "reload-diff":
            self.pending = event.button.id == "since-head"
        self.reload()
