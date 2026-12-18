import fcntl
import hashlib
import json
import os
from pathlib import Path
import pty
import select
import shutil
import struct
import subprocess
import tempfile
import termios
import time
import unittest

from migration.reference import ROOT


class Shell(unittest.TestCase):
    def test_resume(self):
        self.resume("es")

    def test_resume_english(self):
        self.resume("en")

    def resume(self, language):
        home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT, prefix=".sh-")))
        data = home / "data"
        settings = data / "trama/settings.json"
        if language == "en":
            settings.parent.mkdir(parents=True)
            settings.write_text(json.dumps({"language": language, "shell_layout": "bottom",
                                            "font_size": 10, "font": "auto"}))
        server = "trama-" + hashlib.sha256(os.fsencode(data / "trama")).hexdigest()[:12]
        env = dict(TRAMA_DESKTOP=os.getenv("TRAMA_DESKTOP", "gpui"), HOME=str(home), XDG_DATA_HOME=str(data), TRAMA_MUX_DIR=str(home),
                   TERM="xterm-256color", HISTFILE="/dev/null", SHELL="/bin/sh", LANG="C.UTF-8",
                   PATH=f"{Path(shutil.which('xclip')).parent}:/usr/bin",
                   LD_LIBRARY_PATH=os.getenv("LD_LIBRARY_PATH", ""),
                   DISPLAY=os.environ["DISPLAY"], XAUTHORITY=os.environ["XAUTHORITY"],
                   GDK_BACKEND="x11", GSK_RENDERER="cairo", GTK_A11Y="none")
        binary = ROOT / "target/debug/trama"
        def run(*cmd, **kwargs):
            return subprocess.check_output(cmd, env=env, cwd=home, timeout=6, **kwargs)
        def xdo(*args):
            return run(shutil.which("xdotool"), *args)
        def mux(*args):
            return run(binary, "--mux-ctl", server, *args)
        def wait(predicate):
            deadline = time.monotonic() + 6
            while time.monotonic() < deadline:
                if predicate():
                    return
                time.sleep(.05)
            self.fail("No se observó el efecto esperado")
        def process(*args, **kwargs):
            child = subprocess.Popen([binary, *args], env=env, cwd=home, **kwargs)
            self.addCleanup(child.wait)
            self.addCleanup(child.kill)
            return child
        self.addCleanup(subprocess.run, [binary, "--mux-ctl", server, "kill-server"], env=env, check=False)
        gui = process("--desktop")
        wid = xdo("search", "--sync", "--onlyvisible", "--name", "^Trama$").splitlines()[0]
        xdo("windowfocus", wid)
        xdo("key", "F1", "Return", "F5")
        def attached():
            try:
                return mux("clients").strip()
            except subprocess.CalledProcessError:
                return False
        wait(attached)
        def pane(field):
            panes = json.loads(mux("panes"))
            key = {"pane_pid": "pid", "pane_width": "cols", "name": "name"}[field]
            return str(panes[0][key]).encode()
        pid = pane("pane_pid")
        width = pane("pane_width")
        xdo("windowsize", wid, "780", "520")
        wait(lambda: pane("pane_width") != width)
        text = "printf 'único' >> comprobación"
        subprocess.run(["xclip", "-selection", "clipboard"], input=text.encode(), env=env, check=True)
        xdo("key", "ctrl+v")
        session_name = pane("name").decode()
        wait(lambda: "único".encode() in mux("capture", session_name))
        result = home / "comprobación"
        self.assertFalse(result.exists())
        xdo("key", "Return")
        wait(result.exists)
        self.assertEqual(result.read_text(), "único")
        xdo("key", "F2")
        wait(lambda: not attached())
        xdo("key", "F5")
        wait(attached)
        self.assertEqual(pane("pane_pid"), pid)
        client = attached()
        xdo("key", "F5", "F5")
        wait(lambda: (new := attached()) and new != client)
        self.assertEqual(pane("pane_pid"), pid)
        xdo("key", "F10")
        self.assertEqual(gui.wait(timeout=5), 0)
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 32, 116, 0, 0))
        tui = process("--terminal", stdin=slave, stdout=slave, stderr=slave)
        def drain():
            if select.select([master], [], [], .05)[0]:
                return os.read(master, 65536)
        wait(drain)
        os.write(master, b"\r\x1b[15~\x1b[200~" + text.encode() + b"\x1b[201~\r")
        def repeated():
            drain()
            return result.read_text() == "únicoúnico"
        wait(repeated)
        self.assertEqual(pane("pane_pid"), pid)
        self.assertEqual(pane("pane_width"), b"116")
        os.write(master, b"\x1b[21~")
        wait(lambda: tui.poll() is not None or (drain() and False))
        self.assertEqual(tui.returncode, 0)
        self.assertEqual(pane("pane_pid"), pid)
        self.assertEqual(len(mux("ls").splitlines()), 1)
