"""Local service inventory and individually confirmed stops."""
import json
import os
import re
import shutil
import signal
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path
from time import monotonic, sleep


# Common web servers, local APIs, databases and developer tools. Keep the
# adjacent ports used by dev servers when their preferred port is occupied.
DEV_PORTS = {
    1234, 1313, 1420, 1433, 1521, 19000, 19001, 19002, 24678, 27017, 27018,
    3306, 3333, 35729, 4173, 4200, 4321, 4444, 4500, 4848, 5432, 5433, 5555,
    5601, 5672, 5678, 6006, 6379, 6443, 7000, 7001, 7474, 7687, 7860, 8443,
    8501, 8787, 8888, 8983, 9090, 9091, 9200, 9229, 9333, 9876, 9999,
    11211, 11434, 15672, 50051, 54321, 54322, 54323,
}
DEV_RANGES = ((3000, 3020), (4000, 4010), (5000, 5020), (5173, 5190),
              (8000, 8010), (8080, 8090), (9000, 9010))


def development_port(port):
    return port in DEV_PORTS or any(start <= port <= end for start,end in DEV_RANGES)


@dataclass(frozen=True, order=True)
class Endpoint:
    port: int
    protocol: str
    host: str

    def __str__(self):
        return f"{self.host}:{self.port} {self.protocol}"


@dataclass(frozen=True)
class Owner:
    name: str
    pid: int
    start: int | None = None
    uid: int | None = None


def process_owner(name, pid):
    proc = Path("/proc") / str(pid)
    try:
        # Field 2 (comm) may itself contain spaces and closing parentheses.
        stat = (proc / "stat").read_text(errors="replace")
        comm, _, fields = stat.rpartition(")")
        if comm.partition("(")[2] == name:
            return Owner(name, pid, int(fields.split()[19]), proc.stat().st_uid)
    except (OSError, ValueError, IndexError):
        pass
    return Owner(name, pid)


@dataclass(frozen=True)
class Listener:
    endpoint: Endpoint
    owners: tuple[Owner, ...] = ()
    unknown: bool = False


def listening_ports():
    result = subprocess.run(["ss", "-H", "-lntup"], capture_output=True, text=True,
                            errors="replace", timeout=4, check=True)
    if "Cannot open" in result.stderr or "Operation not permitted" in result.stderr:
        raise OSError("ss")
    rows = {}
    unknown = set()
    for line in result.stdout.splitlines():
        fields = line.split(None, 6)
        if not fields:
            continue
        if len(fields) < 6 or fields[0] not in ("tcp", "udp"):
            raise ValueError("ss")
        host, _, port = fields[4].rpartition(":")
        if not host or not port.isdecimal():
            raise ValueError("ss")
        endpoint = Endpoint(int(port), fields[0].upper(), host)
        processes = fields[6] if len(fields) > 6 else ""
        names = re.findall(r'\("([^"]+)",pid=(\d+)', processes)
        owners = rows.setdefault(endpoint, {})
        for name, pid in names:
            owners[int(pid)] = name
        if not names or len(names) != processes.count("pid="):
            unknown.add(endpoint)

    # SO_REUSEPORT may produce several lines for one address.
    return [Listener(endpoint, tuple(process_owner(owners[pid], pid) for pid in sorted(owners)),
                     endpoint in unknown)
            for endpoint, owners in sorted(rows.items())]


@dataclass(frozen=True)
class Engine:
    host: str
    id: str
    options: tuple[str, ...] = ()


@dataclass(frozen=True)
class Container:
    id: str
    name: str
    image: str
    status: str
    mapping: str
    engine: Engine | None = None
    auto_remove: bool | None = None
    published: tuple[Endpoint, ...] = ()
    started: str = ""


class Inventory(list):
    """Keep the engine identity even when the last container disappears."""
    def __init__(self, rows, engine):
        super().__init__(rows)
        self.engine = engine


def docker_cli(*args, timeout=5):
    return subprocess.run(["docker", *args], capture_output=True, text=True,
                          errors="replace", timeout=timeout, check=True).stdout.rstrip("\n")


def docker_engine():
    context = os.environ.get("DOCKER_CONTEXT")
    host = os.environ.get("DOCKER_HOST") if not context else None
    if host:
        options = ("--host", host)
    else:
        context = context or docker_cli("context", "show")
        options = ("--context", context)
        host = docker_cli("context", "inspect", context, "--format", "{{.Endpoints.docker.Host}}")
    identity = docker_cli(*options, "info", "--format", "{{.ID}}")
    if not identity or not host or identity == "<no value>":
        raise ValueError("Docker")
    return Engine(host, identity, options)


def publications(ports):
    result = []
    for destination, bindings in (ports or {}).items():
        protocol = destination.split("/")[-1].upper()
        for binding in bindings or []:
            host = binding["HostIp"]
            if ":" in host:
                host = f"[{host}]"
            result.append(Endpoint(int(binding["HostPort"]), protocol, host))
    return tuple(sorted(result))


def containers():
    if not shutil.which("docker"):
        return None
    engine = collect(docker_engine, None)
    options = engine.options if engine else ()
    output = docker_cli(*options, "ps", "--no-trunc", "--format",
                        "{{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}")
    rows = []
    for line in output.splitlines():
        fields = line.split("\t")
        if len(fields) != 5 or not re.fullmatch("[a-f0-9]{64}", fields[0]):
            raise ValueError("Docker")
        rows.append(Container(*fields, engine=engine))
    if engine and rows:
        # Keep ps available even if inspect is denied or a container just exited.
        try:
            details = docker_cli(*options, "inspect", "--type", "container", "--format",
                                 "{{.Id}}\t{{.State.StartedAt}}\t{{.HostConfig.AutoRemove}}\t"
                                 "{{json .NetworkSettings.Ports}}", *(row.id for row in rows))
            by_id = {}
            for line in details.splitlines():
                identity, started, remove, ports = line.split("\t")
                if remove in ("true", "false") and started:
                    by_id[identity] = dict(started=started, auto_remove=remove == "true",
                                           published=publications(json.loads(ports)))
            rows = [replace(row, **by_id.get(row.id, {})) for row in rows]
        except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
            pass
    return Inventory(rows, engine)


def publisher(listener, docker):
    if not isinstance(docker, list) or len(listener.owners) > 1 or (listener.unknown and listener.owners):
        return None
    if any(o.name not in ("docker-proxy", "rootlesskit") or o.pid == os.getpid()
           for o in listener.owners):
        return None
    matches = [row for row in docker if row.engine and row.engine.host.startswith("unix://")
               and listener.endpoint in row.published]
    return matches[0] if len(matches) == 1 else None


def collect(fn, message):
    try:
        return fn()
    except (OSError, ValueError, subprocess.SubprocessError):
        return message


CHANGED = "El destino o sus puertos han cambiado. Vuelve a seleccionarlo."
AMBIGUOUS = "No se identifica un único responsable."
PROTECTED = "No se puede verificar el contenedor de Docker."
PERMISSION = "Permiso denegado."
UNVERIFIED = "No se pudo verificar la parada."


class StopError(Exception):
    pass


def process_reason(listener):
    if any(owner.pid == os.getpid() for owner in listener.owners):
        return "Esta instancia de Trama."
    if listener.unknown or len(listener.owners) != 1:
        return AMBIGUOUS
    owner = listener.owners[0]
    if owner.name.startswith(("docker", "containerd", "rootlesskit", "vpnkit", "slirp4netns")):
        return PROTECTED
    if (owner.pid <= 1 or owner.start is None or owner.uid is None
            or not hasattr(os, "pidfd_open") or not hasattr(signal, "pidfd_send_signal")):
        return "No se puede verificar la identidad del proceso."
    if owner.uid != os.geteuid():
        return PERMISSION
    return ""


def process_scope(ports, owner):
    return tuple(sorted(row.endpoint for row in ports if owner in row.owners))


def target_key(target):
    if isinstance(target, Container):
        return target.engine.id if target.engine else None, target.id
    return target.pid, target.start


def resolve(row, docker):
    if isinstance(row, Listener) and any(owner.pid == os.getpid() for owner in row.owners):
        return None, "Esta instancia de Trama."
    container = row if isinstance(row, Container) else publisher(row, docker)
    if container:
        if not container.engine or container.auto_remove is None or not container.started:
            return None, PROTECTED
        return container, ""
    if isinstance(docker, list) and any(c.engine and c.engine.host.startswith("unix://")
                                       and row.endpoint in c.published for c in docker):
        return None, AMBIGUOUS
    if reason := process_reason(row):
        return None, reason
    return row.owners[0], ""


@dataclass
class StopRequest:
    target: Owner | Container
    listener: Listener | None
    scope: tuple[Endpoint, ...]
    fd: int | None = None

    @property
    def key(self):
        return target_key(self.target)

    @classmethod
    def prepare(cls, row, ports, docker):
        owner, reason = resolve(row, docker)
        if reason:
            raise StopError(reason)
        if isinstance(owner, Container):
            return cls(owner, row if isinstance(row, Listener) else None, owner.published)
        request = cls(owner, row, process_scope(ports, owner))
        request.fd = os.pidfd_open(owner.pid)
        try:
            request.check_owner()
        except BaseException:
            request.close()
            raise
        return request

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def check_owner(self):
        owner = self.target
        if self.fd is None or process_owner(owner.name, owner.pid) != owner:
            raise StopError(CHANGED)

    def stop_container(self):
        target = self.target
        rows = containers()
        # The uptime string changes between readings, even for the same run.
        current = next((row for row in rows or [] if row.id == target.id), None)
        if not current or replace(current, status=target.status) != target:
            raise StopError(CHANGED)
        if self.listener:
            if self.listener not in listening_ports() or publisher(self.listener, rows) != current:
                raise StopError(CHANGED)
        if docker_engine() != target.engine:
            raise StopError(CHANGED)
        docker_cli(*target.engine.options, "stop", target.id, timeout=15)

    def send(self):
        if isinstance(self.target, Container):
            self.stop_container()
            return
        try:
            ports = listening_ports()
            if (self.listener not in ports or process_reason(self.listener)
                    or process_scope(ports, self.target) != self.scope):
                raise StopError(CHANGED)
            self.check_owner()
            signal.pidfd_send_signal(self.fd, signal.SIGTERM)
        finally:
            self.close()

    def execute(self):
        try:
            self.send()
        except StopError as error:
            return str(error)
        except PermissionError:
            return PERMISSION
        except ProcessLookupError:
            return CHANGED
        except subprocess.CalledProcessError as error:
            if "denied" in (error.stderr or "").lower():
                return PERMISSION
            return "Falló la solicitud de parada."
        except (OSError, ValueError, subprocess.SubprocessError):
            return UNVERIFIED
        # Allow graceful shutdown without repeating the signal. The final
        # refresh verifies each source even if this intermediate read fails.
        if self.listener:
            deadline = monotonic() + 2
            while monotonic() < deadline:
                ports = collect(listening_ports, None)
                if ports is None or not occupied(self.listener.endpoint, ports):
                    break
                sleep(.2)
        return ""

    def result(self, ports, docker):
        messages = []
        if isinstance(self.target, Container):
            if getattr(docker, "engine", None) != self.target.engine:
                messages.append(UNVERIFIED)
            elif any(row.id == self.target.id for row in docker):
                messages.append("El contenedor sigue activo.")
            else:
                messages.append("Contenedor detenido.")
        if self.listener:
            if not isinstance(ports, list):
                messages.append("No se pudo verificar el puerto.")
            elif occupied(self.listener.endpoint, ports):
                messages.append("El puerto sigue ocupado.")
            else:
                messages.append("Puerto libre.")
        return messages


def occupied(endpoint, ports):
    for row in ports:
        other = row.endpoint
        if other.port != endpoint.port or other.protocol != endpoint.protocol:
            continue
        if other.host == endpoint.host or "*" in (endpoint.host, other.host):
            return True
        if other.host.startswith("[") == endpoint.host.startswith("["):
            if {other.host, endpoint.host} & {"0.0.0.0", "[::]"}:
                return True
    return False
