import asyncio
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from panel import repository as git
from panel.app import Trama
from panel.clipboard import write_clipboard
from textual.widgets import Input


class SystemClipboard(unittest.TestCase):
    def test_write_text_via_stdin(self):
        for display, tool in (("WAYLAND_DISPLAY", "wl-copy"), ("DISPLAY", "xclip")):
            with patch.dict(os.environ, {display: "test"}, clear=True), \
                    patch("shutil.which", return_value=tool), patch("subprocess.run") as run:
                self.assertTrue(write_clipboard("sesión\ndos"))
                self.assertEqual(run.call_args.args[0][0], tool)
                self.assertEqual(run.call_args.kwargs["input"], "sesión\ndos".encode())
                run.side_effect = OSError()
                self.assertFalse(write_clipboard("texto"))


class ClipboardUI(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, HOME=tmp.name, GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
        env.start()
        self.addCleanup(env.stop)
        self.project = self.root / "proyecto"
        self.project.mkdir()
        git.configure(self.project, 'Test', 'test@example.org')
        d = self.project/'openspec/changes/imagen'
        d.mkdir(parents=True)
        (d/'proposal.md').write_text('# Ejemplo\n\nTexto para seleccionar\n')
        self.app = Trama(self.root/'data')
        self.addCleanup(self.app.store.db.close)

    async def test_fields(self):
        app = self.app
        with patch("panel.clipboard.read_clipboard", return_value=("Buscar sesión", [])):
            async with app.run_test(size=(148,38)) as pilot:
                await pilot.press("f3","ctrl+v","ctrl+a","ctrl+c")
                self.assertEqual(app.clipboard,"Buscar sesión")
                await pilot.press("escape","a","ctrl+v")
                self.assertEqual(app.screen.query_one(Input).value, "Buscar sesión")
                await pilot.press("escape")
                app.open_project(self.project)
                await pilot.pause(.3)
                await pilot.click("#copy-doc")
                self.assertIn('# Ejemplo', app.clipboard)
                await pilot.press("n")
                with patch("panel.widgets.read_clipboard", return_value=("uno\ndos", [])):
                    await pilot.press("ctrl+v","ctrl+a","ctrl+c")
                self.assertEqual(app.clipboard, "uno\ndos")
                await pilot.press("escape")

    async def test_markdown_and_terminal_focus(self):
        app = self.app
        folder = self.project / "openspec/changes/imagen/specs"
        source = "# Reservas\n\n- **Fecha**\n\n    # literal\n"
        for name in ("a", "b"):
            (folder / name).mkdir(parents=True)
            path = folder / name / "spec.md"
            path.write_text(source if name == "b" else "# Primero")
        app.prefs.shell_layout = "bottom"
        app.store.remember("shell", self.project, "shell", "", [], "shell")
        with patch.object(app.mux, "sessions", return_value={"shell"}), \
                patch.object(app.mux, "frame", return_value="0 0 0 0 0\nTerminal"), \
                patch.object(app.mux, "send") as send, patch.object(app.mux, "paste") as paste, \
                patch.object(app, "launch") as launch, \
                patch("panel.clipboard.read_clipboard", return_value=("uno\ndos", [])):
            async with app.run_test(size=(148, 38)) as pilot:
                app.open_project(self.project)
                await pilot.press("f5")
                await pilot.click("#next")
                await pilot.pause(.3)
                await pilot.click("#next")
                await pilot.click("#copy-doc")
                self.assertEqual(app.clipboard, source)
                with patch("panel.specs.PREVIEW_LIMIT", 12):
                    app.copy_to_clipboard("anterior")
                    app.poll()
                    await pilot.pause(.3)
                    self.assertEqual(app.w("body").source, source[:12])
                    await pilot.click("#copy-doc")
                    self.assertEqual(app.clipboard, source)
                await pilot.click("#edit-doc")
                editor = app.focused
                self.assertEqual(editor.text, source)
                await pilot.press("m", "enter", "ctrl+v", "f1", "f5", "ctrl+n", "ctrl+t")
                self.assertIs(app.focused, editor)
                self.assertEqual(editor.text, "m\nuno\ndos" + source)
                self.assertEqual(path.read_text(), source)
                launch.assert_not_called()
                send.assert_not_called()
                paste.assert_not_called()
                await pilot.press("escape")
                await pilot.click("#discard")
                await pilot.press("m")
                launch.assert_awaited_once_with("edit")

    async def test_two_consoles_and_pending_paste(self):
        app = self.app
        app.prefs.shell_layout = "bottom"
        app.store.remember("chat", self.project, "edit", "changes/imagen", [], "codex")
        app.store.remember("shell", self.project, "shell", "", [], "shell")
        other = self.root / "otro"
        other.mkdir()
        git.configure(other, "Test", "test@example.org")
        with patch.object(app.mux, "sessions", return_value={"chat", "shell"}), \
                patch.object(app.mux, "frame", side_effect=lambda name, *_: "0 0 0 0 0\nTexto " + name), \
                patch.object(app.mux, "send") as send, patch.object(app.mux, "paste") as paste, \
                patch("panel.clipboard.read_clipboard", return_value=("entrada", [])):
            async with app.run_test(size=(148, 38)) as pilot:
                app.open_project(self.project)
                app.connect(next(a for a in app.agents if a.name == "chat"))
                await pilot.press("f5")
                await pilot.pause(.3)
                for console, name in ((app.bottom, "shell"), (app.terminal, "chat")):
                    await pilot.click(console)
                    await pilot.press("a")
                    send.assert_called_once_with(name, "a", True)
                    send.reset_mock()
                    await pilot.mouse_down(console, offset=(1, 0))
                    await pilot.hover(console, offset=(5, 0))
                    await pilot.mouse_up(console, offset=(5, 0))
                    await pilot.press("ctrl+c")
                    self.assertEqual(app.clipboard, "Texto")
                    send.assert_not_called()
                    await pilot.press("ctrl+c", "ctrl+v")
                    send.assert_called_once_with(name, "C-c", False)
                    paste.assert_called_once_with(name, "entrada")
                    send.reset_mock()
                    paste.reset_mock()
                await pilot.click("#copy-shell")
                self.assertEqual(app.clipboard, "Texto shell")
                await pilot.click("#paste-shell")
                paste.assert_called_once_with("shell", "entrada")
                paste.reset_mock()
                for switch in (lambda: app.screen.set_focus(app.terminal), lambda: app.open_project(other)):
                    app.screen.set_focus(app.bottom)
                    pending = asyncio.get_running_loop().create_future()
                    with patch("panel.clipboard.asyncio") as clipboard_loop:
                        read = clipboard_loop.to_thread
                        read.return_value = pending
                        task = asyncio.create_task(app.action_system_paste())
                        await asyncio.sleep(0)
                        read.assert_called_once()
                        switch()
                        pending.set_result(("descartar", []))
                        await task
                    await pilot.pause()
                    paste.assert_not_called()

    async def test_select_text_and_paste_into_session(self):
        app = self.app
        app.store.remember("terminal",self.project,"shell","",[],"shell")
        with patch.object(app.mux, "sessions",return_value={"terminal"}), \
                patch.object(app.mux,"frame",return_value="0 0 0 0 0\nTexto para copiar\nsegunda línea"), \
                patch.object(app.mux,"send") as send, patch.object(app.mux,"paste") as paste, \
                patch("panel.clipboard.read_clipboard",return_value=("línea 1\nlínea 2", [])):
            async with app.run_test(size=(148,38)) as pilot:
                app.open_project(self.project)
                await pilot.pause(.3)
                self.assertIn('Texto para seleccionar', str(app.w('body').content))
                await pilot.press('f5')
                await pilot.pause(.3)
                await pilot.mouse_down('#terminal', offset=(1,0))
                await pilot.hover('#terminal', offset=(5,0))
                await pilot.mouse_up('#terminal', offset=(5,0))
                await pilot.press('ctrl+c')
                self.assertEqual(app.clipboard, "Texto")
                send.assert_not_called()
                await pilot.press('ctrl+c')
                send.assert_called_once_with('terminal', 'C-c', False)
                await pilot.press('ctrl+v')
                paste.assert_called_once_with("terminal", "línea 1\nlínea 2")
                await pilot.click('#paste-terminal')
                self.assertEqual(paste.call_count, 2)
                await pilot.click('#copy-terminal')
                self.assertEqual(app.clipboard, "Texto para copiar\nsegunda línea")
