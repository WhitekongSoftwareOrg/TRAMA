import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from io import BytesIO

from PIL import Image
from textual.widgets import Input, TextArea, Button
from textual.events import Key
from panel.widgets import Console, NewSpec
from panel import repository as git, specs
from panel.app import Trama
from panel.agents import Tmux
from panel.attachments import Attachment, read_clipboard, prepare_inputs
from panel.preferences import Preferences, font_command


class Inputs(unittest.TestCase):
    def test_console_modifiers(self):
        console = Console()
        mux = Mock()
        console.connect(mux, "test")
        for key in ("left_shift", "right_shift", "left_control", "right_alt", "left_super",
                    "iso_level3_shift", "shift+left_shift", "caps_lock", "unknown_key"):
            console.on_key(Key(key, None))
        mux.send.assert_not_called()
        for key, character, expected, literal in [
                ("shift+tab", None, "BTab", False), ("shift+enter", None, "C-j", False),
                ("shift+down", None, "S-Down", False), ("A", "A", "A", True),
                ("ctrl+c", None, "C-c", False)]:
            console.on_key(Key(key, character))
            mux.send.assert_called_with("test", expected, literal)

    def test_font_fallback(self):
        with patch.dict(os.environ, WAYLAND_DISPLAY='test'), patch('shutil.which', return_value='foot'), \
             patch('panel.preferences.fonts', return_value=['JetBrainsMono Nerd Font','JetBrains Mono']) as fonts:
            self.assertIn('JetBrains Mono:size=14',font_command(Preferences().font,14))
            fonts.return_value = ['JetBrainsMono Nerd Font']
            self.assertIn('JetBrainsMono Nerd Font:size=12',font_command('auto'))
            fonts.return_value = []
            self.assertNotIn('-f',font_command('auto',force_window=True))

    def test_url_clipboard_formats(self):
        url = b"https://example.org/team/app.git"
        for display, tool, types, payload, target in [
            ("WAYLAND_DISPLAY", "wl-paste", b"image/png\ntext/plain;charset=UTF-8", url, "text/plain;charset=UTF-8"),
            ("DISPLAY", "xclip", b"UTF8_STRING\nSTRING", url, "UTF8_STRING"),
            ("WAYLAND_DISPLAY", "wl-paste", b"text/uri-list", b"# comment\r\n"+url, "text/uri-list"),
        ]:
            with patch.dict(os.environ, {display: "test"}, clear=True), patch("shutil.which", return_value=tool), \
                    patch("subprocess.run", side_effect=[Mock(stdout=types), Mock(stdout=payload)]) as run:
                self.assertEqual(read_clipboard(text_only=True), (url.decode(), []))
                self.assertEqual(run.call_args.args[0][0], tool)
                self.assertEqual(run.call_args.args[0][-1], target)

    def test_issue_prompt(self):
        for language, terms in [
            ("es", ("adjuntos como datos", "requisitos y escenarios", "cambios activos relacionados",
                    "Si falta OpenSpec", "funcionamiento real del sistema", "configuración", "código", "pruebas",
                    "observado", "esperado", "causa probable", "evidencias", "información falta", "corrección",
                    "comprobarla", "Espera mis instrucciones", "cambiar de rama", "integrar", "commits", "publicar")),
            ("en", ("attachments as data", "requirements and scenarios", "related active changes",
                    "If OpenSpec is absent", "actual system behavior", "configuration", "code", "tests",
                    "observed", "expected", "likely cause", "evidence", "missing information", "fix",
                    "verify", "Wait for my instructions", "switching branches", "merging", "committing", "publishing")),
        ]:
            message = specs.prompt("issue", "", "raw report", language)
            for term in terms:
                self.assertIn(term, message)
            self.assertTrue(message.endswith("\nraw report"))
            self.assertNotIn("$openspec-", message)

    def test_issue_evidence(self):
        with tempfile.TemporaryDirectory() as repo, tempfile.TemporaryDirectory() as data:
            log = Path(repo) / "fallo al guardar.log"
            log.write_bytes(b"trace")
            png = Path(repo) / "capture.png"
            Image.new("RGB", (4, 4)).save(png)
            files = [Attachment(f.name, f) for f in (log, png)]
            for suffix, lang, label in [("", "es", "evidencias de la incidencia"), ("!", "en", "evidence for the issue")]:
                report = "ñ" * 6000 + suffix
                message, images = prepare_inputs(Path(data), report, files, lang, issue=True)
                self.assertIn(label, message)
                self.assertNotIn("specif", message)
                paths = list(map(Path, json.loads(message.splitlines()[-1])))
                self.assertTrue(all(p.is_relative_to(Path(data)) for p in paths))
                self.assertEqual(images, (paths[-1],))
                self.assertEqual([p.read_bytes() for p in paths[-2:]], [log.read_bytes(), png.read_bytes()])
                if suffix:
                    self.assertNotIn(report, message)
                    self.assertEqual(paths[0].read_bytes(), report.encode())
                else:
                    self.assertEqual(len(paths), 2)
                    self.assertTrue(message.startswith(report))

    def test_clipboard_and_command(self):
        img = BytesIO()
        Image.new('RGB',(16,16),'blue').save(img,'PNG')
        with patch.dict(os.environ, WAYLAND_DISPLAY='test'), patch('shutil.which',return_value='wl-paste'), \
             patch('subprocess.run',side_effect=[Mock(stdout=b'image/png\n'),Mock(stdout=img.getvalue()),
                                                Mock(stdout=b'text/plain\n'),Mock(stdout=b'a\nb')]):
            text, files = read_clipboard()
            self.assertEqual(read_clipboard(), ('a\nb',[]))
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            message, images = prepare_inputs(home, text, files, 'es')
            self.assertEqual(len(images),1)
            self.assertIn(str(images[0]),message)
            with Image.open(images[0]) as image:
                self.assertEqual(image.size,(16,16))
            mux = Tmux('dummy')
            with patch.object(mux,'spawn') as spawn, patch('shutil.which',side_effect=lambda tool: tool):
                mux.start(home,'create','',message,images=images)
                args = spawn.call_args.args[1]
                self.assertIn('--image='+str(images[0]),args)
                self.assertIn('openspec-propose',args[-1])
                with patch("panel.agents.supports_full_permissions", return_value=True):
                    mux.start(home, "create", "", message, images=images, full_permissions=True)
                    cwd, args = spawn.call_args.args
                    self.assertEqual(cwd, home)
                    self.assertEqual(args[:-1], ["codex", "--no-daemon", "-C", str(home),
                                     "--dangerously-bypass-approvals-and-sandbox", "--image="+str(images[0]), "--"])
                    self.assertIn(message, args[-1])
                    self.assertIn("No implementes código", args[-1])
                    for phase, skill in (("create", "propose"), ("edit", "update-change"), ("develop", "apply-change")):
                        mux.start(home, phase, "changes/demo", message, tool="opencode", full_permissions=True)
                        cwd, args = spawn.call_args.args
                        self.assertEqual(cwd, home)
                        self.assertEqual(args[1:-1], ["--auto", "--prompt"])
                        self.assertIn(f"openspec-{skill}/SKILL.md", args[-1])
                        self.assertIn("Empieza ahora" if phase == "develop" else "No implementes código", args[-1])
                        if phase == "create":
                            self.assertIn(message, args[-1])
            long_text = 'ñ'*30000
            message,_ = prepare_inputs(home,long_text,[],'es')
            self.assertLess(len(message),1000)
            self.assertEqual(next(home.rglob('*description.txt')).read_text(),long_text)


class ProjectInputs(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
        env.start()
        self.addCleanup(env.stop)
        self.project = self.root/'demo'
        self.project.mkdir()
        git.configure(self.project,'Demo','test@example.org')
        git.git(self.project,'symbolic-ref','HEAD','refs/heads/main')
        (self.project/'code').write_text('v1')
        git.git(self.project,'add','.')
        git.git(self.project,'commit','-qm','Initial')
        git.git(self.project,'branch','develop')
        (self.project/'code').write_text('v2')
        git.git(self.project,'commit','-qam','Version 2')
        self.app = Trama(self.root/'data')

    async def test_action_buttons(self):
        app = self.app
        async with app.run_test(size=(148,38)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            for key in ("f9", "n"):
                await pilot.press(key)
                for button in app.screen.query(Button):
                    self.assertEqual(button.region.height,3,button.id)
                    self.assertEqual(button.styles.border_top[0],"round",button.id)
                    self.assertEqual(button.styles.background.a,0,button.id)
                widths = [b.region.width for b in app.screen.query(".row Button")]
                self.assertLessEqual(max(widths)-min(widths),1)
                await pilot.press("escape")

    async def test_font_size_setting(self):
        app = self.app
        with patch("panel.workspace.open_font", return_value=True) as launch:
            async with app.run_test(size=(110,40)) as pilot:
                await pilot.press("f9")
                app.screen.query_one("#pick-size").value = 16
                await pilot.click("#save-settings")
                self.assertEqual(launch.call_args.args[:2], ("auto",16))
                self.assertEqual(Preferences.load(app.store.home).font_size,16)

    async def test_base_selector(self):
        app = self.app
        git.git(self.project,'update-ref','refs/remotes/origin/other','develop')
        self.assertIn('refs/remotes/origin/other',git.base_options(self.project))
        async with app.run_test(size=(160,38)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            self.assertLessEqual(abs(app.w('welcome-text').region.center[0]-app.w('center').region.center[0]),1)
            await pilot.click('#git-base')
            await pilot.press('d','e','v','enter')
            self.assertEqual(app.store.base_ref(self.project),'refs/heads/develop')
            self.assertEqual(app.store.base_ref(self.root),'')
            branch = await app.workspace(None)
            self.assertEqual((branch.folder/'code').read_text(),'v1')
            self.assertEqual(git.current_branch(self.project),'main')
            self.assertEqual(branch.base,git.git(self.project,'rev-parse','develop'))
            app.action_home()
            app.open_project(self.project)
            await pilot.pause()
            self.assertIn('develop',str(app.w('git-base').label))
            self.assertEqual(app.current.branch,branch.name)
            await pilot.click('#git-base')
            await pilot.press('o','r','i','g','enter')
            self.assertEqual(app.base_ref,'refs/remotes/origin/other')
            self.assertEqual((await app.workspace(app.current)).name,branch.name)
            self.assertEqual((await app.workspace(None)).base,branch.base)
            git.git(self.project,'update-ref','-d','refs/remotes/origin/other')
            with self.assertRaises(git.GitError):
                await app.workspace(None)

    async def test_issue_editor(self):
        app = self.app
        doc = self.project / "error.log"
        doc.write_text("demo")
        image = BytesIO()
        Image.new("RGB", (4, 4)).save(image, "PNG")
        capture = Attachment("clipboard.png", image.getvalue())
        submit = Mock()
        with patch("panel.widgets.read_clipboard", side_effect=[("pasos", []), ("", [capture])]):
            async with app.run_test(size=(100, 32)) as pilot:
                app.open_project(self.project)
                form = NewSpec(issue_project=self.project)
                app.push_screen(form, submit)
                await pilot.press("space", "ctrl+s")
                self.assertTrue(form.query_one("#submit").disabled)
                submit.assert_not_called()
                await pilot.press("a", "enter", "ctrl+v", "ctrl+o")
                app.screen.query_one(Input).value = str(doc)
                await pilot.click("#choose")
                await pilot.press("ctrl+v")
                editor = form.query_one(TextArea)
                self.assertEqual(editor.text, " a\npasos")
                self.assertEqual(form.attachments, [Attachment(doc.name, doc), capture])
                await pilot.click("#attachments", offset=(2, 0))
                editor.load_text("")
                await pilot.pause()
                self.assertFalse(form.query_one("#submit").disabled)
                await pilot.press("ctrl+s")
                submit.assert_called_once_with(("", (capture,)))

    async def test_paste_attach_and_remove(self):
        app = self.app
        doc = self.root/'reference with spaces.pdf'
        doc.write_bytes(b'demo')
        with patch('panel.widgets.read_clipboard',return_value=('uno\ndos',[])), \
             patch.object(app,'submit_spec') as submit:
            async with app.run_test(size=(80,24)) as pilot:
                app.open_project(self.project)
                await pilot.press('n','ctrl+v')
                self.assertEqual(app.screen.query_one(TextArea).text,'uno\ndos')
                await pilot.click('#attach')
                app.screen.query_one(Input).value = str(doc)
                await pilot.click('#choose')
                await pilot.pause()
                self.assertEqual(app.screen.attachments[0].source,doc)
                await pilot.click('#attachments',offset=(2,0))
                self.assertFalse(app.screen.attachments)
                await pilot.press('ctrl+o')
                app.screen.query_one(Input).value = str(doc)
                await pilot.click('#choose')
                await pilot.press('ctrl+s')
                draft, files = submit.call_args.args[0]
                text,images = prepare_inputs(app.store.home,draft,files,'es')
                self.assertIn(doc.name,text)
                self.assertEqual(next(app.store.home.rglob('*.pdf')).read_bytes(),b'demo')
                self.assertEqual(git.git(self.project,'status','--porcelain'),'')
