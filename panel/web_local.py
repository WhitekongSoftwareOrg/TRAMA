"""Loopback HTTP and WebSocket endpoint owned by one Textual application."""
import asyncio
import errno
import json
import logging
import secrets
import socket
import subprocess
import time
from collections import deque
from http import HTTPStatus
from pathlib import Path

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from .web_view import forward, paint

# WebSocket debug logs include frame payloads, including credentials.
_logger = logging.Logger("trama.local")
_logger.addHandler(logging.NullHandler())


def reserve():
    for attempt in range(5):
        sockets = []
        try:
            v4 = socket.socket()
            sockets.append(v4)
            v4.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            v4.bind(("127.0.0.1", 0))
            port = v4.getsockname()[1]
            v4.listen()
            if socket.has_ipv6:
                try:
                    v6 = socket.socket(socket.AF_INET6)
                    sockets.append(v6)
                    v6.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    v6.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
                    v6.bind(("::1", port))
                    v6.listen()
                except OSError as error:
                    if error.errno not in (errno.EADDRNOTAVAIL, errno.EAFNOSUPPORT):
                        raise
                    if len(sockets) > 1:
                        sockets.pop().close()
            return sockets
        except OSError as error:
            for sock in sockets:
                sock.close()
            if error.errno != errno.EADDRINUSE or attempt == 4:
                raise


class BrowserButton(Button):
    FOCUS_ON_CLICK = False

    def refresh_help(self):
        url = self.app.web.url
        self.label = "↗" if url else "×"
        self.set_class(not url, "offline")
        self.tooltip = (self.app.tr("Abrir en el navegador") + " · " + url
                        if url else self.app.tr("Acceso web no disponible"))

    def on_focus(self):
        self.notify(self.tooltip)


def launch(url):
    try:
        process = subprocess.Popen(["xdg-open", url], start_new_session=True,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL)
        return process.wait(timeout=3) == 0
    except subprocess.TimeoutExpired:
        return True
    except (OSError, subprocess.SubprocessError):
        return False


class LocalWeb:
    def __init__(self, app):
        self.app = app
        self.url = None
        self.servers = []
        self.startup = None
        self.views = set()
        self.clock = time.monotonic
        self.tickets = {}
        self.sessions = set()
        self.requests = deque()
        self.pending = {}
        self.prompt = None

    def start(self):
        self.startup = asyncio.create_task(self._start())

    async def _start(self):
        sockets = []
        try:
            self.assets = {
                path: (mime, Path(__file__).with_name(name).read_text())
                for path, mime, name in (("/", "text/html", "local.html"),
                                         ("/local.js", "text/javascript", "local.js"))
            }
            sockets = reserve()
            port = sockets[0].getsockname()[1]
            while sockets:
                server = await serve(self.handle, sock=sockets[0], process_request=self.request,
                                     logger=_logger, compression=None, max_size=4096,
                                     open_timeout=5, close_timeout=1, start_serving=False)
                self.servers.append(server)
                sockets.pop(0)
            for server in self.servers:
                await server.start_serving()
            self.url = f"http://localhost:{port}/"
            self.app.w("browser").refresh_help()
        except OSError:
            await self._stop()
            self.app.notify(self.app.tr("Acceso web no disponible"), severity="warning")
        finally:
            for sock in sockets:
                sock.close()

    async def _stop(self):
        self.sessions.clear()
        self.tickets.clear()
        self.url = None
        for server in self.servers:
            server.close()
        for server in self.servers:
            await server.wait_closed()
        self.servers.clear()

    async def close(self):
        if self.startup:
            self.startup.cancel()
            await asyncio.gather(self.startup, return_exceptions=True)
        await self._stop()

    def request(self, ws, request):
        headers = request.headers
        if self.url and headers.get_all("Host") == [self.url[7:-1]]:
            if request.path in self.assets and "Upgrade" not in headers:
                mime, body = self.assets[request.path]
                response = ws.respond(HTTPStatus.OK, body)
                del response.headers["Content-Type"]
                response.headers["Content-Type"] = mime + "; charset=utf-8"
                response.headers["Cache-Control"] = "no-store"
                response.headers["X-Content-Type-Options"] = "nosniff"
                response.headers["Content-Security-Policy"] = (
                    "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; "
                    "frame-ancestors 'none'; base-uri 'none'; connect-src ws:" + self.url[5:-1])
                return response
            if request.path == "/view" and headers.get_all("Origin") == [self.url[:-1]]:
                return None
        return ws.respond(HTTPStatus.FORBIDDEN, "Forbidden")

    async def open_browser(self):
        if not self.url:
            return
        ticket = self.issue()
        if not await asyncio.to_thread(launch, self.url + "#" + ticket):
            self.tickets.pop(ticket, None)
            if self.url:
                self.app.notify(self.app.tr("No se pudo abrir el navegador. Abre manualmente") +
                                " " + self.url, severity="warning", timeout=10)

    def issue(self):
        now = self.clock()
        self.tickets = {k: v for k, v in self.tickets.items() if v > now}
        ticket = secrets.token_urlsafe(32)
        self.tickets[ticket] = now + 30
        return ticket

    def redeem(self, ticket):
        return self.tickets.pop(ticket, 0) > self.clock()

    def show_next(self):
        if self.pending and not self.prompt and self.url:
            ref = next(iter(self.pending))
            self.prompt = Approval(ref)
            self.app.push_screen(self.prompt)

    async def manual(self, ws):
        now = self.clock()
        while self.requests and self.requests[0] <= now - 60:
            self.requests.popleft()
        if len(self.requests) >= 5:
            return False
        self.requests.append(now)
        ref = secrets.token_hex(4).upper()
        reply = asyncio.get_running_loop().create_future()
        await ws.send(json.dumps({"request": ref}))
        self.pending[ref] = reply
        self.show_next()
        # No input is valid before approval. A premature frame also cancels
        # the request so it cannot be replayed after authorization.
        early = asyncio.create_task(ws.recv())
        try:
            await asyncio.wait((early, reply), timeout=60, return_when=asyncio.FIRST_COMPLETED)
            return reply.done() and reply.result() and not early.done() and bool(self.url)
        finally:
            early.cancel()
            del self.pending[ref]
            if self.prompt and self.prompt.ref == ref:
                if self.url and self.app.screen is self.prompt:
                    self.prompt.dismiss()
                self.prompt = None
                self.show_next()
            await asyncio.gather(early, return_exceptions=True)

    async def handle(self, ws):
        try:
            async with asyncio.timeout(10):
                data = json.loads(await ws.recv())
            if not isinstance(data, dict) or not self.url:
                return
            token = data.get("resume")
            ticket = data.get("ticket")
            if isinstance(token, str) and token in self.sessions:
                self.sessions.remove(token)
            elif data == {"request": True}:
                if not await self.manual(ws):
                    return
            elif not isinstance(ticket, str) or not self.redeem(ticket):
                return
            token = secrets.token_urlsafe(32)
            self.sessions.add(token)
            if not self.url:
                self.sessions.discard(token)
                return
            await ws.send(json.dumps({"resume": token}))
            await self.view(ws)
        except (ConnectionClosed, TimeoutError, ValueError, RecursionError):
            return

    async def view(self, ws):
        dirty = asyncio.Event()
        dirty.set()
        self.views.add(dirty)
        sender = asyncio.create_task(paint(self.app, ws, dirty))
        try:
            async for message in ws:
                if self.url and not self.prompt:
                    forward(self.app, json.loads(message))
                await asyncio.sleep(0)
        finally:
            self.views.discard(dirty)
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)


class Approval(ModalScreen):
    def __init__(self, ref):
        super().__init__()
        self.ref = ref

    def compose(self):
        tr = self.app.tr
        yield Static(tr("¿Permitir el control desde el navegador local?") + "\n\n" + self.ref +
                     "\n\n" + tr("Comprueba la referencia. Ctrl+Y acepta · Esc rechaza"),
                     classes="dialog")

    def on_key(self, event):
        event.stop()
        reply = self.app.web.pending.get(self.ref)
        if not getattr(event, "web", False) and reply and not reply.done() and event.key in ("ctrl+y", "escape"):
            reply.set_result(event.key == "ctrl+y")
