"""Textual views for the local Services inventory."""
import asyncio
from time import monotonic

from rich.text import Text
from textual import work
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from . import services
from .services import (Container, StopError, StopRequest, development_port,
                       resolve, target_key)


class ServiceRow(Static, can_focus=True):
    BINDINGS = [("enter,space", "select_service", "")]
    available = False

    def __init__(self, panel, identity):
        super().__init__(markup=False)
        self.panel = panel
        self.identity = identity

    def on_click(self, event):
        event.stop()
        self.focus()
        self.action_select_service()

    def action_select_service(self):
        if self.available and self.panel.rows.get(self.identity) is self:
            self.panel.confirm(self)


class ConfirmStop(ModalScreen):
    BINDINGS = [("escape", "cancel", "Cancelar")]

    def __init__(self, request):
        super().__init__()
        self.request = request

    def compose(self):
        tr = self.app.tr
        request = self.request
        target = request.target
        lines = []
        if request.listener:
            lines.append(str(request.listener.endpoint))
        if isinstance(target, Container):
            action = "Detener contenedor"
            lines.extend([target.name, target.id])
            if target.auto_remove:
                lines.append(tr("Docker eliminará automáticamente el contenedor al salir."))
            if request.scope:
                lines.append(tr("Puertos publicados"))
                lines.extend(map(str, request.scope))
            else:
                lines.append(tr("Sin puertos publicados."))
        else:
            action = "Liberar puerto"
            lines.extend([f"{target.name} · PID {target.pid}", tr("Se detendrá el proceso completo.")])
            others = [str(port) for port in request.scope if port != request.listener.endpoint]
            if others:
                lines.extend([tr("También podrían cerrarse estos puertos"), *others])
        with Vertical(classes="dialog", id="stop-dialog"):
            yield Static(tr(action), classes="heading")
            with VerticalScroll():
                yield Static("\n".join(lines), id="stop-details", markup=False)
            with Horizontal(classes="row"):
                yield Button(tr("Cancelar  Esc"), id="stop-cancel")
                yield Button(tr("Detener"), id="stop-confirm", classes="cta")

    def on_mount(self):
        self.query_one("#stop-cancel").focus()

    def on_button_pressed(self, event):
        event.stop()
        self.dismiss(event.button.id == "stop-confirm")

    def action_cancel(self):
        self.dismiss(False)


class Services(VerticalScroll):
    next_read = 0
    reading = False
    all_ports = False
    snapshot = None
    generation = 0

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.pending = {}
        self.rows = {}
        self.confirming = None
        self.outcome = None

    def on_mount(self):
        self.filter_ports(self.all_ports)

    def filter_ports(self, show_all):
        self.all_ports = show_all
        self.app.w("dev-ports").set_class(not show_all, "selected")
        self.app.w("all-ports").set_class(show_all, "selected")
        if self.snapshot is not None:
            self.render_data(*self.snapshot)
        self.scroll_home(animate=False)

    def compose(self):
        yield Static("", id="service-status", markup=False)
        yield Static("…", id="docker-data", markup=False)
        yield Vertical(id="docker-rows")
        yield Static("", id="port-data", markup=False)
        yield Vertical(id="port-rows")

    def check(self, force=False):
        if not force and (self.reading or monotonic() < self.next_read):
            return
        self.reading = True
        self.refresh_data()

    @work
    async def refresh_data(self):
        await self.read_sources()

    async def read_sources(self):
        self.generation += 1
        generation = self.generation
        self.reading = True

        async def read(index, fn, message):
            value = await asyncio.to_thread(services.collect, fn, message)
            if generation == self.generation:
                snapshot = list(self.snapshot or ("…", "…"))
                snapshot[index] = value
                self.render_data(*snapshot)
            return value

        try:
            result = await asyncio.gather(
                read(0, services.listening_ports, "No se pudieron leer los puertos con ss."),
                read(1, services.containers, "Docker no disponible. Revisa el servicio y los permisos."))
            return result if generation == self.generation else (None, None)
        finally:
            if generation == self.generation:
                self.reading = False
                self.next_read = monotonic() + 5

    def start_stop(self, request):
        if request.key in self.pending:
            request.close()
            return
        self.pending[request.key] = request
        self.outcome = None
        if self.snapshot and self.is_mounted:
            self.render_data(*self.snapshot)
        self.stop_service(request)

    @work
    async def stop_service(self, request):
        try:
            error = await asyncio.to_thread(request.execute)
            ports, docker = await self.read_sources()
            if ports is None and docker is None and not error:
                error = services.UNVERIFIED
            messages = [error] if error else request.result(ports, docker)
            self.outcome = (request, messages, error)
        finally:
            del self.pending[request.key]
            if self.snapshot and self.is_mounted:
                self.render_data(*self.snapshot)

    def render_status(self):
        tr = self.app.tr
        lines = []
        for request in self.pending.values():
            lines.append(f"{request.target.name} · " + tr("Deteniendo…"))
        if self.outcome:
            request, messages, _ = self.outcome
            name = request.target.name
            if request.listener:
                name += f" · {request.listener.endpoint}"
            lines.append(name + "\n" + " ".join(tr(message) for message in messages))
        status = self.query_one("#service-status")
        status.update("\n".join(lines))
        status.display = bool(lines)

    def render_data(self, ports, docker):
        self.snapshot = ports, docker
        if self.outcome:
            request, messages, error = self.outcome
            # A supervisor may restart a service after a verified stop.
            if not error and messages != request.result(ports, docker):
                self.outcome = None
        self.render_status()
        if not self.all_ports and isinstance(ports, list):
            ports = [row for row in ports if development_port(row.endpoint.port)]
        tr, c = self.app.tr, self.app.tones

        def block(title, rows, empty):
            text = Text(title, style="bold " + c["primary"])
            if isinstance(rows, list):
                text.append(f"  {len(rows)}", c["accent"])
            text.append("\n")
            if isinstance(rows, str):
                text.append(tr(rows), c["warning"])
            elif not rows:
                text.append(tr(empty), c["muted"])
            return text

        info = block("Docker", docker, "Docker no instalado" if docker is None else "Sin contenedores activos")
        listing = block(tr("Puertos locales"), ports, "Sin puertos en escucha" if self.all_ports
                        else "Sin puertos de desarrollo. Pulsa Todos para ver el resto.")
        self.query_one("#docker-data").update(info)
        self.query_one("#port-data").update(listing)

        visible = {}
        for section, items in (("docker", docker), ("port", ports)):
            if not isinstance(items, list):
                continue
            parent = self.query_one(f"#{section}-rows")
            for index, item in enumerate(items):
                target, reason = resolve(item, docker)
                if isinstance(item, Container):
                    identity = target_key(item)
                    text = Text("● " + item.name, c["success"])
                    text.append(f"\n{item.image}\n{item.status}", c["muted"])
                    if item.mapping:
                        text.append("\n" + item.mapping, c["foreground"])
                else:
                    identity = (item.endpoint, target_key(target) if target else item.owners)
                    text = Text(str(item.endpoint), c["accent"])
                    for owner in item.owners:
                        text.append(f"\n{owner.name} · PID {owner.pid}", c["muted"])
                    if isinstance(target, Container):
                        text.append("\nDocker · " + target.name, c["success"])
                row = self.rows.get(identity)
                if row is None:
                    row = ServiceRow(self, identity)
                    parent.mount(row)
                if parent.children[index] is not row:
                    parent.move_child(row, before=index)
                visible[identity] = row
                row.item = item
                row.available = not reason and target_key(target) not in self.pending
                if row.available:
                    action = "Detener contenedor" if isinstance(item, Container) else "Liberar puerto"
                    text.append("\n↵ " + tr(action), "bold " + c["primary"])
                else:
                    text.append("\n" + tr(reason or "Deteniendo…"), c["warning"])
                row.update(text)
        for key in self.rows.keys() - visible.keys():
            self.rows[key].remove()
        self.rows = visible

    def on_unmount(self):
        if self.confirming:
            self.confirming.close()

    def confirm(self, row):
        if self.confirming or not row.available:
            return
        try:
            request = StopRequest.prepare(row.item, *self.snapshot)
        except (OSError, StopError) as error:
            message = str(error) if isinstance(error, StopError) else services.UNVERIFIED
            if isinstance(error, PermissionError):
                message = services.PERMISSION
            self.notify(self.app.tr(message), severity="warning")
            self.check(force=True)
            return
        self.confirming = request

        def finish(confirmed):
            self.confirming = None
            if confirmed:
                self.start_stop(request)
            else:
                request.close()
                self.rows.get(row.identity, self).focus()

        self.app.push_screen(ConfirmStop(request), finish)
