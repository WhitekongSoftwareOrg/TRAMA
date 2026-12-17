"""Global connections dialog. Closing the view leaves the service running."""
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Static, TextArea


class ConnectionButton(Button):
    FOCUS_ON_CLICK = False


class ConnectionPanel(ModalScreen):
    BINDINGS = [("escape", "cancel", "Cerrar")]

    def compose(self):
        tr = self.app.tr
        service = self.app.connections
        with Vertical(classes="dialog", id="connection-panel"):
            yield Static(tr("Conexiones"), classes="heading")
            yield Static(tr("Instancia") + "  " + service.invitation.instance, classes="muted")
            with VerticalScroll(id="connection-scroll"):
                yield Static("", id="clients", markup=False)
                yield Static("", id="connection-status", markup=False)
                yield TextArea(read_only=True, soft_wrap=True, show_cursor=False, highlight_cursor_line=False,
                               id="invitation")
            with Horizontal(classes="row"):
                yield Button(tr("Generar código"), id="generate", classes="cta")
                yield Button(tr("Esc Cerrar"), id="close-connections")

    def on_mount(self):
        self.refresh_state()
        self.set_interval(.2, self.refresh_state)
        self.query_one("#generate").focus()

    def refresh_state(self):
        tr = self.app.tr
        service = self.app.connections
        clients = self.query_one("#clients", Static)
        rows = "\n".join(f"{kind.title():8}  {key}" for key, kind in service.clients.items())
        text = rows or tr("Sin conexiones activas")
        if clients.content != text:
            clients.update(text)
        field = self.query_one("#invitation", TextArea)
        code = service.invitation.code or ""
        if field.text != code:
            field.load_text(code)
        field.display = bool(code)
        button = self.query_one("#generate", Button)
        button.disabled = service.busy
        button.label = tr("Reintentar" if service.error else "Generar código")
        status = self.query_one("#connection-status", Static)
        status.set_class(bool(service.error), "error")
        message = tr("Preparando conexión…") if service.busy else tr(service.error)
        if code:
            minutes, seconds = divmod(service.invitation.remaining, 60)
            message = f'{tr("Código de un uso")}  ·  {minutes}:{seconds:02}'
        if status.content != message:
            status.update(message)

    def on_button_pressed(self, event):
        event.stop()
        if event.button.id == "generate":
            self.app.connections.generate()
            self.refresh_state()
        else:
            self.dismiss()

    def action_cancel(self):
        self.dismiss()
