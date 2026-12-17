"""Decisions that can only originate in the local Textual interface."""
import subprocess

from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, OptionList, Static

from .agent_protocol import Rejected


class LocalDialog(ModalScreen):
    BINDINGS = [("escape", "cancel", "Esc")]

    def label(self, es, en):
        return en if self.app.prefs.language == "en" else es

    def action_cancel(self):
        self.dismiss(False)


class Links(LocalDialog):
    def compose(self):
        with Vertical(classes="dialog"):
            yield Static(self.label("Control local de agentes", "Local agent control"), classes="heading")
            yield OptionList(id="agent-links")
            yield Static(self.label("Vincula solo si reconoces la sesión y su ámbito. Sin fase conocida, "
                                    "se usará planificación para la rama o sesión libre para la carpeta.",
                                    "Link only if you recognize the session and scope. Unknown phases use "
                                    "planning for a branch or free session for a folder."), classes="muted")
            with Horizontal(classes="row"):
                yield Button(self.label("Revocar", "Revoke"), id="revoke-link")
                yield Button(self.label("Vincular", "Link"), id="renew-link")
                yield Button("Esc", id="cancel")

    def on_mount(self):
        self.refresh_links()

    def refresh_links(self):
        app = self.app
        self.names = []
        rows = []
        for agent in app.agents:
            if origin := app.store.origin(agent.name):
                self.names.append(agent.name)
                state = "●" if agent.name in app.control.channel.links else "○"
                rows.append(f"{state} {agent.name} · {agent.tool} · {origin[0] or '?'}\n{origin[1]}")
        options = self.query_one(OptionList)
        index = options.highlighted or 0
        options.clear_options().add_options(rows)
        if rows:
            options.highlighted = min(index, len(rows)-1)

    def on_button_pressed(self, event):
        event.stop()
        if event.button.id == "cancel":
            self.action_cancel()
            return
        index = self.query_one(OptionList).highlighted
        if index is None:
            return
        control = self.app.control
        name = self.names[index]
        if event.button.id == "revoke-link":
            control.channel.revoke(name)
        else:
            try:
                control.local_renew(name)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, Rejected):
                self.notify(Rejected("offline").diagnostic(self.app.prefs.language)["message"], severity="warning")
        self.refresh_links()


class Review(LocalDialog):
    def __init__(self, origin, effect, target):
        super().__init__()
        self.origin, self.effect, self.target = origin, effect, target

    def compose(self):
        with Vertical(classes="dialog"):
            yield Static(self.label("Solicitud del agente", "Agent request"), classes="heading")
            with VerticalScroll():
                for label, value in [(self.label("Origen", "Origin"), self.origin),
                                     (self.label("Efecto", "Effect"), self.effect),
                                     (self.label("Destino y datos", "Target and parameters"), self.target)]:
                    yield Static(label, classes="muted")
                    yield Static(value, markup=False)
            with Horizontal(classes="row"):
                yield Button(self.label("Cancelar", "Cancel"), id="cancel")
                yield Button(self.label("Permitir una vez", "Allow once"), id="allow-once")

    def on_button_pressed(self, event):
        event.stop()
        self.dismiss(event.button.id == "allow-once")
