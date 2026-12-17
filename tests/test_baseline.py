import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from panel import baseline, repository as git, specs
from panel.app import Trama
from panel.preferences import DEFAULT_ACCENT, Preferences, make_theme


def capability(slug, status="implemented", path="main.py"):
    return {
        "slug": slug, "purpose": "Permitir que cada jugador consulte la información guardada en su cuenta.",
        "requirements": [{
            "name": slug, "status": status, "evidence": [path],
            "behavior": f"El sistema DEBE (MUST) mostrar {slug} para el jugador conectado.",
            "scenarios": [{"name": "Cuenta activa", "when": "el jugador inicia sesión",
                           "then": f"se muestra {slug}."}],
        }],
    }


class Fixture:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1', HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.project = self.root/'juego local'
        self.project.mkdir()
        self.home = self.root/'data'
        git.configure(self.project,'Test','user@example.org')
        (self.project/'main.py').write_text('print("perfil", "puntos")')
        git.git(self.project,'add','main.py')
        git.git(self.project,'commit','-qm','Inicio')
        (self.project/'README.md').write_text('Pendiente')
        (self.project/'test_main.py').write_text('pass')
        self.report = {"capabilities": [capability("perfil"), capability("puntos"), capability("chat","partial"),
            capability("alertas","planned"), capability("mapa","uncertain"),
            capability("docs",path="README.md"), capability("tests",path="test_main.py"),
            capability("tienda",path="missing.py"),capability("viaje",path="../otro.py")]}


class BaselineTests(Fixture, unittest.TestCase):
    def test_strict_baseline_and_future_worktrees(self):
        self.assertEqual(baseline.install(self.project,self.report,self.root/'stage'), 2)
        items = specs.scan(self.project)
        self.assertEqual({s.name for s in items}, {"perfil","puntos"})
        self.assertTrue(all(s.state() == "Vigente" for s in items))
        self.assertFalse((self.project/'openspec/changes').exists())
        self.assertIn("#### Scenario:", (items[0].path/'spec.md').read_text())
        self.assertEqual(git.git(self.project,'diff','HEAD'),"")
        with self.assertRaises(FileExistsError):
            baseline.install(self.project,self.report,self.root/'repeat')
        for item in (None,items[0]):
            branch = git.create_branch(self.project,self.home,item)
            self.assertEqual([s.name for s in specs.scan(branch.folder)],["perfil","puntos"])
            self.assertEqual(branch.changes(), () if item is None else ("openspec/specs/perfil/spec.md",))
            file = branch.folder/'openspec/specs/puntos/spec.md'
            file.write_text('modificada')
            self.assertIn("openspec/specs/puntos/spec.md", branch.changes())
            self.assertNotEqual(file.read_text(),(items[1].path/'spec.md').read_text())
        for lang in ('es','en'):
            for mode in ('create','edit','develop'):
                self.assertIn('openspec/specs/',specs.prompt(mode,'changes/editor','nota',lang))

    def test_scenario_fields_and_combined_report(self):
        for when, then in (("entra", "accede"), ("WHEN entra THEN accede", ""),
                           ("", "WHEN entra THEN accede"), ("WHEN entra", "THEN accede")):
            item = capability("perfil")
            scenario = item["requirements"][0]["scenarios"][0]
            scenario.update(when=when, then=then)
            result = baseline.documents(self.project, {"capabilities":[item]})
            self.assertIn("- **WHEN** entra\n- **THEN** accede", result["perfil"])
        scenario.update(when="WHEN entra THEN accede", then="")
        self.assertEqual(baseline.install(self.project, {"capabilities":[item]}, self.root/'stage'), 1)
        scenario.update(when="entra", then="")
        with self.assertRaisesRegex(ValueError, "perfil.*Cuenta activa.*THEN"):
            baseline.documents(self.project, {"capabilities":[item]})

    def test_no_partial_or_invalid_output(self):
        self.assertEqual(baseline.install(self.project,{"capabilities":self.report["capabilities"][2:]},
                                          self.root/'nothing'),0)
        self.assertFalse((self.project/'openspec').exists())
        invalid = capability("factura")
        invalid["requirements"][0]["behavior"] = "Previsión."
        with self.assertRaises(subprocess.CalledProcessError):
            baseline.install(self.project,{"capabilities":[capability("perfil"),invalid]}, self.root/'invalid')
        self.assertFalse((self.project/'openspec').exists())
        with self.assertRaises(ValueError):
            baseline.documents(self.project,{"capabilities":[capability("../escape")]})
        (self.project/'openspec').symlink_to(self.root)
        with self.assertRaises(FileExistsError):
            baseline.target(self.project)


class InterfaceTests(Fixture, unittest.IsolatedAsyncioTestCase):
    async def test_accent(self):
        app = Trama(self.home)
        with patch.object(app.mux,'sessions',return_value=set()):
            async with app.run_test(size=(125,38)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                self.assertEqual(app.tones["accent"],DEFAULT_ACCENT)
                await pilot.press("f9")
                app.screen.query_one("#pick-accent").value = "#B59BFF"
                await pilot.pause()
                self.assertEqual(app.tones["accent"],"#B59BFF")
                await pilot.press("escape")
                self.assertEqual(app.tones["accent"],DEFAULT_ACCENT)
                await pilot.press("f9")
                app.screen.query_one("#pick-accent").value = "custom"
                await pilot.pause()
                custom = app.screen.query_one("#custom-accent")
                self.assertTrue(custom.display)
                custom.value = "#123"
                await pilot.pause()
                self.assertTrue(app.screen.query_one("#save-settings").disabled)
                custom.value = "#fca5c5"
                await pilot.pause()
                await pilot.click("#save-settings")
                await pilot.pause()
                self.assertEqual(Preferences.load(self.home).accent,"#FCA5C5")
                for name in ("brand", "create", "all", "develop"):
                    self.assertEqual(app.w(name).styles.color.hex,"#FCA5C5")
                await pilot.press("f1")
                self.assertEqual(app.last["wordmark"].spans[-1].style, "bold #FCA5C5")
                self.assertNotEqual(make_theme('GitHub Dark').name,app.theme)

    async def test_read_only_with_full_permissions(self):
        app = Trama(self.home)
        app.prefs.tool, app.prefs.planning_tool = "pi", "claude"
        app.prefs.full_permissions = True
        fake = self.root / "codex"
        fake.write_text(r"""#!/usr/bin/env python3
from pathlib import Path
import sys
Path("arguments").write_text("\n".join(sys.argv[1:]))
Path(sys.argv[sys.argv.index("--output-last-message")+1]).write_text('{"capabilities":[]}')
""")
        fake.chmod(0o700)
        with patch.dict(os.environ, PATH=str(self.root)+":"+os.environ["PATH"]), \
                patch.object(app.mux, "sessions", return_value=set()), \
                patch.object(app.mux, "spawn", return_value="review") as spawn, \
                patch("panel.agents.supports_full_permissions") as permissions:
            async with app.run_test(size=(128, 36)) as pilot:
                app.open_project(self.project)
                await pilot.press("r")
                permissions.assert_not_called()
                folder, args = spawn.call_args.args
                subprocess.run(args, cwd=folder, check=True, capture_output=True, timeout=5)
                argv = (folder / "arguments").read_text().splitlines()
                self.assertEqual(argv[:4], ["--no-daemon", "exec", "--sandbox", "read-only"])
                self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", argv)

    async def test_offer_reconnect_and_hide(self):
        app = Trama(self.home)
        app.prefs.tool = "pi"
        active = set()
        def launch(*args, **kwargs):
            active.add("review")
            return "review"
        with patch.object(app.mux,"sessions",side_effect=lambda:active), \
             patch.object(app.mux,"frame",return_value='0 0 0 0 0\n'), \
             patch.object(app.mux,"start",side_effect=launch) as start, \
             patch('panel.app.shutil.which',return_value="/bin/codex"):
            async with app.run_test(size=(80,24)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                self.assertFalse((self.project/'openspec').exists())
                start.assert_not_called()
                await pilot.click('#baseline')
                self.assertEqual((app.agent.tool,app.agent.mode), ('codex','baseline'))
                self.assertTrue(app.agent.independent)
                await pilot.press('f2','r')
                self.assertEqual(app.agent.name,'review')
                start.assert_called_once()
                active.clear()
                baseline.install(self.project,self.report,self.root/'stage')
                app.poll()
                await pilot.pause()
                self.assertEqual(app.category,"base")
                self.assertFalse(app.w("baseline-action").display)
                self.assertTrue(all(s.kind == "specs" for s in app.listed))
                await pilot.press("r")
                start.assert_called_once()

    @unittest.skipUnless(os.getenv("TRAMA_TEST_TMUX"),"requires tmux")
    async def test_tmux_review_end_to_end(self):
        fake = self.root/'codex'
        fake.write_text('''#!/usr/bin/env python3
import sys,json,time
from pathlib import Path
args = sys.argv
assert args[1:3] == ["--no-daemon","exec"]
assert args[args.index("--sandbox")+1] == "read-only"
assert "implemented" in args[-1] and "unfinished" in args[-1]
assert json.loads(Path(args[args.index("--output-schema")+1]).read_text())["required"] == ["capabilities"]
time.sleep(.4)
Path(args[args.index("--output-last-message")+1]).write_text('''+repr(json.dumps(self.report))+''')
''')
        fake.chmod(0o700)
        with patch.dict(os.environ, PATH=str(self.root)+":"+os.environ["PATH"]):
            app = Trama(self.home)
            app.prefs.full_permissions = True
            self.addCleanup(app.mux.run,'kill-server',optional=True)
            async with app.run_test(size=(120,32)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                await pilot.click("#baseline")
                self.assertEqual(app.agent.mode, "baseline")
                await pilot.press('f1')
                for _ in range(50):
                    if not app.mux.sessions():
                        break
                    await pilot.pause(.1)
                self.assertFalse(app.mux.sessions())
                app.open_project(self.project)
                await pilot.pause()
                self.assertEqual([s.name for s in app.items],["perfil","puntos"])
                self.assertEqual((self.project/'main.py').read_text(),'print("perfil", "puntos")')
