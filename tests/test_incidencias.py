"""Entrega de informes desde Textual sin modificar el proyecto ni su catálogo."""
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from textual.widgets import Input, TextArea

from panel import repository as git, specs
from panel.app import Trama
from panel.attachments import Attachment


class Incidencias(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, HOME=str(self.root), GIT_CONFIG_GLOBAL="/dev/null",
                                     GIT_CONFIG_NOSYSTEM="1", PATH=str(self.root) + ":" + os.environ["PATH"]))
        self.project = self.root / "proyecto de ejemplo"
        self.project.mkdir()
        git.configure(self.project, "Demo", "demo@example.org")
        self.app = Trama(self.root / "data")
        self.addCleanup(self.app.store.db.close)
        self.app.prefs.tool = "codex"
        self.app.prefs.full_permissions = False
        fake = self.root / "codex"
        fake.write_text("""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
Path(__file__).with_name("received.json").write_text(json.dumps([os.getcwd(), sys.argv[1:]]))
input()
""")
        fake.chmod(0o700)

    def state(self):
        return (git.git(self.project, "status", "--porcelain"),
                git.git(self.project, "worktree", "list", "--porcelain"),
                git.git(self.project, "branch", "--list"))

    async def report(self, submit, catalog=True):
        app = self.app
        if catalog:
            requirement = self.project / "openspec/specs/documentos/spec.md"
            requirement.parent.mkdir(parents=True)
            requirement.write_text("### Requirement: Guardar debe mantener abierta la ventana\n")
            change = self.project / "openspec/changes/guardar"
            change.mkdir(parents=True)
            (change / "proposal.md").write_text("# Guardar los documentos")
            (change / "tasks.md").write_text("- [ ] Comprobar el guardado")
            item = specs.locate(specs.scan(self.project), "changes/guardar")
            branch = git.create_branch(self.project, app.store.home, item)
            app.store.save_branch(self.project, branch)
        before = self.state()
        report = "Al guardar se cierra la ventana"
        discard, keep = self.root / "retirar.log", self.root / "registro principal.log"
        discard.write_bytes(b"discard")
        keep.write_bytes(b"trace")
        png = BytesIO()
        Image.new("RGB", (4, 4), "blue").save(png, "PNG")
        capture = Attachment("captura.png", png.getvalue())
        self.enterContext(patch("panel.widgets.read_clipboard", return_value=("", [capture])))
        if os.getenv("TRAMA_TEST_TMUX"):
            self.addCleanup(app.mux.run, "kill-server", optional=True)
        else:
            self.enterContext(patch.object(app.mux, "sessions", return_value={"cx-report"}))
            self.enterContext(patch.object(app.mux, "run", return_value=""))
            self.enterContext(patch.object(app.mux, "frame", return_value="0 0 0 0 0\nIdle"))
            self.enterContext(patch.object(app.mux, "spawn", return_value="cx-report"))
        async with app.run_test(size=(135, 36)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            origin, key = app.active_page, app.key
            if catalog:
                self.assertEqual(key, branch.key)
                self.assertTrue(app.current.path.is_relative_to(branch.folder))
                self.assertNotEqual(branch.folder, self.project)
            else:
                self.assertIsNone(app.current)
            await pilot.click("#issue")
            self.assertIn(str(self.project), app.screen.query_one("#issue-target").content)
            app.screen.query_one(TextArea).load_text(report)
            for log in (discard, keep):
                await pilot.press("ctrl+o")
                app.screen.query_one(Input).value = str(log)
                await pilot.click("#choose")
            await pilot.press("ctrl+v")
            self.assertEqual(len(app.screen.attachments), 3)
            await pilot.click("#attachments", offset=(2, 0))
            if submit == "button":
                await pilot.click("#submit")
            else:
                await pilot.press(submit)
            await pilot.pause()
            self.assertEqual((app.agent.mode, app.agent.key, app.agent.project), ("issue", "", self.project))
            self.assertEqual(len(app.pages), 2)
            if os.getenv("TRAMA_TEST_TMUX"):
                received = self.root / "received.json"
                for _ in range(20):
                    if received.exists():
                        break
                    await pilot.pause(.05)
                cwd, args = json.loads(received.read_text())
            else:
                app.mux.spawn.assert_called_once()
                cwd, argv = app.mux.spawn.call_args.args
                args = argv[1:]
            self.assertEqual(Path(cwd), self.project)
            message = args[-1]
            self.assertEqual(message.count(report), 1)
            self.assertNotIn(discard.name, message)
            self.assertIn("Si falta OpenSpec", message)
            self.assertIn("Espera mis instrucciones", message)
            log, image = map(Path, json.loads(message.splitlines()[-1]))
            self.assertTrue(all(p.is_relative_to(app.store.home) for p in (log, image)))
            self.assertEqual(log.read_bytes(), keep.read_bytes())
            self.assertEqual(image.read_bytes(), png.getvalue())
            self.assertIn(f"--image={image}", args)
            self.assertFalse(app.store.db.execute("SELECT * FROM developments").fetchall())
            await pilot.press("ctrl+pageup")
            self.assertIs(app.active_page, origin)
            self.assertEqual(app.key, key)
            self.assertEqual(self.state(), before)
            if not catalog:
                self.assertFalse((self.project / "openspec").exists())

    async def test_button(self):
        await self.report("button")

    async def test_ctrl_s(self):
        await self.report("ctrl+s")

    async def test_ctrl_enter_without_catalog(self):
        await self.report("ctrl+enter", catalog=False)
