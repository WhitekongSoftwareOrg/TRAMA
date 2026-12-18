from contextlib import closing
import shutil
import fcntl
import os
import pty
import select
import sqlite3
import struct
import subprocess
import tempfile
import termios
import time
import unittest
from pathlib import Path

from migration.reference import ROOT


class Startup(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT)))
        self.command = ROOT / "target/debug/trama"
        self.env = dict(TRAMA_DESKTOP=os.getenv("TRAMA_DESKTOP", "gpui"), HOME=str(self.home), XDG_DATA_HOME=str(self.home / "data"),
                        PATH=f"{self.command.parent}:/usr/bin", TERM="xterm-256color",
                        LANG="C.UTF-8", LD_LIBRARY_PATH=os.getenv("LD_LIBRARY_PATH", ""))
        self.cwd = self.home / "proyecto"
        self.cwd.mkdir()

    def check_project(self):
        with closing(sqlite3.connect(self.home / "data/trama/trama.db")) as db:
            self.assertEqual(db.execute("select * from projects").fetchall(), [(str(self.cwd),)])
            db.execute("delete from projects")
            db.commit()

    def test_terminal(self):
        for args in ([], ["--terminal"]):
            env = self.env.copy()
            if args:
                env.update(DISPLAY=":invalid")
            master, slave = pty.openpty()
            self.addCleanup(os.close, master)
            self.addCleanup(os.close, slave)
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 32, 116, 0, 0))
            initial = termios.tcgetattr(slave)
            child = subprocess.Popen([self.command, *args], env=env, cwd=self.cwd,
                                     stdin=slave, stdout=slave, stderr=slave)
            try:
                output = bytearray()
                deadline = time.monotonic() + 8
                sent = False
                while time.monotonic() < deadline and child.poll() is None:
                    if select.select([master], [], [], .1)[0]:
                        output.extend(os.read(master, 65536))
                    if not sent and b"github.com/bas3line/ascii" in output:
                        os.write(master, b"a\r\x1b[21~")
                        sent = True
                self.assertEqual(child.poll(), 0, output[-500:])
                while select.select([master], [], [], .01)[0]:
                    output.extend(os.read(master, 65536))
                self.assertNotIn(b"NoMatches:", output)
                for mode in (b"1000", b"1006", b"2004"):
                    prefix = b"\x1b[?" + mode
                    self.assertIn(prefix + b"h", output)
                    self.assertGreater(output.rfind(prefix + b"l"), output.rfind(prefix + b"h"))
                self.assertIn(b"\x1b]11;#", output)
                self.assertGreater(output.rfind(b"\x1b]111\a"), output.rfind(b"\x1b]11;#"))
                self.assertEqual(termios.tcgetattr(slave), initial)
                self.check_project()
            finally:
                if child.poll() is None:
                    child.kill()
                child.wait()

    def test_window(self):
        self.env.update(DISPLAY=os.environ["DISPLAY"], XAUTHORITY=os.environ["XAUTHORITY"],
                        GDK_BACKEND="x11", GSK_RENDERER="cairo", GTK_A11Y="none")
        for cmd in ([self.command], [self.command, "--desktop"],
                    ["gio", "launch", ROOT / "desktop/trama.desktop"]):
            child = subprocess.Popen(cmd, cwd=self.cwd, env=self.env)
            try:
                def xdo(*args):
                    return subprocess.check_output([shutil.which("xdotool"), *args], timeout=8, env=self.env)
                wid = xdo("search", "--sync", "--onlyvisible", "--name", "^Trama$").splitlines()[0]
                xdo("windowfocus", wid)
                xdo("key", "F1", "Return", "F10")
                self.assertEqual(child.wait(timeout=5), 0)
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    if subprocess.run([shutil.which("xdotool"), "getwindowname", wid], env=self.env,
                                      capture_output=True).returncode:
                        break
                    time.sleep(.05)
                else:
                    self.fail("La ventana sigue abierta")
                self.check_project()
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
