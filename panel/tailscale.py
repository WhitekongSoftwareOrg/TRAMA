"""Private, foreground Serve route. Never edit or reset a shared configuration."""
import asyncio
from ipaddress import ip_address, ip_network
import json
import os
import re
import ssl
import sys
from pathlib import Path

PORTS = range(8443, 8453)
LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
MISSING = "Instala Tailscale para generar un código."
OFFLINE = "Conecta Tailscale a tu red privada."
HTTPS = "Comprueba MagicDNS y HTTPS en Tailscale."
DENIED = "Faltan permisos para usar Tailscale Serve."
UNAVAILABLE = "No se pudo verificar la ruta privada de Tailscale Serve."
OCCUPIED = "No hay puertos privados disponibles."
PUBLIC = "Hay una ruta pública de Funnel. Revisa Tailscale Serve."
LOST = "Se perdió la conexión privada. Genera un código nuevo."


class AccessError(Exception):
    pass


def failure(data):
    if any(word in data.lower() for word in (b"denied", b"permission", b"operator", b"sudo", b"not allowed")):
        return AccessError(DENIED)
    return AccessError(UNAVAILABLE)


async def stop(process):
    if process and process.returncode is None:
        try:
            process.terminate()
            await asyncio.wait_for(process.wait(), 1)
        except TimeoutError:
            process.kill()
            await process.wait()
        except ProcessLookupError:
            await process.wait()


async def launch(*args, foreground=False):
    command = ["tailscale", *args]
    if foreground:
        # Linux PR_SET_PDEATHSIG. Exec keeps the CLI tied to Trama even on a crash.
        # Avoid preexec_fn in the multithreaded Textual process.
        command = [sys.executable, "-I", "-c",
                   "import ctypes,os,signal,sys\n"
                   "if ctypes.CDLL(None).prctl(1,signal.SIGTERM) or os.getppid()!=int(sys.argv[1]): sys.exit(1)\n"
                   "os.execvp(sys.argv[2],sys.argv[2:])", str(os.getpid()), *command]
    try:
        return await asyncio.create_subprocess_exec(
            *command, stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.DEVNULL if foreground else asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE)
    except FileNotFoundError:
        raise AccessError(MISSING) from None
    except PermissionError:
        raise AccessError(DENIED) from None


async def query(*args):
    process = await launch(*args, "--json")
    try:
        data, error = await asyncio.wait_for(process.communicate(), 3)
        if process.returncode:
            raise failure(error)
        result = json.loads(data)
        if not isinstance(result, dict):
            raise AccessError(UNAVAILABLE)
        return result
    finally:
        await stop(process)


def tailnet_ip(value):
    address = ip_address(value)
    if address not in ip_network("100.64.0.0/10") and address not in ip_network("fd7a:115c:a1e0::/48"):
        raise AccessError(UNAVAILABLE)
    return str(address)


def identity(status):
    node = status.get("Self") or {}
    network = status.get("CurrentTailnet") or {}
    if status.get("BackendState") != "Running" or not node.get("Online") or not node.get("ID"):
        raise AccessError(OFFLINE)
    host = node.get("DNSName", "").removesuffix(".")
    suffix = network.get("MagicDNSSuffix")
    if (not network.get("MagicDNSEnabled") or not re.fullmatch(fr"{LABEL}\.{LABEL}\.ts\.net", host)
            or host.partition(".")[2] != suffix or host not in (status.get("CertDomains") or [])):
        raise AccessError(HTTPS)
    return host, node["ID"], network.get("StableID"), network.get("Name"), tailnet_ip(node["TailscaleIPs"][0])


def routes(config):
    """Include other foreground sessions when reserving and verifying a port."""
    result = {}
    for entry in [config, *config.get("Foreground", {}).values()]:
        if any(entry.get("AllowFunnel", {}).values()):
            raise AccessError(PUBLIC)
        ports = set(entry.get("TCP", {}))
        for dest in entry.get("Web", {}):
            ports.add(dest.rsplit(":", 1)[1])
        for port in ports:
            if port in result or not port.isdecimal():
                raise AccessError(UNAVAILABLE)
            result[port] = entry
    return result


class Tailscale:
    process = None

    async def open(self, local_port):
        self.identity = identity(await query("status"))
        self.host = self.identity[0]
        used = routes(await query("serve", "status"))
        self.port = next((p for p in PORTS if str(p) not in used), None)
        if not self.port:
            raise AccessError(OCCUPIED)
        self.destination = f"{self.host}:{self.port}"
        self.target = f"http://127.0.0.1:{local_port}"
        self.process = await launch("serve", f"--https={self.port}", self.target, foreground=True)
        async with asyncio.timeout(8):
            while True:
                await asyncio.sleep(.1)
                if self.process.returncode is not None:
                    raise failure(await self.process.stderr.read())
                if await self._route():
                    break
        # A registered route can still lack a usable certificate. Connect only
        # to this machine's private address with normal TLS and SNI checks.
        context = await asyncio.to_thread(ssl.create_default_context)
        async with asyncio.timeout(30):
            _, writer = await asyncio.open_connection(self.identity[-1], self.port,
                                                      ssl=context, server_hostname=self.host)
            writer.close()
            await writer.wait_closed()
        await self.check()

    async def _route(self):
        config = await query("serve", "status")
        entry = routes(config).get(str(self.port))
        if entry is None:
            return False
        return (any(entry is fg for fg in config.get("Foreground", {}).values())
                and entry.get("TCP", {}).get(str(self.port)) == {"HTTPS": True}
                and entry.get("Web") == {self.destination: {"Handlers": {"/": {"Proxy": self.target}}}})

    async def check(self):
        status = await query("status")
        if (identity(status) != self.identity or not await self._route()
                or not self.process or self.process.returncode is not None):
            raise AccessError(LOST)
        return status

    async def close(self):
        await stop(self.process)
        self.process = None


def trusted_proxy(remote, local):
    """Check the reverse socket, not merely a caller-supplied loopback header.

    On Linux the system tailscaled runs as root. Fail closed if procfs doesn't
    expose the local TCP owner, or a regular user connected to the port directly.
    """
    if remote[0] != "127.0.0.1" or local[0] != "127.0.0.1":
        return False
    source = f"0100007F:{remote[1]:04X}"
    target = f"0100007F:{local[1]:04X}"
    with Path("/proc/net/tcp").open() as sockets:
        for line in sockets:
            fields = line.split()
            if fields[1:4] == [source, target, "01"]:
                return fields[7] == "0"
    return False


def peer_id(status, address):
    ip = tailnet_ip(address)
    peers = [p for p in (status.get("Peer") or {}).values() if ip in (p.get("TailscaleIPs") or [])]
    if len(peers) != 1:
        return None
    peer = peers[0]
    suffix = status["CurrentTailnet"]["MagicDNSSuffix"]
    if (peer.get("ShareeNode") or not peer.get("InNetworkMap") or not peer.get("Online")
            or peer.get("DNSName", "").removesuffix(".").partition(".")[2] != suffix):
        return None
    return peer.get("ID")
