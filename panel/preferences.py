"""Per-user appearance and agent preferences. Palette RGB data from terminalcolors.com."""
from dataclasses import asdict, dataclass
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile

from rich.text import Text
from rich.terminal_theme import TerminalTheme
from textual.color import Color
from textual.theme import Theme
from textual.containers import Vertical, Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Select, Static, Button, Input, Checkbox

PALETTES = json.loads(Path(__file__).with_name("palettes.json").read_text())
DEFAULT_THEME = "GitHub Dark"
DEFAULT_ACCENT = "#60ADFF"
ACCENTS = {
    DEFAULT_ACCENT: "Azul", "#6BDDF5": "Cian", "#B59BFF": "Violeta",
    "#F98BC4": "Rosa", "#FF8080": "Rojo", "#FFA563": "Naranja",
    "#F5D76A": "Amarillo", "#8DD889": "Verde", "#7FDBCA": "Menta",
}
HEX_COLOR = re.compile(r"#[a-fA-F0-9]{6}")
TOOLS = {"codex": "Codex", "claude": "Claude Code", "pi": "Pi", "opencode": "OpenCode",
         "agy": "Google Antigravity"}
TOOL_FIELDS = {
    "tool": "Agente para sesiones libres",
    "planning_tool": "Agente para planificación (N y M)",
    "development_tool": "Agente para desarrollo (D)",
    "conflict_tool": "Agente para conflictos de Git",
}


def installed():
    return {key: shutil.which(key) for key in TOOLS}


def fonts():
    try:
        result = subprocess.run(["fc-list", ":spacing=100:charset=41-5a", "-f", "%{family[0]}\\n"],
                                capture_output=True, timeout=4, text=True, check=True)
        return sorted(set(result.stdout.splitlines()) - {""}, key=str.casefold)
    except (OSError, subprocess.SubprocessError):
        return []


@dataclass
class Preferences:
    theme: str = DEFAULT_THEME
    language: str = "es"
    tool: str = "codex"
    font: str = "auto"
    left: int = 28
    right: int = 30
    files: int = 27
    services: int = 32
    accent: str = DEFAULT_ACCENT
    font_size: int = 0
    shell_layout: str = "center"
    full_permissions: bool = False
    free_tool: str = ""
    planning_tool: str = "codex"
    development_tool: str = "codex"
    conflict_tool: str = "codex"

    def tool_for(self, mode):
        return {
            "free": self.tool, "issue": self.tool, "create": self.planning_tool, "edit": self.planning_tool,
            "develop": self.development_tool, "resolve": self.conflict_tool,
            "baseline": "codex", "shell": "shell",
        }[mode]

    @classmethod
    def load(cls, home, *, fallback=True):
        config = cls()
        try:
            values = json.loads((home / "settings.json").read_text())
        except (OSError, ValueError):
            values = {}
        if not isinstance(values, dict):
            values = {}
        for key, default in asdict(config).items():
            if isinstance(values.get(key), type(default)):
                setattr(config, key, values[key])
        if config.font_size not in range(6, 49):
            config.font_size = 0
        if config.theme not in PALETTES:
            config.theme = DEFAULT_THEME
        if not HEX_COLOR.fullmatch(config.accent):
            config.accent = DEFAULT_ACCENT
        if config.language not in ("es", "en"):
            config.language = "es"
        if config.shell_layout not in ("center", "bottom"):
            config.shell_layout = "center"
        tools = installed()
        default_tool = next((key for key in TOOLS if tools.get(key)), "codex")
        for key in TOOL_FIELDS:
            # Only absent fields inherit the single choice from older settings.
            choice = values.get(key, config.tool)
            if key == "tool" and not fallback and isinstance(values.get(key), str):
                continue
            if not isinstance(choice, str) or not tools.get(choice):
                choice = default_tool
            setattr(config, key, choice)
        return config

    def free_tools(self):
        available = installed()
        keys = [key for key in TOOLS if available.get(key)]
        selected = next((key for key in (self.free_tool, self.tool) if key in keys), keys[0] if keys else None)
        return [(TOOLS[key], key) for key in keys], selected

    def save(self, home):
        with tempfile.NamedTemporaryFile(mode="w", dir=home, delete=False) as tmp:
            json.dump(asdict(self), tmp, ensure_ascii=False, indent=2)
        os.replace(tmp.name, home / "settings.json")


def ansi_palette(name):
    bg, fg, *ansi = [tuple(bytes.fromhex(value[1:])) for value in PALETTES[name]]
    return TerminalTheme(bg, fg, ansi[:8], ansi[8:])


def make_theme(name, accent=DEFAULT_ACCENT):
    bg, fg, *ansi = PALETTES[name]
    base = Color.parse(bg)
    dark = base.brightness < 0.53
    contrast = Color.parse("#ffffff" if dark else "#000000")

    def tint(color, amount):
        return base.blend(Color.parse(color), amount).hex

    def readable(color, floor=0.43):
        candidate = Color.parse(color)
        for _ in range(32):
            if abs(candidate.brightness - base.brightness) >= floor:
                break
            candidate = candidate.blend(contrast, 0.12)
        return candidate.hex

    fg = readable(fg, 0.54)
    primary, lilac = readable(ansi[4]), readable(ansi[5])
    accent = readable(accent)
    return Theme(name=f"trama-{list(PALETTES).index(name)}-{accent[1:]}", primary=primary, secondary=lilac,
                 success=readable(ansi[2]), warning=readable(ansi[11 if dark else 3]),
                 error=readable(ansi[1]), accent=accent, foreground=fg, background=bg,
                 surface=tint(primary, 0.075), panel=tint(primary, 0.13), dark=dark,
                 variables={"ink": bg, "card": tint(primary, .075), "line": tint(primary, .26),
                            "muted": tint(fg, .77), "soft": tint(primary, .16),
                            "selected-row": tint(accent, .20), "glow": tint(accent, .16),
                            "logo-top": Color.parse(accent).blend(contrast, .36).hex,
                            "logo-mid": Color.parse(accent).blend(contrast, .18).hex,
                            "alert": tint(ansi[3], .10), "pending": tint(fg, .55)})


def resolve_font(font, available):
    if font == "auto":
        for candidate in ("JetBrains Mono", "JetBrainsMono Nerd Font", "JetBrainsMono Nerd Font Mono"):
            if candidate in available:
                return candidate
    return font if font in available else ""


def font_command(font, size=0, *, force_window=False):
    """Use a private terminal instance without changing the desktop configuration."""
    font = resolve_font(font, fonts())
    if not font and not size and not force_window:
        return []
    executable = str(Path(__file__).resolve().parents[1] / "trama")
    if os.getenv("WAYLAND_DISPLAY") and shutil.which("foot"):
        # Foot resets to its smallest built-in size when given a bare family.
        pattern = f"{font}:size={size or 12}" if font or size else ""
        flags = ["-f", pattern] if pattern else []
        return ["foot", "--app-id=trama", "-T", "Trama", *flags, "-o", "pad=0x0", executable]
    if os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY"):
        if shutil.which("kitty"):
            flags = ["-o", "font_family=" + font] if font else []
            if size:
                flags.extend(["-o", f"font_size={size}"])
            return ["kitty", *flags, "-o", "window_padding_width=0", executable]
        if shutil.which("ghostty"):
            flags = ["--font-family=" + font] if font else []
            if size:
                flags.append(f"--font-size={size}")
            return ["ghostty", *flags, "--window-padding-x=0", "--window-padding-y=0", "-e", executable]
        if shutil.which("alacritty"):
            flags = ["-o", "font.normal.family=" + json.dumps(font)] if font else []
            if size:
                flags.extend(["-o", f"font.size={size}.0"])
            return ["alacritty", *flags, "-o", "window.padding.x=0", "-o", "window.padding.y=0", "-e", executable]
    return []


def open_font(font, size=0, state=None, *, desktop=False):
    cmd = font_command(font, size, force_window=desktop or state is not None)
    if not cmd:
        return False
    env = dict(os.environ, TRAMA_FONT_ACTIVE="1")
    if desktop:
        os.chdir(os.environ.get("TRAMA_START_DIR", str(Path.home())))
        os.execvpe(cmd[0], cmd, env)
    if state:
        env["TRAMA_RESTORE"] = json.dumps(state)
    subprocess.Popen(cmd, cwd=os.environ.get("TRAMA_START_DIR", str(Path.home())), env=env,
                     start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


class Settings(ModalScreen[Preferences]):
    BINDINGS = [("escape", "cancel", "Cancelar")]

    def compose(self):
        prefs = self.app.prefs
        self.accent = prefs.accent
        tr = self.app.tr
        self.available = installed()
        choices = [(name, key) for key, name in TOOLS.items() if self.available.get(key)]
        font_names = fonts()
        with Vertical(classes="dialog", id="settings-panel"):
            yield Static("⚙  " + tr("Configuración"), classes="heading")
            with Horizontal(id="settings-links"):
                yield Button("⑂  Git", id="settings-git", classes="secondary", disabled=not self.app.project,
                             tooltip=str(self.app.project) if self.app.project else tr("Abre un proyecto para configurar Git."))
            with VerticalScroll(id="settings-scroll"):
                yield Static(tr("Tema") + f"  ·  {len(PALETTES)}", classes="field")
                yield Select([(name, name) for name in sorted(PALETTES)], value=prefs.theme,
                             allow_blank=False, id="pick-theme", compact=True)
                yield Static("", id="swatches")
                yield Static(tr("Color de acento"), classes="field")
                colors = [(Text.assemble(("██  ", rgb), tr(label)), rgb) for rgb, label in ACCENTS.items()]
                colors.append((tr("Personalizado"), "custom"))
                yield Select(colors, value=prefs.accent if prefs.accent in ACCENTS else "custom",
                             allow_blank=False, id="pick-accent", compact=True)
                yield Input(prefs.accent, placeholder="#RRGGBB", id="custom-accent", max_length=7)
                for key, label in TOOL_FIELDS.items():
                    yield Static(tr(label), classes="field")
                    choice = getattr(prefs, key)
                    options = choices or [(tr("Ninguno instalado"), choice)]
                    yield Select(options, value=choice if self.available.get(choice) else options[0][1],
                                 allow_blank=False, id="pick-" + key.replace("_", "-"),
                                 disabled=not choices, compact=True)
                yield Static("", id="installed-tools")
                yield Static(tr("Apertura de la terminal"), classes="field")
                yield Select([(tr("Vista central"), "center"), (tr("Panel inferior"), "bottom")],
                             value=prefs.shell_layout, allow_blank=False, id="pick-shell-layout", compact=True)
                yield Checkbox(tr("Permisos totales por defecto"), prefs.full_permissions,
                               id="full-permissions", compact=True)
                yield Static(tr("En todos los proyectos, el agente podría ejecutar comandos y modificar "
                                "archivos fuera del proyecto sin confirmación."), id="permission-warning")
                yield Static(tr("Idioma"), classes="field")
                yield Select([("Español", "es"), ("English", "en")], value=prefs.language,
                             allow_blank=False, id="pick-language", compact=True)
                yield Static(tr("Fuente monoespaciada"), classes="field")
                automatic = resolve_font("auto", font_names) or tr("Del terminal")
                choices = [(tr("Automática") + " · " + automatic, "auto"), (tr("Usar la del terminal"), "")]
                yield Select(choices + [(n, n) for n in font_names],
                             value=prefs.font if prefs.font in font_names or prefs.font == "auto" else "",
                             allow_blank=False, id="pick-font", compact=True)
                yield Static(tr("Tamaño de letra"), classes="field")
                yield Select([(tr("Predeterminado"), 0)] + [(f"{n} pt", n) for n in range(6, 49)],
                             value=prefs.font_size, allow_blank=False, id="pick-size", compact=True)
                yield Static(tr("Cambiar la fuente abre Trama en otra ventana de terminal."), classes="muted")
            with Horizontal(classes="row"):
                yield Button(tr("Cancelar"), id="cancel")
                yield Button(tr("Guardar"), id="save-settings", classes="cta")

    def on_checkbox_changed(self, event):
        if event.value:
            self.query_one("#permission-warning").scroll_visible(animate=False)

    def on_select_changed(self, event):
        if event.select.id in ("pick-theme", "pick-accent"):
            self.preview_colors()

    def on_input_changed(self, event):
        if event.input.id == "custom-accent":
            self.preview_colors()

    def preview_colors(self):
        theme = self.query_one("#pick-theme", Select).value
        color = self.query_one("#pick-accent", Select).value
        if theme not in PALETTES or not isinstance(color, str):
            return
        custom = self.query_one("#custom-accent", Input)
        custom.display = color == "custom"
        if custom.display:
            color = custom.value.upper()
        valid = bool(HEX_COLOR.fullmatch(color))
        self.query_one("#save-settings").disabled = not valid
        custom.set_class(not valid, "invalid")
        if not valid:
            return
        self.accent = color
        self.app.apply_palette(theme, color)
        self.query_one("#swatches").update(Text.assemble(*[("███ ", c) for c in PALETTES[theme][2:10]]))
        self.query_one("#installed-tools").update(Text.assemble(*[
            (("● " if self.available.get(key) else "○ ") + name + "   ",
             self.app.tones["accent" if self.available.get(key) else "muted"]) for key, name in TOOLS.items()]))

    def action_cancel(self):
        self.dismiss()

    def on_button_pressed(self, event):
        event.stop()
        if event.button.id == "settings-git":
            self.app.action_git()
            return
        if event.button.id == "cancel":
            self.action_cancel()
            return
        self.dismiss(self.values())

    def values(self):
        values = asdict(self.app.prefs)
        values["accent"] = self.accent
        values["full_permissions"] = self.query_one("#full-permissions", Checkbox).value
        values["font_size"] = self.query_one("#pick-size", Select).value
        values["shell_layout"] = self.query_one("#pick-shell-layout", Select).value
        for key in ("theme", *TOOL_FIELDS, "language", "font"):
            values[key] = self.query_one("#pick-" + key.replace("_", "-"), Select).value
        if values["tool"] != self.app.prefs.tool:
            values["free_tool"] = values["tool"]
        return Preferences(**values)
