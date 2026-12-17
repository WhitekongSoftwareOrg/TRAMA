"""Read-only local service information. Only queried while the panel is visible."""
import asyncio
import re
import shutil
import subprocess
from time import monotonic

from rich.text import Text
from textual import work
from textual.containers import VerticalScroll
from textual.widgets import Static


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


def listening_ports():
    result = subprocess.run(["ss", "-H", "-lntup"], capture_output=True, text=True,
                            errors="replace", timeout=4, check=True)
    if "Cannot open" in result.stderr or "Operation not permitted" in result.stderr:
        raise OSError("ss")
    rows = []
    for line in result.stdout.splitlines():
        fields = line.split(None, 6)
        if len(fields) < 6:
            continue
        host, _, port = fields[4].rpartition(":")
        if not port.isdecimal():
            continue
        names = re.findall(r'\("([^"]+)",pid=(\d+)', fields[6] if len(fields) > 6 else "")
        rows.append((int(port), fields[0].upper(), host, ", ".join(dict.fromkeys(n for n, pid in names))))
    return sorted(rows)


def containers():
    if not shutil.which("docker"):
        return None
    result = subprocess.run(["docker", "ps", "--format", "{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"],
                            capture_output=True, text=True, errors="replace", timeout=5, check=True)
    return [fields for line in result.stdout.splitlines()
            if len(fields := line.split("\t", 3)) == 4]


def collect(fn, message):
    try:
        return fn()
    except (OSError, subprocess.SubprocessError):
        return message


class Services(VerticalScroll):
    next_read = 0
    reading = False
    all_ports = False
    snapshot = None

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
        yield Static("…", id="docker-data", markup=False)
        yield Static("", id="port-data", markup=False)

    def check(self, force=False):
        if self.reading or (not force and monotonic() < self.next_read):
            return
        self.reading = True
        self.next_read = monotonic() + 5
        self.refresh_data()

    @work
    async def refresh_data(self):
        try:
            ports, docker = await asyncio.gather(
                asyncio.to_thread(collect, listening_ports, "No se pudieron leer los puertos con ss."),
                asyncio.to_thread(collect, containers, "Docker no disponible. Revisa el servicio y los permisos."))
            self.render_data(ports, docker)
        finally:
            self.reading = False

    def render_data(self, ports, docker):
        self.snapshot = ports, docker
        if not self.all_ports and isinstance(ports, list):
            ports = [row for row in ports if development_port(row[0])]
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
        if isinstance(docker, list):
            for name, image, status, mapping in docker:
                info.append("\n● " + name, c["success"])
                info.append("\n" + image + "\n" + status + "\n", c["muted"])
                if mapping:
                    info.append(mapping + "\n", c["foreground"])
        listing = block(tr("Puertos locales"), ports, "Sin puertos en escucha" if self.all_ports
                        else "Sin puertos de desarrollo. Pulsa Todos para ver el resto.")
        if isinstance(ports, list):
            for port, protocol, host, process in ports:
                listing.append(f"\n{port} ", c["accent"])
                listing.append(protocol + "  " + host, c["muted"])
                if process:
                    listing.append("\n" + process, c["foreground"])
                listing.append("\n")
        self.query_one("#docker-data").update(info)
        self.query_one("#port-data").update(listing)
