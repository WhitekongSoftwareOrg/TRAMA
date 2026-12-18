"""Prueba del paquete con lista cerrada de ejecutables y un perfil nuevo."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import pty
import select
import shutil
import struct
import subprocess
import termios
import time

from websockets.sync.client import connect


def check(package, directory):
    home = directory / "clean"
    home.mkdir()
    env = dict(HOME="/home/test", PATH="/usr/bin", DISPLAY=os.environ["DISPLAY"],
               XAUTHORITY="/auth", TERM="xterm-256color", LANG="C.UTF-8")
    passwd=directory / "passwd"
    passwd.write_text(f"test:x:{os.getuid()}:{os.getgid()}::/home/test:/bin/sh\n")
    group=directory / "group"
    group.write_text(f"test:x:{os.getgid()}:test\n")
    box = [shutil.which("bwrap"), "--unshare-user", "--ro-bind", passwd, "/etc/passwd",
           "--ro-bind", group, "/etc/group", "--die-with-parent", "--unshare-pid", "--unshare-ipc",
           "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
           "--ro-bind", "/tmp/.X11-unix", "/tmp/.X11-unix",
           "--ro-bind", os.environ["XAUTHORITY"], "/auth",
           "--ro-bind", "/usr/lib", "/usr/lib", "--symlink", "usr/lib", "/lib64",
           "--symlink", "usr/lib", "/lib", "--symlink", "usr/bin", "/bin",
           "--ro-bind", package, "/app", "--bind", home, "/home/test", "--chdir", "/home/test"]
    for folder in ("/usr/share/fonts", "/usr/share/vulkan", "/usr/share/glvnd",
                   "/usr/share/X11", "/usr/share/terminfo", "/etc/fonts", "/etc/hosts",
                   "/etc/ld.so.cache", "/usr/share/fontconfig"):
        if Path(folder).exists():
            box.extend(["--ro-bind", folder, folder])
    for folder in Path("/usr/lib").glob("python*"):
        if folder.is_dir():
            box.extend(["--tmpfs", folder])
    for name in "env bash sh dirname realpath git tmux node fc-list".split():
        path = "/usr/bin/" + name
        box.extend(["--ro-bind", path, path])

    def output(*args, payload=""):
        return subprocess.check_output([*box, "/app/trama", *args], env=env,
                                       timeout=15, text=True, input=payload)
    assert output("--version").startswith("Trama ")
    assert json.loads(output("agent", "help"))["status"] == "succeeded"
    assert json.loads(output("mcp", payload='{"jsonrpc":"2.0","id":1,"method":"ping"}\n'))["id"] == 1

    @contextmanager
    def launch(mode, **kwargs):
        proc = subprocess.Popen([*box, "/app/trama", mode], env=env, **kwargs)
        try:
            yield proc
            assert proc.wait(timeout=8) == 0
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()

    master, slave = pty.openpty()
    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 32, 116, 0, 0))
        with launch("--terminal", stdin=slave, stdout=slave, stderr=slave) as proc:
            deadline = time.monotonic() + 8
            data = bytearray()
            while time.monotonic() < deadline and proc.poll() is None:
                if select.select([master], [], [], .1)[0]:
                    data.extend(os.read(master, 65536))
                if b"github.com/bas3line/ascii" in data:
                    break
            assert b"github.com/bas3line/ascii" in data, data[-450:]
            os.write(master, b"\x1b[21~")
    finally:
        os.close(master)
        os.close(slave)

    def xdo(*args):
        return subprocess.check_output(["xdotool", *args], text=True, timeout=10).strip()
    with launch("--desktop") as proc:
        win = xdo("search", "--sync", "--onlyvisible", "--name", "^Trama$")
        xdo("windowfocus", win)
        pids = [proc.pid]
        processes = []
        for pid in pids:
            root = Path("/proc") / str(pid)
            try:
                processes.append((root / "exe").readlink().name)
                pids.extend(map(int, (root / f"task/{pid}/children").read_text().split()))
            except FileNotFoundError:
                continue
        assert "trama" in processes and set(processes) <= {"bwrap", "trama", "fc-list", "git", "tmux"}, processes
        pid = pids[processes.index("trama")]
        inodes = set()
        for fd in Path(f"/proc/{pid}/fd").iterdir():
            try:
                inodes.add(os.readlink(fd))
            except FileNotFoundError:
                continue
        ports = [int(cols[1].split(":")[1], 16) for line in Path("/proc/net/tcp").read_text().splitlines()[1:]
                 if (cols := line.split())[3] == "0A" and "socket:[" + cols[9] + "]" in inodes]
        assert len(ports) == 1, ports
        host = f"localhost:{ports[0]}"
        with connect(f"ws://{host}/view", origin=f"http://{host}", proxy=None, close_timeout=1) as ws:
            ws.send('{"request":true}')
            assert "request" in json.loads(ws.recv(timeout=3))
            time.sleep(.65)
            xdo("key", "ctrl+Return")
            assert "resume" in json.loads(ws.recv(timeout=3))
            assert "Trama" in ws.recv(timeout=3)
        xdo("key", "F10")
        print("Procesos del escritorio en el entorno aislado", processes)
