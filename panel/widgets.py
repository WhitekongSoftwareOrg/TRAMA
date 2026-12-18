import asyncio
from pathlib import Path
import subprocess

from rich.ansi import AnsiDecoder
from rich.markdown import Markdown
from rich.text import Text
from rich.cells import cell_len
from textual import events
from textual.app import ComposeResult
from textual.binding import Binding
from textual.geometry import Region
from textual.screen import ModalScreen
from textual.containers import Vertical, Horizontal, VerticalScroll
from textual.widgets import Static, Button, Input, OptionList, Select, TextArea
from textual.message import Message
from textual.keys import key_to_character

from .attachments import Attachment, read_clipboard
from .specs import DocumentConflict

def short(path):
    try:
        return "~/" + str(path.relative_to(Path.home()))
    except ValueError:
        return str(path)


class Folder(ModalScreen[Path]):
    BINDINGS = [("escape", "cancel", "Cancelar"), ("ctrl+enter", "choose", "Seleccionar")]

    def __init__(self, path, *, files=False):
        super().__init__()
        self.path = path
        self.hidden_dirs = False
        self.files = files

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog"):
            yield Static(self.app.tr("Adjuntar archivo" if self.files else "Añadir proyecto"), classes="heading")
            yield Static(self.app.tr("Elige un archivo o escribe su ruta y pulsa Intro." if self.files else "Abre una carpeta o escribe su ruta y pulsa Intro."), classes="muted")
            yield Input(str(self.path), placeholder=self.app.tr("Ruta de la carpeta"), id="path")
            yield OptionList(id="dirs")
            with Horizontal(classes="row"):
                yield Button(self.app.tr("Ocultas"), id="hidden")
                yield Button(self.app.tr("Cancelar"), id="cancel")
                yield Button(self.app.tr("Adjuntar" if self.files else "Usar esta carpeta"), id="choose", classes="cta")

    def on_mount(self):
        self.refresh_dirs()
        self.query_one(OptionList).focus()

    def refresh_dirs(self):
        options = self.query_one(OptionList)
        try:
            self.paths = [self.path.parent] + sorted(
                (p for p in self.path.iterdir() if (p.is_dir() or self.files and p.is_file()) and
                 (self.hidden_dirs or not p.name.startswith("."))), key=lambda p: (not p.is_dir(), p.name.casefold()))
        except OSError as exc:
            self.paths = [self.path.parent]
            self.notify(str(exc), severity="error")
        self.query_one(Input).value = str(self.path)
        options.clear_options().add_options([Text("↑  ..", self.app.tones["muted"])] +
                                            [Text(("▸  " if p.is_dir() else "   ") + p.name) for p in self.paths[1:]])
        options.highlighted = 0

    def entered(self):
        try:
            value = self.query_one(Input).value.strip()
            path = (self.path / Path(value).expanduser()).resolve(strict=True)
            if value and (path.is_dir() or self.files and path.is_file()):
                return path
        except (ValueError, RuntimeError, OSError):
            pass
        self.notify(self.app.tr("Selecciona una carpeta existente."), severity="warning")

    def on_input_submitted(self):
        if path := self.entered():
            if self.files and path.is_file():
                self.dismiss(path)
                return
            self.path = path
            self.refresh_dirs()
            self.query_one(OptionList).focus()

    def on_option_list_option_selected(self, event):
        event.stop()
        path = self.paths[event.option_index]
        if self.files and path.is_file():
            self.dismiss(path)
            return
        self.path = path
        self.refresh_dirs()

    def action_choose(self):
        if path := self.entered():
            if self.files and path.is_dir():
                self.on_input_submitted()
            else:
                self.dismiss(path)

    def action_cancel(self):
        self.dismiss()

    def on_button_pressed(self, event):
        event.stop()
        match event.button.id:
            case "choose":
                self.action_choose()
            case "cancel":
                self.dismiss()
            case "hidden":
                self.hidden_dirs = not self.hidden_dirs
                self.refresh_dirs()


class FreeSessionFolder(ModalScreen[tuple[Path, str]]):
    AUTO_FOCUS = "#free-destination"
    BINDINGS = [Binding("escape", "cancel", "Cancelar", priority=True)]

    def __init__(self, project: Path | None, installation: Path, choices, selected: str):
        super().__init__()
        self.project = project
        self.installation = installation
        self.choices = choices
        self.selected = selected

    def compose(self) -> ComposeResult:
        tr = self.app.tr
        with Vertical(classes="dialog", id="free-folder"):
            yield Static(tr("Sesión libre"), classes="heading")
            yield Static(tr("Agente"), id="free-label")
            yield Select(self.choices, value=self.selected, allow_blank=False, compact=True, id="free-tool")
            installation = Text.assemble((tr("Carpeta de Trama"), "bold"), "\n", str(self.installation))
            if self.project is not None:
                project = Text.assemble((tr("Proyecto actual"), "bold"), "\n", str(self.project))
                yield OptionList(project, installation, id="free-destination")
            else:
                yield Static(installation, id="free-path")
                yield Button(tr("Abrir"), id="free-destination", classes="cta")
            yield Static(tr("Tab para cambiar de control · Intro para abrir · Esc para cancelar"), classes="muted")

    def on_option_list_option_selected(self, event):
        event.stop()
        folder = self.installation if event.option_index else self.project
        self.dismiss((folder, self.query_one(Select).value))

    def on_button_pressed(self, event):
        event.stop()
        self.dismiss((self.installation, self.query_one(Select).value))

    def action_cancel(self):
        self.dismiss()


class IssueButton(Button):
    FOCUS_ON_CLICK = False


class NewSpec(ModalScreen[tuple]):
    BINDINGS = [
        Binding("escape", "cancel", "Cancelar", priority=True),
        Binding("ctrl+enter,ctrl+s", "submit", "Enviar", priority=True),
        Binding("ctrl+v", "clipboard", "Pegar", priority=True),
        Binding("ctrl+o", "attach", "Adjuntar", priority=True),
    ]

    def __init__(self, draft="", attachments=(), *, issue_project=None):
        super().__init__()
        self.draft = draft
        self.attachments = list(attachments)
        self.issue_project = issue_project
        self.submitted = False

    def compose(self):
        tr = self.app.tr
        with Vertical(classes="dialog", id="new-spec"):
            if self.issue_project:
                yield Static(tr("Resolver incidencia"), classes="heading")
                yield Static(f"{self.app.tool_name('issue')} · {self.issue_project}", markup=False, id="issue-target")
                yield Static(tr("Describe el fallo. El agente propondrá una solución y esperará instrucciones."), classes="muted")
                example = "Por ejemplo, al guardar se cierra la ventana…"
            else:
                yield Static(tr("Nueva especificación"), classes="heading")
                yield Static(tr("Describe tu objetivo. El agente solo preparará la especificación."), classes="muted")
                example = "Por ejemplo, exportar las tareas pendientes a CSV…"
            yield TextArea(self.draft, id="description", highlight_cursor_line=False,
                           placeholder=tr(example))
            yield OptionList(id="attachments")
            yield Static(tr("Ctrl+V pegar · Ctrl+O adjuntar · Ctrl+S enviar"), id="editor-hint")
            with Horizontal(classes="row"):
                yield Button(tr("Pegar"), id="paste-input")
                yield Button("+ " + tr("Adjuntar"), id="attach")
                yield Button(tr("Cancelar"), id="cancel")
                yield Button(tr("Enviar a") + " " + self.app.tool_name("issue" if self.issue_project else "create"), id="submit", classes="cta")

    def on_mount(self):
        editor = self.query_one(TextArea)
        editor.focus()
        editor.move_cursor(editor.document.end)
        self.render_files()

    def on_resize(self, event):
        dialog = self.query_one("#new-spec")
        small = event.size.width < 102
        dialog.set_class(small, "small")
        # A wrapped project path shares space with two rows of buttons.
        dialog.set_class(event.size.height < (26 if small and self.issue_project else 24), "short")

    def render_files(self):
        items = self.query_one(OptionList)
        items.tooltip = self.app.tr("Pulsa para quitar el archivo")
        items.display = bool(self.attachments)
        items.styles.height = min(3, len(self.attachments))
        items.clear_options().add_options([Text("×  " + f.name) for f in self.attachments])
        if self.attachments:
            items.highlighted = len(self.attachments) - 1
        self.update_submit()

    def on_option_list_option_selected(self, event):
        event.stop()
        self.attachments.pop(event.option_index)
        self.render_files()
        self.query_one(TextArea).focus()

    def action_attach(self):
        def selected(path):
            if path:
                self.attachments.append(Attachment(path.name, path))
                self.render_files()
            self.query_one(TextArea).focus()
        self.app.push_screen(Folder(self.issue_project or self.app.project, files=True), selected)

    async def action_clipboard(self):
        try:
            text, files = await asyncio.to_thread(read_clipboard)
        except (OSError, ValueError, subprocess.SubprocessError):
            text, files = "", []
        editor = self.query_one(TextArea)
        if files:
            self.attachments.extend(files)
            self.render_files()
        elif text or self.app.clipboard:
            editor.replace(text or self.app.clipboard, *sorted(editor.selection), maintain_selection_offset=False)
        else:
            self.notify(self.app.tr("No se pudo pegar. Para texto prueba Ctrl+Mayús+V."), severity="warning")
        editor.focus()

    def update_submit(self):
        self.query_one("#submit", Button).disabled = not (self.attachments or self.query_one(TextArea).text.strip())

    def on_text_area_changed(self, event):
        self.update_submit()

    def action_submit(self):
        text = self.query_one(TextArea).text
        if not self.submitted and (text.strip() or self.attachments):
            self.submitted = True
            self.dismiss((text, tuple(self.attachments)))

    def action_cancel(self):
        self.dismiss()

    async def on_button_pressed(self, event):
        event.stop()
        match event.button.id:
            case "submit":
                self.action_submit()
            case "attach":
                self.action_attach()
            case "paste-input":
                await self.action_clipboard()
            case "cancel":
                self.action_cancel()


class DeleteSpec(ModalScreen[bool]):
    BINDINGS = [("escape", "cancel", "Cancelar")]

    def __init__(self, request):
        super().__init__()
        self.request = request

    def compose(self):
        tr = self.app.tr
        item = self.request.item
        change = item.kind == "changes"
        title = tr("Borrar cambio activo" if change else "Borrar especificación vigente")
        warning = tr("Se eliminará toda la carpeta, incluidos los archivos sin seguimiento." if change
                     else "Solo se eliminará este archivo spec.md. Se conservarán las capacidades hijas.")
        if item.kind == "draft":
            title = tr("Borrar borrador")
            warning = tr("Se quitará el borrador de Trama. Se conservarán la rama Git, la copia de trabajo y sus archivos.")
        with Vertical(classes="dialog", id="delete-dialog"):
            with VerticalScroll():
                yield Static(f"{title} · {item.name}", markup=False, classes="heading")
                yield Static(f"{tr('Copia de trabajo')}\n{self.request.root}\n\n"
                             f"{tr('Destino')}\n{self.request.target}\n\n"
                             f"{warning} {tr('Trama no puede deshacer esta acción.')}", markup=False,
                             id="delete-message")
            with Horizontal(classes="row"):
                yield Button(tr("Cancelar"), id="cancel")
                yield Button(tr("Borrar"), id="confirm-delete", variant="error")

    def on_mount(self):
        self.query_one("#cancel").focus()

    def action_cancel(self):
        self.dismiss(False)

    def on_button_pressed(self, event):
        event.stop()
        self.dismiss(event.button.id == "confirm-delete")


class MarkdownEditor(ModalScreen):
    BINDINGS = [
        Binding("escape,ctrl+w,ctrl+q,f10", "cancel", "Cancelar", priority=True),
        Binding("ctrl+s", "save", "Guardar", priority=True),
    ]

    def __init__(self, document, current):
        super().__init__()
        self.document = document
        self.current = current

    def compose(self):
        tr = self.app.tr
        with Vertical(classes="dialog", id="markdown-editor"):
            yield Static(tr("Editar especificación vigente" if self.current else "Editar Markdown"),
                         classes="heading")
            yield Static(str(self.document.path.relative_to(self.document.root)), markup=False, id="markdown-path")
            yield TextArea(self.document.text, id="markdown-source", highlight_cursor_line=False)
            yield Static(tr("Ctrl+S guardar · Esc cancelar"), id="markdown-status")
            with Horizontal(classes="row", id="markdown-actions"):
                yield Button(tr("Cancelar"), id="cancel")
                yield Button(tr("Guardar"), id="save", classes="cta")
            with Horizontal(classes="row", id="markdown-confirm"):
                yield Button(tr("Seguir editando"), id="continue")
                yield Button(tr("Descartar cambios"), id="discard")

    def on_mount(self):
        self.query_one(TextArea).focus()

    def action_save(self):
        if self.has_class("confirming"):
            return
        self.app.poll()
        item = self.app.current
        try:
            root = self.app.document_root(item) if item else None
            self.document.save(item, root, self.query_one(TextArea).text)
        except (DocumentConflict, UnicodeError):
            message = "El archivo ha cambiado. Copia tu borrador antes de descartarlo."
        except FileNotFoundError:
            message = "El archivo ya no existe."
        except PermissionError:
            message = "No se puede escribir en esta ruta. Comprueba los permisos."
        except OSError:
            message = "Error al escribir el archivo. Comprueba el espacio disponible."
        else:
            self.dismiss()
            return
        self.query_one("#markdown-status", Static).update(self.app.tr(message))
        self.query_one(TextArea).focus()

    def action_cancel(self):
        editor = self.query_one(TextArea)
        if self.has_class("confirming"):
            self.remove_class("confirming")
            editor.read_only = False
            editor.focus()
        elif editor.text == self.document.text:
            self.dismiss()
        else:
            editor.read_only = True
            self.add_class("confirming")
            self.call_after_refresh(self.query_one("#continue").focus)

    def on_button_pressed(self, event):
        event.stop()
        if event.button.id == "save":
            self.action_save()
        elif event.button.id == "discard":
            self.dismiss()
        else:
            self.action_cancel()
class MapScroll(VerticalScroll):
    def on_resize(self):
        self.query_one(Map).resize_grid()

    def on_mouse_scroll_down(self, event):
        # Keep wheel events inside a scrollable map, even at either end.
        if self.max_scroll_y:
            event.stop()

    def on_mouse_scroll_up(self, event):
        if self.max_scroll_y:
            event.stop()


class Map(Static):
    class Selected(Message):
        def __init__(self, key):
            super().__init__()
            self.key = key

    columns = 12
    states = ()
    keys = ()
    selected = None

    def grid_columns(self):
        viewport = self.parent
        width = viewport.content_size.width
        if not width:
            return self.columns
        # Test the full width first so a wider panel can lose its scrollbar.
        if len(self.states) > (width // 2) * viewport.styles.max_height.value:
            width -= viewport.styles.scrollbar_size_vertical
        return max(1, width // 2)

    def resize_grid(self):
        if self.columns != self.grid_columns():
            self.draw(self.keys, self.states, self.selected)
            self.call_after_refresh(self.reveal_selection)

    def reveal_selection(self):
        if self.selected is not None:
            row = self.selected // self.columns
            self.parent.scroll_to_region(Region(0, row, 1, 1), animate=False)

    def draw(self, keys, states, selected):
        self.keys, self.states, self.selected = keys, states, selected
        self.columns = self.grid_columns()
        grid = Text(no_wrap=True, overflow="crop")
        for i, state in enumerate(states):
            if i:
                grid.append(" " if i % self.columns else "\n")
            grid.append("▣" if i == selected else "■", self.app.state_colors[state])
        self.update(grid if states else Text(" ".join("·" * self.columns), self.app.tones["muted"]))

    def on_click(self, event):
        # Textual gives coordinates relative to the full, scrolled child.
        x, y = event.offset
        index = y * self.columns + x // 2
        if 0 <= x < self.columns * 2 and 0 <= index < len(self.states):
            self.post_message(self.Selected(self.keys[index]))


KEYS = {"enter": "Enter", "escape": "Escape", "backspace": "BSpace", "delete": "DC",
        "tab": "Tab", "shift+tab": "BTab", "up": "Up", "down": "Down", "left": "Left",
        "right": "Right", "home": "Home", "end": "End", "pageup": "PPage", "pagedown": "NPage",
        "insert": "IC", "shift+enter": "C-j"}


def terminal_key(key):
    if key in KEYS:
        return KEYS[key]
    parts = key.split("+")
    # tmux types unknown key names literally. Standalone modifiers from
    # the extended keyboard protocol must never become prompt text.
    base = parts[-1]
    name = KEYS.get(base) or key_to_character(base)
    if base.startswith("f") and base[1:].isdigit() and 1 <= int(base[1:]) <= 12:
        name = base.upper()
    modifiers = {"ctrl": "C-", "shift": "S-", "alt": "M-"}
    if name and all(p in modifiers for p in parts[:-1]):
        prefix = "".join(modifiers[p] for p in parts[:-1])
        return prefix + ("Space" if name == " " else name)

class Document(Static):
    """Render Markdown into selectable text, including links, lists and code."""
    source = None
    rendered_width = 0

    def show_markdown(self, source):
        self.source = source
        self.rendered_width = 0
        self.render_document()

    def on_resize(self):
        self.render_document()

    def render_document(self):
        width = self.content_size.width
        if self.source is None or width < 1 or width == self.rendered_width:
            return
        self.rendered_width = width
        options = self.app.console_options.update_width(width).update(highlight=False)
        text = Text(no_wrap=True, overflow="crop")
        for segment in self.app.console.render(Markdown(self.source), options):
            if not segment.control:
                text.append(segment.text, segment.style)
        text.rstrip()
        self.update(text)


class Console(Static, can_focus=True):
    """Render the real terminal's visible cells and forward input to its pane."""
    name_id = ""
    previous = None
    last_size = None
    offset = 0
    history = 0
    dead = False

    def connect(self, mux, name, *, clear_selection=True):
        if self.is_mounted and clear_selection:
            self.screen.clear_selection()
        elif self.is_mounted and self in self.screen.selections:
            self.screen.selections = {w: s for w, s in self.screen.selections.items() if w is not self}
        self.mux = mux
        self.name_id = name
        self.update("")
        self.offset = 0
        self.previous = self.last_size = None
        self.dead = False

    def paint(self):
        size = tuple(self.content_size)
        if not self.name_id or min(size) < 2:
            return
        try:
            frame = self.mux.frame(self.name_id, size if size != self.last_size else None,
                                   (self.offset, size[1]) if self.offset else 0)
            status, _, data = frame.partition("\n")
            x, y, show, self.history, dead = map(int, status.split())
        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
            return
        self.last_size = size
        self.dead = bool(dead)
        current = (frame, self.has_focus, self.offset)
        if self.previous == current:
            return
        self.previous = current
        lines = list(AnsiDecoder().decode(data))[:size[1]]
        if self.offset:
            note = (f" ↑ History · {self.offset} lines · End to return " if self.app.prefs.language == "en"
                    else f" ↑ Historial · {self.offset} líneas · Fin para volver ")
            if lines:
                lines[0] = Text(note, "reverse")
        elif show and self.has_focus and y < len(lines) and not dead:
            line = lines[y]
            line.pad_right(max(0, x + 1 - line.cell_len))
            pos = x
            if len(line) != line.cell_len:
                width = 0
                for pos, char in enumerate(line.plain):
                    width += cell_len(char)
                    if width > x:
                        break
            line.stylize("reverse", pos, pos + 1)
        result = Text("\n").join(lines)
        result.no_wrap = True
        result.overflow = "crop"
        self.update(result)

    def scroll_history(self, amount):
        self.offset = max(0, min(self.history, self.offset + amount))
        self.paint()

    def on_mouse_scroll_up(self, event):
        self.scroll_history(4)
        event.stop()

    def on_mouse_scroll_down(self, event):
        self.scroll_history(-4)
        event.stop()

    def on_click(self):
        self.focus()

    def send(self, key, literal=False):
        self.offset = 0
        try:
            self.mux.send(self.name_id, key, literal)
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
            self.notify(str(exc), severity="error")

    def on_key(self, event: events.Key):
        event.stop()
        event.prevent_default()
        if not self.name_id or (self.is_mounted and self.app.focused is not self):
            return
        key = event.key
        if key in ("shift+pageup", "shift+pagedown"):
            self.scroll_history(self.size.height * (1 if key.endswith("up") else -1))
        elif self.offset and key == "end":
            self.offset = 0
        elif key in KEYS:
            self.send(KEYS[key])
        elif event.is_printable and event.character:
            self.send(event.character, True)
        else:
            if mapped := terminal_key(key):
                self.send(mapped)

    def on_paste(self, event: events.Paste):
        event.stop()
        if self.name_id and self.app.focused is self:
            self.paste(event.text)

    def paste(self, text):
        self.offset = 0
        try:
            self.mux.paste(self.name_id, text)
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
            self.notify(str(exc), severity="error")
