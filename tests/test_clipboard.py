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
