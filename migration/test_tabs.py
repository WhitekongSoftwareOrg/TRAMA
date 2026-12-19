"""Selector de carpetas y navegación entre proyectos Rust."""
from contextlib import closing
import fcntl
import json
import os
from pathlib import Path
import pty
import select
import shutil
import sqlite3
import struct
import subprocess
import tempfile
import termios
import time
import unittest

from migration.reference import ROOT


class Tabs(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT)))
        self.command = ROOT / "target/debug/trama"
        self.env = dict(TRAMA_DESKTOP=os.getenv("TRAMA_DESKTOP", "gpui"), HOME=str(self.home), XDG_DATA_HOME=str(self.home / "data"),
                        PATH="/usr/bin", TERM="xterm-256color", LANG="C.UTF-8",
                        LD_LIBRARY_PATH=os.getenv("LD_LIBRARY_PATH", ""))
        self.cwd = self.home / "repos"
        self.first = self.cwd / "grupo" / "Lumbre"
        self.second = self.cwd / "Brisa"
        for folder in (self.first, self.second):
            change = folder / "openspec/changes/azul"
            change.mkdir(parents=True)
            (change / "proposal.md").write_text("AAAAA" if folder == self.first else "BBBBB")
            (change / "design.md").write_text("XXXXX" if folder == self.first else "YYYYY")

    def verify_projects(self, reopened=False):
        with closing(sqlite3.connect(self.home / "data/trama/trama.db")) as db:
            rows = db.execute("SELECT path FROM projects ORDER BY rowid").fetchall()
            expected = [(str(self.first),), (str(self.second),)]
            self.assertEqual(rows, expected[::-1] if reopened else expected)

    def wait_for_tabs(self,win):
        for _ in range(45):
            if bytes.fromhex("60adff") in subprocess.check_output(["import","-window",win,"-crop","30x3+330+52","-depth","8","rgb:-"]):
                return
            time.sleep(.08)
        self.fail("No se dibujó la pestaña activa")

    def desktop(self):
        self.env.update(DISPLAY=os.environ["DISPLAY"], XAUTHORITY=os.environ["XAUTHORITY"],
                        GDK_BACKEND="x11", GSK_RENDERER="cairo", GTK_A11Y="none")
        child = subprocess.Popen([self.command, "--desktop"], cwd=self.cwd, env=self.env)
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)

        def xdo(*args):
            return subprocess.check_output([shutil.which("xdotool"), *args], env=self.env,
                                           text=True, timeout=6).strip()

        win = xdo("search", "--sync", "--onlyvisible", "--name", "^Trama$")
        xdo("windowfocus", win)

        def title(expected):
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                if xdo("getwindowname", win) == expected:
                    return
                time.sleep(.04)
            self.assertEqual(xdo("getwindowname", win), expected)

        return child, xdo, win, title

    def test_clone(self):
        source = self.home / "Fuente.git"
        dest = self.cwd / "Fuente"
        subprocess.run(["git", "init", "--bare", "-q", source], check=True, env=self.env)
        child, xdo, win, title = self.desktop()
        xdo("key", "ctrl+shift+o")
        dialog = xdo("search", "--sync", "--onlyvisible", "--name", "^Clonar repositorio$")
        xdo("windowfocus", dialog)
        subprocess.run([shutil.which("xclip"), "-selection", "clipboard"],
                       input=source.as_uri().encode(), env=self.env, check=True)
        xdo("key", "ctrl+v")
        time.sleep(.2)
        self.assertFalse(dest.exists())
        xdo("key", "Return")
        title("Fuente — Trama")
        self.assertTrue((dest / ".git").is_dir())
        xdo("windowfocus", win)
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_desktop_settings(self):
        path = self.home / "data/trama/settings.json"
        child, xdo, win, title = self.desktop()
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")

        def settings(label):
            xdo("windowfocus", win)
            xdo("key", "F9")
            dialog = xdo("search", "--sync", "--onlyvisible", "--name", f"^{label}$")
            xdo("windowfocus", dialog)

        settings("Ajustes")
        xdo("key", "space", "Escape")
        self.assertFalse(path.exists())
        settings("Ajustes")
        # Desde el primer botón se recorren tema, acento e idioma.
        if self.env["TRAMA_DESKTOP"] == "gpui":
            xdo("key", "Down", "Down", "space")
        else:
            xdo("key", "Tab", "Tab", "Tab", "Tab", "Tab", "space")
        xdo("search", "--sync", "--onlyvisible", "--name", "^Settings$")
        xdo("key", "ctrl+s")
        self.assertEqual(json.loads(path.read_text())["language"], "en")
        settings("Settings")
        xdo("key", "Escape")
        xdo("windowfocus", win)
        xdo("key", "ctrl+y")
        result = subprocess.check_output([shutil.which("xclip"), "-selection", "clipboard", "-o"],
                                         timeout=3, env=self.env, text=True)
        self.assertEqual(result, "BBBBB")
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_terminal_settings(self):
        path = self.home / "data/trama/settings.json"
        master, slave, child, expect = self.terminal()
        os.write(master, b"\x1b[20~")
        expect(b"Ajustes")
        os.write(master, b"\x1b[C\x1b")
        expect(b"Ctrl+T")
        self.assertFalse(path.exists())
        os.write(master, b"\x1b[20~\t#123ABC\t\x1b[C\t\x1b[C")
        expect(b"panel")
        os.write(master, b"\r")
        expect(b"Projects")
        prefs = json.loads(path.read_text())
        self.assertEqual(prefs["language"], "en")
        self.assertEqual(prefs["accent"], "#123ABC")
        self.assertEqual(prefs["shell_layout"], "bottom")
        os.write(master, b"\x1b[21~")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_preview_copy(self):
        source = "# Reservas\n\n- **Fecha**\n\n```\n  # literal\n```\n"
        (self.second / "openspec/changes/azul/proposal.md").write_text(source)
        child, xdo, win, title = self.desktop()
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")
        xdo("key", "ctrl+y")
        # The X11 clipboard selection changes asynchronously after Ctrl+Y.
        deadline = time.monotonic() + 3
        while True:
            result = subprocess.run([shutil.which("xclip"), "-selection", "clipboard", "-o"],
                                    timeout=3, env=self.env, text=True, capture_output=True)
            if result.returncode == 0 and result.stdout == source:
                break
            if time.monotonic() >= deadline:
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, source)
            time.sleep(.05)
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_notebook(self):
        child, xdo, win, title = self.desktop()
        xdo("type", "GRU")
        xdo("key", "Right")
        xdo("type", "umb")
        xdo("key", "Return")
        title("Lumbre — Trama")
        xdo("key", "ctrl+t")
        title("Trama")
        xdo("type", "../bri")
        xdo("key", "Return")
        title("Brisa — Trama")
        xdo("windowsize", win, "490", "360")
        xdo("key", "F7", "Escape")
        xdo("key", "ctrl+Prior")
        title("Lumbre — Trama")
        xdo("key", "ctrl+Next")
        title("Brisa — Trama")
        xdo("key", "ctrl+t", "Escape")
        title("Brisa — Trama")
        xdo("key", "ctrl+o")
        xdo("type", str(self.first / "openspec/changes/azul"))
        xdo("key", "Return")
        title("Lumbre — Trama")
        xdo("key", "ctrl+w")
        title("Brisa — Trama")
        xdo("key", "ctrl+w")
        title("Trama")
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)
        self.verify_projects()

    def terminal(self):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        child = subprocess.Popen([self.command, "--terminal"], cwd=self.cwd, env=self.env,
                                 stdin=slave, stdout=slave, stderr=slave)
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)

        def expect(text, *also):
            output = bytearray()
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and child.poll() is None:
                if select.select([master], [], [], .1)[0]:
                    output.extend(os.read(master, 65536))
                if text in output and all(item in output for item in also):
                    return
            self.fail(output[:500])

        expect(b"Ctrl+T")
        return master, slave, child, expect

    def web_endpoint(self,child):
        from pathlib import Path
        fds=Path(f"/proc/{child.pid}/fd")
        inodes=set()
        for f in fds.iterdir():
            try: inodes.add(os.readlink(f))
            except FileNotFoundError: pass
        ports=[int(row[1].split(":")[1],16) for line in Path("/proc/net/tcp").read_text().splitlines()[1:]
               if (row:=line.split())[3]=="0A" and "socket:["+row[9]+"]" in inodes]
        self.assertEqual(len(ports),1)
        port=ports[0]
        host=f"localhost:{port}"
        origin="http://"+host
        url="ws://"+host+"/view"
        return host,origin,url

    def web_route(self, view, language):
        from websockets.sync.client import connect
        from websockets.exceptions import ConnectionClosed, InvalidHandshake
        settings = self.home / "data/trama/settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps({"language": language}))
        if view == "terminal":
            master, _, child, expect = self.terminal()
            os.write(master, b"\x14bri\r")
            expect(b"BBBBB")
        else:
            child, xdo, win, title = self.desktop()
            xdo("type", "brisa")
            xdo("key", "Return")
            title("Brisa — Trama")
            if self.env["TRAMA_DESKTOP"]=="gpui":
                self.wait_for_tabs(win)
        host, origin, url = self.web_endpoint(child)
        with self.assertRaises((InvalidHandshake, ConnectionClosed)):
            with connect(url, origin="https://invalid.example", proxy=None, open_timeout=2):
                pass
        for allow in (False, True):
            with connect(url, origin=origin, proxy=None, close_timeout=1) as ws:
                ws.send('{"request":true}')
                request = json.loads(ws.recv(timeout=3))
                self.assertEqual(list(request), ["request"])
                self.assertEqual(len(request["request"]), 8)
                if view == "terminal":
                    expect(request["request"].encode())
                    os.write(master, b"\x19" if allow else b"\x1b")
                else:
                    time.sleep(.65)
                    xdo("key", "ctrl+Return" if allow else "Escape")
                if not allow:
                    with self.assertRaises(ConnectionClosed):
                        ws.recv(timeout=3)
                    continue
                self.assertIn("resume", json.loads(ws.recv(timeout=3)))

                def read_until(marker):
                    deadline = time.monotonic() + 5
                    while time.monotonic() < deadline:
                        frame = json.loads(ws.recv(timeout=max(.1, deadline-time.monotonic())))
                        if marker in str(frame["rows"]):
                            return
                    self.fail(marker)

                read_until("BBBBB")
                ws.send('{"key":"right"}')
                read_until("YYYYY")
                if view == "terminal":
                    expect(b"YYYYY")
                    os.write(master, b"\x1b[D")
                else:
                    xdo("key", "Left")
                read_until("BBBBB")
        if view == "terminal":
            os.write(master, b"\x1b[21~")
        else:
            xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)
        return dict(view=view, language=language, foreign_origin="rejected",
                    manual=["denied", "allowed"], documents=["BBBBB", "YYYYY", "BBBBB"])

    def project_route(self, view, language):
        settings = self.home / "data/trama/settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps({"language": language}))
        nested = self.first / "openspec/changes/azul"
        if view == "terminal":
            master, _, child, expect = self.terminal()

            def send(keys, label):
                os.write(master, keys)
                expect(label)

            send(b"\x1b[20~", b"Settings" if language == "en" else b"Ajustes")
            send(b"\x1b", b"Ctrl+T")
            send(b"\x14" + bytes(nested) + b"\r", b"AAAAA")
            send(b"\x1b[18~", b"openspec")
            send(b"\x1bOQ", b"AAAAA")
            send(b"\x0fbri\r", b"BBBBB")
            send(b"\x1b[5;5~", b"AAAAA")
            send(b"\x1b[6;5~", b"BBBBB")
            send(b"\x14grupo/Lum\r", b"AAAAA")
            send(b"\x17", b"BBBBB")
            send(b"\x17", b"Ctrl+T")
            send(b"\r", b"BBBBB")
            os.write(master, b"\x1b[21~")
        else:
            child, xdo, win, title = self.desktop()
            if self.env["TRAMA_DESKTOP"] == "gpui":
                xdo("key", "ctrl+shift+o")
                title("Clone repository" if language == "en" else "Clonar repositorio")
                xdo("key", "Escape")
                title("Trama")
            else:
                xdo("key", "F9")
                name = "Settings" if language == "en" else "Ajustes"
                dialog = xdo("search", "--sync", "--onlyvisible", "--name", f"^{name}$")
                xdo("windowfocus", dialog)
                xdo("key", "Escape")
                xdo("windowfocus", win)
            for path, label in [(nested, "Lumbre"), (self.second, "Brisa"), (self.first, "Lumbre")]:
                xdo("key", "ctrl+t")
                xdo("type", "--delay", "1", str(path))
                xdo("key", "Return")
                title(f"{label} — Trama")
            xdo("key", "F7", "F2", "ctrl+Next")
            title("Brisa — Trama")
            xdo("key", "ctrl+Prior")
            title("Lumbre — Trama")
            xdo("key", "ctrl+w")
            title("Brisa — Trama")
            xdo("key", "ctrl+w")
            title("Trama")
            xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)
        self.verify_projects()
        return dict(opened=["grupo/Lumbre/openspec/changes/azul", "Brisa", "grupo/Lumbre"],
                    registered=["grupo/Lumbre", "Brisa"], after_close=["Brisa", "Trama"],
                    language=language, view=view, exit=child.returncode)

    def editor_route(self, view, language):
        settings = self.home / "data/trama/settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps({"language": language}))
        if view == "terminal":
            self.editor_terminal(language)
        else:
            self.editor_desktop(language)
        return dict(view=view, language=language, protected_exit="F10, Esc, Ctrl+S",
                    confirmed_discard="Esc, Ctrl+D", external_content_preserved=True)

    def test_editor_desktop(self):
        self.editor_desktop("es")

    def editor_desktop(self, language):
        path = self.second / "openspec/changes/azul/proposal.md"
        child, xdo, win, title = self.desktop()
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")
        if self.env["TRAMA_DESKTOP"]=="gpui":
            self.wait_for_tabs(win)

        def edit():
            xdo("windowfocus", win)
            xdo("key", "ctrl+e")
            name = "Edit Markdown" if language == "en" else "Editar Markdown"
            dialog = xdo("search", "--sync", "--onlyvisible", "--name", f"^{name}$")
            xdo("windowfocus", dialog)
            xdo("key", "ctrl+a")
            xdo("type", "Butacas")
            return dialog

        edit()
        self.assertEqual(path.read_text(), "BBBBB")
        xdo("key", "F10", "Escape", "ctrl+s")
        if os.getenv("TRAMA_DESKTOP", "gpui") == "gpui":
            title("Brisa — Trama")
        self.assertEqual(path.read_text(), "Butacas")
        edit()
        xdo("type", " extra")
        path.write_text("# Externo")
        time.sleep(1.6)
        xdo("key", "ctrl+s")
        self.assertEqual(path.read_text(), "# Externo")
        xdo("key", "ctrl+a", "ctrl+c")

        def expect_clipboard(expected):
            # X11 publica la selección después de procesar el atajo en GPUI.
            deadline = time.monotonic() + 3
            while True:
                result = subprocess.run([shutil.which("xclip"), "-selection", "clipboard", "-o"],
                                        timeout=3, env=self.env, text=True, capture_output=True)
                if result.returncode == 0 and result.stdout == expected:
                    return
                if time.monotonic() >= deadline:
                    self.fail(f"Portapapeles inesperado: {result.stderr or result.stdout!r}")
                time.sleep(.04)

        expect_clipboard("Butacas extra")
        xdo("key", "Escape", "ctrl+d")
        if os.getenv("TRAMA_DESKTOP", "gpui") == "gpui":
            title("Brisa — Trama")
        xdo("windowfocus", win)
        xdo("key", "ctrl+y")
        expect_clipboard("# Externo")
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_editor_terminal(self):
        self.editor_terminal("es")

    def editor_terminal(self, language):
        path = self.second / "openspec/changes/azul/design.md"
        master, _, child, expect = self.terminal()
        os.write(master, b"\x14bri\r\x1b[C")
        expect(b"YYYYY")
        os.write(master, b"\x05")
        expect(b"Save" if language == "en" else b"Guardar")
        os.write(master, b"\x01m\r\x1b[200~    prueba\x1b[201~\x1b[21~")
        expect(b"Discard" if language == "en" else b"Descartar")
        self.assertEqual(path.read_text(), "YYYYY")
        os.write(master, b"\x1b")
        expect(b"Save" if language == "en" else b"Guardar")
        os.write(master, b"\x13")
        expect(b"design.md")
        self.assertEqual(path.read_text(), "m\n    prueba")
        os.write(master, b"\x05")
        expect(b"Save" if language == "en" else b"Guardar")
        os.write(master, b"\x01texto")
        path.write_text("# CAMBIO")
        time.sleep(1.6)
        os.write(master, b"\x13")
        expect(b"draft" if language == "en" else b"borrador")
        self.assertEqual(path.read_text(), "# CAMBIO")
        os.write(master, b"\x1b")
        expect(b"Discard" if language == "en" else b"Descartar")
        os.write(master, b"\x04")
        expect(b"CAMBIO")
        os.write(master, b"\x1b[21~")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_delete_desktop(self):
        folder = self.second / "openspec/changes/azul"
        child, xdo, win, title = self.desktop()
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")

        def prompt():
            xdo("windowfocus", win)
            xdo("key", "ctrl+Delete")
            if self.env["TRAMA_DESKTOP"] == "gpui":
                settings = t_settings.read_text() if (t_settings := self.home / "data/trama/settings.json").exists() else "{}"
                title("Confirm deletion" if json.loads(settings).get("language") == "en" else "Confirmar borrado")
                return
            for _ in range(60):
                windows = xdo("search", "--onlyvisible", "--pid", str(child.pid))
                dialog = set(windows.splitlines()) - {win}
                if dialog:
                    xdo("windowfocus", dialog.pop())
                    return
                time.sleep(.04)
            self.fail("No apareció la confirmación")

        prompt()
        xdo("key", "Return")
        self.assertTrue(folder.exists())
        prompt()
        (folder / "design.md").write_text("Externo")
        xdo("key", "Right" if self.env["TRAMA_DESKTOP"] == "gpui" else "Tab", "Return")
        self.assertEqual((folder / "design.md").read_text(), "Externo")
        prompt()
        xdo("key", "Right" if self.env["TRAMA_DESKTOP"] == "gpui" else "Tab", "Return")
        for _ in range(60):
            if not folder.exists():
                break
            time.sleep(.04)
        self.assertFalse(folder.exists())
        self.assertTrue((self.first / "openspec/changes/azul").is_dir())
        xdo("windowfocus", win)
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def delete_route(self, view, language):
        settings = self.home / "data/trama/settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps({"language": language}))
        if view == "terminal":
            self.delete_terminal(language)
        else:
            self.test_delete_desktop()
        return dict(view=view, language=language, default_cancel=True, stale_rejected=True,
                    confirmed_removal=True, other_copy_preserved=True)

    def test_delete_prompt(self):
        self.delete_terminal("es")

    def delete_terminal(self, language):
        path = self.second / "openspec/changes/azul"
        master, _, child, expect = self.terminal()
        os.write(master, b"\x14bri\r")
        expect(b"BBBBB")
        os.write(master, b"\x1b[3~")
        expect(b"Confirmar" if language == "es" else b"Confirm deletion")
        os.write(master, b"\r")
        expect(b"BBBBB")
        self.assertTrue(path.is_dir())
        os.write(master, b"\x1b[3~")
        expect(b"Confirmar" if language == "es" else b"Confirm deletion")
        (path / "new").write_text("extra")
        os.write(master, b"\t\r")
        expect(b"Revisa" if language == "es" else b"Review")
        self.assertEqual((path / "new").read_text(), "extra")
        os.write(master, b"\x1b[3~")
        expect(b"Confirmar" if language == "es" else b"Confirm deletion")
        os.write(master, b"\t\r")
        expect(b"Eliminado" if language == "es" else b"Deleted")
        self.assertFalse(path.exists())
        self.assertTrue((self.first / "openspec/changes/azul").is_dir())
        os.write(master, b"\x1b[21~")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_archive_fixture(self):
        from tests.test_trama import imported_change
        isolated = self.cwd / "Ensayo"
        folder, current = imported_change(isolated)
        delta = folder / "specs/informes/spec.md"
        valid = delta.read_text()
        original = current.read_bytes()
        delta.write_text(valid.replace("Exportar", "Ausente"))
        self.env.update(PATH=f"{ROOT}/node_modules/.bin:/usr/bin", TMPDIR=str(self.home))
        master, _, child, expect = self.terminal()
        os.write(master, b"\x14ensayo\r\t")
        expect(b"Ctrl+K")
        os.write(master, b"\x0b")
        expect(b"completar")
        self.assertTrue(folder.is_dir())
        self.assertEqual(current.read_bytes(), original)
        self.assertFalse((isolated / "openspec/specs/datos").exists())
        delta.write_text(valid)
        os.write(master, b"\x0b\x0b")
        expect(b"Archivado", b"datos/lista", b"Vigente")
        self.assertFalse(folder.exists())
        self.assertEqual(len(list((folder.parent / "archive").glob("*-exportar"))), 1)
        self.assertIn("JSON", current.read_text())
        self.assertIn("Histórico", current.read_text())
        self.assertTrue((isolated / "openspec/specs/datos/lista/spec.md").is_file())
        os.write(master, b"\x1b[21~")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_live_reader(self):
        child, xdo, win, title = self.desktop()
        xdo("type", "brisa")
        xdo("key", "Return")
        title("Brisa — Trama")
        changes = self.second / "openspec/changes"
        (changes / "alba").mkdir()
        (changes / "alba/proposal.md").write_text("OTRO")
        (changes / "azul/proposal.md").write_text("# Actualizado")
        deadline = time.monotonic() + 5
        text = None
        while time.monotonic() < deadline:
            xdo("key", "ctrl+y")
            selection = subprocess.run([shutil.which("xclip"), "-selection", "clipboard", "-o"],
                                       timeout=3, env=self.env, text=True, capture_output=True)
            if selection.returncode:
                self.assertIn("target STRING not available", selection.stderr)
                time.sleep(.05)
                continue
            text = selection.stdout
            if text == "# Actualizado":
                break
            self.assertEqual(text, "BBBBB")
            time.sleep(.15)
        self.assertEqual(text, "# Actualizado")
        xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_live_terminal(self):
        master, _, child, expect = self.terminal()
        os.write(master, b"\x14bri\r\x1b[C")
        expect(b"YYYYY")
        change = self.second / "openspec/changes/azul"
        (change / "design.md").write_text("# Actualizado")
        expect(b"Actualizado")
        os.write(master, b"\t\t\t")
        expect(b"BBBBB")
        (change / "tasks.md").write_text("- [x] listo")
        expect(b"pendientes.")
        os.write(master, b"\x1b[21~")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_terminal_catalog(self):
        for i in range(1, 202):
            folder = self.second / "openspec/specs" / f"tema-{i:03}"
            folder.mkdir(parents=True)
            (folder / "spec.md").write_text(f"# Lector{i:03}X")
        master, slave, child, expect = self.terminal()
        os.write(master, b"\x1b[<0;79;2Mbri\r")
        expect(b"BBBBB")
        # Borde de la pestaña Vigentes en una terminal de 80 columnas.
        os.write(master, b"\x1b[<0;29;5M")
        expect(b"Lector001X")
        os.write(master, b"\x1b[F")
        expect(b"Siguiente")
        os.write(master, b"\x1b[B\r")
        expect(b"Anterior")
        os.write(master, b"\x1b[F")
        expect(b"Siguiente")
        os.write(master, b"\x1b[B\r")
        expect(b"tema-201")
        os.write(master, b"\x1b[17~")
        expect(b"Lector201X")
        os.write(master, b"\x1bOQ")
        expect(b"Anterior")
        os.write(master, b"/\x1b[200~ausente\x1b[201~")
        expect(b"resultados")
        os.write(master, b"\x1b")
        expect(b"tema-001")
        os.write(master, b"\x1b[21~")
        self.assertEqual(child.wait(timeout=5), 0)

    def test_terminal_tabs(self):
        master, slave, child, expect = self.terminal()
        os.write(master, b"c\x1b[200~file:///local/Brisa.git\x1b[201~")
        expect(b"Brisa.git")
        os.write(master, b"\r")
        expect(b"existe")
        self.assertTrue((self.second / "openspec/changes/azul/design.md").is_file())
        os.write(master, b"\x1b")
        expect(b"Ctrl+T")
        os.write(master, b"\x14grupo/Lum\r\x1b[C")
        expect(b"XXXXX")
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 20, 54, 0, 0))
        os.write(master, b"\x1b[18~")
        expect(b"openspec")
        os.write(master, b"\x1b")
        expect(b"XXXXX")
        os.write(master, b"\x1b[<0;53;2Mbri\r")
        expect(b"BBBBB")
        os.write(master, b"\x1b[5;5~")
        expect(b"XXXXX")
        # El borde superior en la columna de cierre solo selecciona.
        os.write(master, b"\x1b[<0;49;1M")
        expect(b"BBBBB")
        os.write(master, b"\x1b[<0;32;3M")
        expect(b"XXXXX")
        os.write(master, b"\x17")
        expect(b"BBBBB")
        # Volver a abrir Lumbre y cerrar Brisa con la × de su pestaña inactiva.
        os.write(master, b"\x14grupo/Lum\r")
        expect(b"AAAAA")
        os.write(master, b"\x1b[<0;32;2M")
        expect(b"Lumbre")
        os.write(master, b"\x17")
        expect(b"Ctrl+T")
        os.write(master, b"\x1b[21~")
        self.assertEqual(child.wait(timeout=5), 0)
        self.verify_projects(reopened=True)

    def test_agent_filter(self):
        import hashlib
        data = self.home / "data/trama"
        server = "trama-" + hashlib.sha256(os.fsencode(data)).hexdigest()[:12]
        self.env["TRAMA_MUX_DIR"] = str(self.home)
        mux = [self.command, "--mux-ctl", server]
        subprocess.run([*mux, "new", "demo", str(self.home), "/bin/sh", "-c",
                        "printf 'Esc to interrupt'; sleep 25"], env=self.env, check=True)
        self.addCleanup(subprocess.run, [*mux, "kill-server"], env=self.env,
                        stderr=subprocess.DEVNULL)
        master, _, child, expect = self.terminal()
        with closing(sqlite3.connect(data / "trama.db")) as db, db:
            db.execute("INSERT INTO agents(name,project,spec) VALUES('demo',?,'changes/azul')",
                       (str(self.second),))
        os.write(master, b"\x14bri\r")
        expect(b"En curso")
        os.write(master, b"\t2")
        expect(b"Trabajando")
        subprocess.run([*mux, "kill-session", "demo"], env=self.env, check=True)
        expect(b"Sin resultados")
        os.write(master, b"\x1b[C")
        expect(b"YYYYY")
        os.write(master, b"1")
        expect(b"azul")
        os.write(master, b"\x1b[21~")
        self.assertEqual(child.wait(timeout=5), 0)

    def history_route(self, view, language):
        settings = self.home / "data/trama/settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps({"language": language}))
        # Solo se leen objetos existentes. La prueba no crea commits ni cambia de rama.
        repo = self.second
        subprocess.run(["git", "init", "-q", "-b", "main", repo], env=self.env, check=True)
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        objects = subprocess.check_output(["git", "rev-parse", "--path-format=absolute",
                                           "--git-path", "objects"], cwd=ROOT, text=True).strip()
        git = repo / ".git"
        (git / "objects/info/alternates").write_text(objects + "\n")
        (git / "refs/heads/main").write_text(head + "\n")
        (git / "refs/heads/otra").write_text(head + "\n")

        def files():
            return {str(p.relative_to(repo)): p.read_bytes() for p in repo.rglob("*") if p.is_file()}

        before = files()
        if view == "terminal":
            master, _, child, expect = self.terminal()
            os.write(master, b"\x14bri\r")
            expect(b"BBBBB")
            os.write(master, b"g")
            expect(b"main")
            os.write(master, b"b")
            expect(b"otra")
            os.write(master, b"v")
            expect(b"lectura" if language == "es" else b"only")
            os.write(master, b"g")
            expect(b"azul")
            os.write(master, b"\x1b[21~")
        else:
            child, xdo, win, title = self.desktop()
            xdo("type", "brisa")
            xdo("key", "Return")
            title("Brisa — Trama")
            if self.env["TRAMA_DESKTOP"]=="gpui":
                self.wait_for_tabs(win)
            xdo("windowfocus", win)

            def read_graph(key, expected):
                xdo("key", key)
                deadline = time.monotonic() + 6
                while time.monotonic() < deadline:
                    time.sleep(.2)
                    xdo("key", "ctrl+a", "ctrl+c")
                    content = subprocess.run([shutil.which("xclip"), "-selection", "clipboard", "-o"],
                                             env=self.env, text=True, capture_output=True, timeout=3).stdout
                    if expected in content:
                        return
                self.fail(content[:250])

            if self.env["TRAMA_DESKTOP"]=="gpui":
                # GPUI mantiene el catálogo al pulsar la antigua tecla del árbol.
                xdo("key", "g", "Right", "ctrl+y")
                time.sleep(.15)
                self.assertEqual(subprocess.check_output([shutil.which("xclip"), "-selection", "clipboard", "-o"],
                                                          env=self.env, timeout=3), b"YYYYY")
                xdo("key","Left","ctrl+y")
                time.sleep(.15)
            else:
                read_graph("ctrl+g", "Base · main")
                read_graph("ctrl+b", "Base · otra")
                read_graph("ctrl+r", "openspec/")
                read_graph("Right", "← 2/")
                xdo("key", "ctrl+g", "ctrl+y")
            self.assertEqual(subprocess.check_output([shutil.which("xclip"), "-selection", "clipboard", "-o"],
                                                      env=self.env, timeout=3), b"BBBBB")
            xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)
        self.assertEqual(before, files())
        return dict(view=view, language=language, bases=[] if view=="escritorio" and self.env["TRAMA_DESKTOP"]=="gpui" else ["main", "otra"], unchanged_files=len(before))

    def test_history_terminal(self):
        self.history_route("terminal", "es")

    def test_history_desktop(self):
        self.history_route("escritorio", "es")

    def test_publication_filters(self):
        # El proveedor ficticio solo admite las lecturas esperadas.
        tools = self.home / "bin"
        tools.mkdir()
        self.env.update(PATH=f"{tools}:/usr/bin", BASE="a"*40, HEAD="b"*40)
        git = tools / "git"
        git.write_text("""#!/bin/sh
set -eu
test "$1" = --no-lazy-fetch && test "$2" = --no-optional-locks
root=$4
shift 4
case "$1" in
 symbolic-ref) echo refs/heads/azul ;;
 rev-parse) if test "$2" = HEAD; then echo "$HEAD"; else echo false; fi ;;
 -c) test "$3" = status; if test -f "$HOME/dirty"; then echo ' M file'; fi ;;
 remote) test "$2" = get-url; echo https://github.com/demo/app.git ;;
 merge-base) echo "$BASE" ;;
 *) echo "$*" >>"$HOME/forbidden"; exit 1 ;;
esac
""")
        gh = tools / "gh"
        gh.write_text("""#!/bin/sh
set -eu
test "$1" = api && test "$5" = GET
case "$6" in
 repos/demo/app/branches*)
    printf '[{"name":"main","commit":{"sha":"%s"}},{"name":"azul","commit":{"sha":"%s"}}]' "$BASE" "$HEAD" ;;
 repos/demo/app/pulls)
    echo "$*" >>"$HOME/queries"
    if test -f "$HOME/known"; then echo '[{"number":42}]'; else echo '[]'; fi ;;
 *) echo "$*" >>"$HOME/forbidden"; exit 1 ;;
esac
""")
        for tool in (git, gh):
            tool.chmod(0o700)
        master, _, child, expect = self.terminal()
        with closing(sqlite3.connect(self.home / "data/trama/trama.db")) as db, db:
            db.execute("INSERT INTO branches(name,project,origin,folder,base) VALUES('azul',?,'changes/azul',?,?)",
                       (str(self.second), str(self.first), self.env["BASE"]))
            db.execute("INSERT INTO project_bases(project,ref) VALUES(?,'refs/heads/main')",
                       (str(self.second),))
        dirty = self.home / "dirty"
        dirty.touch()
        os.write(master, b"\x14bri\r")
        expect(b"AAAAA")
        os.write(master, b"\t3")
        expect(b"Pendientes de subir")
        dirty.unlink()
        expect(b"Sin resultados")
        os.write(master, b"4")
        expect(b"azul")
        self.assertIn("state=all", (self.home / "queries").read_text())
        self.assertFalse((self.home / "forbidden").exists())
        os.write(master, b"\x1b[21~")
        self.assertEqual(child.wait(timeout=5), 0)

    def catalog_route(self, view, language):
        settings = self.home / "data/trama/settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps({"language": language}))
        base = self.second / "openspec"
        archive = base / "changes/archive/2026-01-01-viejo"
        spec = base / "specs/envios"
        archive.mkdir(parents=True)
        spec.mkdir(parents=True)
        (base / "changes/azul/proposal.md").write_text("ENTREGA activa")
        (archive / "proposal.md").write_text("entrega anterior")
        (spec / "spec.md").write_text("Entrega vigente")
        if view == "terminal":
            master, _, child, expect = self.terminal()
            os.write(master, b"\x14bri\r")
            expect(b"activ")
            os.write(master, b"/anterior\r")
            expect(b"anterior")
            os.write(master, b"\t")
            expect(b"resultados" if language == "es" else b"results")
            os.write(master, b"/" + b"\x7f"*8 + b"entrega\r")
            expect(b"activ")
            os.write(master, b"\t")
            expect(b"vigente")
            os.write(master, b"\t\t")
            expect(b"viejo")
            os.write(master, b"\x1b[21~")
        else:
            child, xdo, win, title = self.desktop()
            xdo("type", "brisa")
            xdo("key", "Return")
            title("Brisa — Trama")
            if self.env["TRAMA_DESKTOP"]=="gpui":
                self.wait_for_tabs(win)
            xdo("windowfocus", win)

            def search(query):
                xdo("key", "ctrl+f")
                xdo("type", query)
                time.sleep(.4)

            def check(text):
                xdo("key", "ctrl+y")
                self.assertEqual(subprocess.check_output([shutil.which("xclip"), "-selection", "clipboard", "-o"],
                                                          env=self.env, timeout=3, text=True), text)

            search("anterior")
            check("entrega anterior")
            xdo("key", "alt+2")
            subprocess.run([shutil.which("xclip"), "-selection", "clipboard"],
                           input=b"empty", env=self.env, check=True)
            check("empty")
            search("entrega")
            check("ENTREGA activa")
            xdo("key", "alt+3")
            check("Entrega vigente")
            xdo("key", "alt+1")
            search("anterior")
            check("entrega anterior")
            xdo("key", "F10")
        self.assertEqual(child.wait(timeout=5), 0)
        return dict(view=view, language=language, query="entrega", active="azul",
                    archived_only_in_all="viejo", spec="envios")

    def test_catalog_desktop(self):
        self.catalog_route("escritorio", "es")

    def test_catalog_terminal(self):
        self.catalog_route("terminal", "es")
