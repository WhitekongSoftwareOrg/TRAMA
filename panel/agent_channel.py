"""Private per-instance Linux socket and short-lived process capabilities."""
import asyncio
from dataclasses import dataclass
import hmac
import json
import os
from pathlib import Path
import secrets
import socket
import stat
import struct
import tempfile

from .agent_cli import private, LIMIT
from .agent_protocol import identifier, Rejected, response


def process(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    if fields[0] == "Z":
        raise ProcessLookupError
    return int(fields[1]), fields[19]


def descendant(pid, parent, started):
    while pid:
        previous, stamp = process(pid)
        if pid == parent:
            return started == stamp
        pid = previous
    return False


@dataclass(frozen=True)
class Link:
    session: str
    phase: str
    project: Path | None
    folder: Path
    key: str
    pid: int
    started: str
    path: Path
    generation: str


class Channel:
    def __init__(self, handle, language, revoked):
        self.handle = handle
        self.language = language
        self.revoked = revoked
        self.instance = identifier()
        self.links = {}
        self.server = None
        self.clients = {}

    async def open(self):
        base = Path(os.getenv("XDG_RUNTIME_DIR") or tempfile.gettempdir())
        self.root = base / f"trama-{os.getuid()}"
        self.root.mkdir(mode=0o700, exist_ok=True)
        private(self.root, stat.S_ISDIR, 0o700)
        self.address = self.root / ("s-" + self.instance[:16])
        # Linux limits sockaddr_un.sun_path to 108 bytes.
        if len(os.fsencode(self.address)) > 107:
            self.address = Path(tempfile.mkdtemp(prefix="trama-", dir="/tmp")) / "control"
        self.server = await asyncio.start_unix_server(self.receive, self.address, limit=LIMIT)
        self.address.chmod(0o600)

    def bind(self, session, phase, project, folder, key, pid, path):
        if not self.server or path.parent != self.root:
            raise Rejected("offline")
        private(self.root, stat.S_ISDIR, 0o700)
        link = Link(session, phase, project, folder, key, pid, process(pid)[1], path, identifier())
        self.revoke(session)
        token = secrets.token_hex(32)
        with tempfile.NamedTemporaryFile(mode="w", dir=self.root, delete=False) as tmp:
            tmp.write(f"{self.address}\n{token}\n")
        os.replace(tmp.name, path)
        self.links[session] = token, link
        return link

    def current(self, link):
        if self.links.get(link.session, (None, None))[1] != link:
            return False
        try:
            private(self.root, stat.S_ISDIR, 0o700)
            private(link.path, stat.S_ISREG, 0o600)
            return (link.path.read_text().splitlines() == [str(self.address), self.links[link.session][0]]
                    and process(link.pid)[1] == link.started)
        except (OSError, Rejected, ValueError):
            return False

    def revoke(self, name, reason="revoked"):
        pair = self.links.pop(name, None)
        if pair:
            token, link = pair
            try:
                if link.path.read_text().splitlines() == [str(self.address), token]:
                    link.path.unlink()
            except (OSError, ValueError):
                pass
            self.revoked(link, reason)

    async def receive(self, reader, writer):
        self.clients[writer] = asyncio.current_task()
        try:
            sock = writer.get_extra_info("socket")
            pid, uid, _ = struct.unpack("3i", sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            result = response("failed", error=Rejected("denied").diagnostic(self.language()))
            packet = json.loads(await asyncio.wait_for(reader.readline(), timeout=3))
            if uid == os.getuid() and isinstance(packet, list) and len(packet) == 2:
                token, request = packet
                for expected, link in tuple(self.links.values()):
                    if (isinstance(token, str) and hmac.compare_digest(token, expected)
                            and self.current(link) and descendant(pid, link.pid, link.started)):
                        result = await self.handle(link, request)
                        break
            writer.write(json.dumps(result).encode() + b"\n")
            await writer.drain()
        except (OSError, TypeError, ValueError, RecursionError):
            pass
        finally:
            self.clients.pop(writer, None)
            writer.close()

    async def close(self):
        for name in list(self.links):
            self.revoke(name, "closed")
        if self.server:
            self.server.close()
            tasks = list(self.clients.values())
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await self.server.wait_closed()
            self.server = None
            self.address.unlink(missing_ok=True)
            if self.address.parent != self.root:
                self.address.parent.rmdir()
