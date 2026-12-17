"""One private connection service per application, owned by its asyncio loop."""
import asyncio
import base64
import json
import logging
import math
import re
import secrets
import time

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from . import tailscale


class Invitations:
    def __init__(self, clock=time.monotonic):
        self.instance = secrets.token_hex(8)
        self.clock = clock
        self.clear()

    def clear(self):
        self._secret = None
        self._destination = None
        self._expires = 0

    @property
    def remaining(self):
        if self._secret is None:
            return 0
        seconds = math.ceil(self._expires - self.clock())
        if seconds <= 0:
            self.clear()
            return 0
        return seconds

    @property
    def code(self):
        if self.remaining:
            return f"T1/{self._destination}/{self._secret}"
        return None

    def issue(self, host, port):
        self._destination = f"{host}/{port}"
        self._secret = base64.b32encode(secrets.token_bytes(16)).decode().rstrip("=")
        self._expires = self.clock() + 300

    def consume(self, secret):
        # No await between checking and removing the sole pending invitation.
        if (not self.remaining or not isinstance(secret, str) or not secret.isascii()
                or not secrets.compare_digest(self._secret, secret)):
            return False
        self.clear()
        return True


# Frame and handshake debug logs may contain credentials, including malformed input.
_LOG = logging.Logger("trama.private")
_LOG.disabled = True
FAILURES = (tailscale.AccessError, OSError, TimeoutError, ValueError, TypeError,
            LookupError, AttributeError, RecursionError)


def valid_origin(origin):
    if not origin:
        return False
    host = rf"{tailscale.LABEL}(?:\.{tailscale.LABEL})*"
    match = re.fullmatch(rf"https://({host})(?::([0-9]{{1,5}}))?", origin)
    return bool(match and len(match[1]) <= 253 and 0 < int(match[2] or 443) <= 65535)


def pair(message, origin):
    if not isinstance(message, str):
        return None
    data = json.loads(message)
    if (not isinstance(data, dict) or set(data) != {"type", "client", "secret"}
            or data["type"] != "pair" or data["client"] not in ("android", "web")
            or (data["client"] == "web" and not origin)):
        return None
    return data


class Connections:
    ping_interval = 15
    ping_timeout = 10
    auth_timeout = 5

    def __init__(self, clock=time.monotonic):
        self.invitation = Invitations(clock)
        self.route = tailscale.Tailscale()
        self.clients = {}
        self.error = ""
        self.busy = False
        self._task = None
        self._wake = asyncio.Event()
        self._server = None
        self._closed = False
        self._stopping = False
        self._attempts = {}

    def generate(self):
        if self.busy or self._closed:
            return
        self.busy = True
        self.error = ""
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run())
        else:
            self._wake.set()

    async def close(self):
        self._closed = True
        self.invitation.clear()
        if self._task and not self._task.done():
            if not self._stopping:
                self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        self.busy = False

    async def _run(self):
        try:
            self._server = await serve(
                self._handle, "127.0.0.1", 0, logger=_LOG, server_header=None,
                compression=None, max_size=1024, max_queue=4,
                open_timeout=5, close_timeout=1, ping_interval=self.ping_interval, ping_timeout=self.ping_timeout)
            await self.route.open(self._server.sockets[0].getsockname()[1])
            while not self._closed:
                if self.busy:
                    self.invitation.issue(self.route.host, self.route.port)
                    self.busy = False
                if not self.invitation.remaining and not self.clients:
                    break
                self._wake.clear()
                try:
                    await asyncio.wait_for(self._wake.wait(), 1)
                except TimeoutError:
                    pass
                if not self.busy and not self.invitation.remaining and not self.clients:
                    break
                await self.route.check()
        except FAILURES as exc:
            if self.invitation.code or self.clients:
                self.error = tailscale.LOST
            else:
                self.error = str(exc) if isinstance(exc, tailscale.AccessError) else tailscale.UNAVAILABLE
        finally:
            self._stopping = True
            self.busy = True
            self.invitation.clear()
            self.clients.clear()
            if self._server:
                self._server.close()
            await self.route.close()
            if self._server:
                await self._server.wait_closed()
                self._server = None
            self._stopping = False
            self.busy = False

    async def _authenticate(self, socket):
        request = socket.request
        headers = request.headers
        origin = headers.get("Origin")
        if (not self.invitation.remaining or request.path != "/trama/v1"
                or headers.get("Host") != self.route.destination
                or headers.get("X-Forwarded-Host") != self.route.destination
                or headers.get("X-Forwarded-Proto") != "https"
                or "Tailscale-Funnel-Request" in headers
                or (origin is not None and not valid_origin(origin))
                or not await asyncio.to_thread(tailscale.trusted_proxy, socket.remote_address, socket.local_address)):
            return None

        # Serve replaces X-Forwarded-For. Neither a login header nor the
        # application's claimed client type authenticates a device.
        address = headers["X-Forwarded-For"]
        status = await self.route.check()
        peer = tailscale.peer_id(status, address)
        if not peer:
            return None
        now = self.invitation.clock()
        self._attempts = {key: times for key, times in self._attempts.items() if times[-1] > now - 60}
        attempts = [t for t in self._attempts.get(peer, []) if t > now - 60]
        if len(attempts) >= 5:
            return None
        self._attempts[peer] = [*attempts, now]
        data = pair(await socket.recv(), origin)
        if not data or not self.invitation.consume(data["secret"]):
            return None
        self._attempts.pop(peer, None)
        return data["client"]

    async def _handle(self, socket):
        connection = None
        try:
            async with asyncio.timeout(self.auth_timeout):
                client = await self._authenticate(socket)
            if client:
                connection = secrets.token_hex(6)
                self.clients[connection] = client
                await socket.send(json.dumps({"type": "connected", "instance": self.invitation.instance,
                                              "connection": connection}))
                # There are no authorized application messages after pairing.
                # websockets handles protocol ping/pong and normal close.
                await socket.recv()
        except ConnectionClosed:
            return
        except FAILURES:
            pass
        finally:
            if connection:
                self.clients.pop(connection, None)
                self._wake.set()
        await socket.close(1008)
