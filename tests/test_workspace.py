import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from panel import repository as git, specs
from panel.agents import Tmux
from panel.app import Trama
from panel.diffs import Comparison, DiffViewer
from panel.preferences import PALETTES, Preferences, TOOLS, font_command, installed, make_theme


class FreeSessionSettings(unittest.TestCase):
    def test_free_tool_priority_without_saving(self):
        for tools, saved, general, expected in (
            (TOOLS, "", "claude", "claude"),
            (TOOLS, "pi", "codex", "pi"),
            (TOOLS, "unknown", "codex", "codex"),
            (("pi", "claude"), "opencode", "pi", "pi"),
            (("pi", "claude"), "opencode", "codex", "claude"),
            ((), "pi", "codex", None),
        ):
            prefs = Preferences(tool=general, free_tool=saved)
            with self.subTest(tools=tools, saved=saved, general=general), \
                    patch("panel.preferences.installed", return_value=dict.fromkeys(tools, True)), \
                    patch.object(prefs, "save") as save:
                choices, selected = prefs.free_tools()
                self.assertEqual(choices, [(name, key) for key, name in TOOLS.items() if key in tools])
                self.assertEqual(selected, expected)
                self.assertEqual((prefs.free_tool, prefs.tool), (saved, general))
                save.assert_not_called()

    @patch("panel.preferences.installed", return_value=dict.fromkeys(TOOLS, True))
    def test_legacy_settings_and_independent_choice(self, installed):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "settings.json").write_text('{"tool":"codex","full_permissions":true}')
            prefs = Preferences.load(home)
            self.assertEqual(prefs.free_tool, "")
            prefs.free_tool = "pi"
            prefs.save(home)
            saved = Preferences.load(home)
            self.assertEqual((saved.free_tool, saved.tool, saved.full_permissions), ("pi", "codex", True))


class PermissionSettings(unittest.TestCase):
    def test_only_boolean_true_enables_full_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            settings = home / "settings.json"
            self.assertIs(Preferences.load(home).full_permissions, False)
            self.assertFalse(settings.exists())
            for content in ('{"language":"en"}', '{"full_permissions":1}', '{"full_permissions":"true"}'):
                settings.write_text(content)
                self.assertIs(Preferences.load(home).full_permissions, False)
                self.assertEqual(settings.read_text(), content)
            for value in (True, False):
                Preferences(full_permissions=value).save(home)
                self.assertIs(Preferences.load(home).full_permissions, value)


class LocalProject:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
        env.start()
        self.addCleanup(env.stop)
        self.data = self.root / 'data'
        self.project = self.root / 'one'
        self.project.mkdir()
        git.configure(self.project, 'Test', 'test@example.org')
        folder = self.project / 'openspec/changes/idea'
        folder.mkdir(parents=True)
        (folder / 'proposal.md').write_text('# Example')
        (folder / 'tasks.md').write_text('- [ ] First')
        (self.project / 'a file').write_text('before\n')
        (self.project / 'b').write_text('deleted\n')
        git.git(self.project, 'add', '.')
        git.git(self.project, 'commit', '-qm', 'Initial')


class ShellPreferences(unittest.TestCase):
    def test_default_and_legacy_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self.assertEqual(Preferences.load(home).shell_layout, "center")
            for extra in ('', ', "shell_layout": "unknown"', ', "shell_layout": 1'):
                (home / "settings.json").write_text('{"language":"en","left":35' + extra + '}')
                prefs = Preferences.load(home)
                self.assertEqual((prefs.shell_layout, prefs.language, prefs.left), ("center", "en", 35))


class Comparisons(LocalProject, unittest.TestCase):
    def test_isolated_branch_and_pending(self):
        branch = git.create_branch(self.project, self.data, specs.scan(self.project)[0])
        (self.project / 'other').write_text('unrelated')
        (branch.tree / 'a file').write_text('after\n')
        git.git(branch.tree, 'commit', '-am', 'Change')
        (branch.tree / 'b').unlink()
        (branch.tree / 'new [1]').write_text('added')
        (branch.tree / '.env').write_text('secret')
        (branch.tree / 'img').write_bytes(b'\x00\x01')
        c = Comparison.load(self.project, branch)
        self.assertEqual(c.files, [('a file','M'), ('b','D'), ('img','A'), ('new [1]','A')])
        self.assertIn('-before\n+after', c.patch(0))
        self.assertIn('-deleted', c.patch(1))
        self.assertIn('Binary', c.patch(2))
        self.assertIn('+added', c.patch(3))
        pending = Comparison.load(self.project, branch, pending=True)
        self.assertEqual(pending.files, c.files[1:])
        self.assertEqual(git.git(branch.tree, 'diff', '--cached', '--name-only'), '')

    def test_interactive_permissions(self):
        warnings = []
        mux = Tmux("dummy", warnings.append)
        base = ["--no-daemon", "-C", str(self.project)]
        for tool, help_text, normal, full in (
                ("codex", "  --dangerously-bypass-approvals-and-sandbox",
                 base + ["--sandbox", "workspace-write"], base + ["--dangerously-bypass-approvals-and-sandbox"]),
                ("claude", "  --dangerously-skip-permissions", [], ["--dangerously-skip-permissions"]),
                ("opencode", "  --auto  Auto-approve permissions", [], ["--auto"]),
                ("pi", "1.10.0", [], [])):
            cli = self.root / tool
            probe = "--version" if tool == "pi" else "--help"
            cli.write_text(f'#!/bin/sh\n[ "$*" = "{probe}" ] || exit 1\necho "{help_text}"\n')
            cli.chmod(0o700)
            with self.subTest(tool=tool), patch.dict(os.environ, PATH=str(self.root)), patch.object(mux, "run") as run:
                for enabled, expected in ((True, full), (False, normal)):
                    mux.start(self.project, "free", "", tool=tool, full_permissions=enabled)
                    args = run.call_args.args
                    self.assertEqual(args[args.index("/usr/bin/env")+1:args.index(";")],
                                     ("TERM=tmux-256color", str(cli), *expected))
                self.assertEqual(run.call_count, 2)
        self.assertEqual(warnings, [])

    def test_tools_and_font(self):
        mux = Tmux('dummy')
        with patch('shutil.which', side_effect=lambda name: '/bin/'+name), patch.object(mux, 'run') as run:
            self.assertTrue(all(installed().values()))
            for tool in TOOLS:
                mux.start(self.project, 'develop', 'changes/idea', '', tool, 'en')
                argv = run.call_args.args
                index = argv.index('/bin/'+tool)
                message = argv[argv.index(';')-1]
                self.assertIn('Start implementing immediately', message)
                self.assertIn('openspec-apply-change', message)
                if tool != 'codex':
                    self.assertIn('/SKILL.md', message)
                if tool == 'opencode':
                    self.assertEqual(argv[index+1], '--prompt')
            with patch.dict(os.environ, WAYLAND_DISPLAY='wayland-0'), patch('panel.preferences.fonts', return_value=['Test Mono']):
                self.assertEqual(font_command('Test Mono')[:-1], ['foot','--app-id=trama','-T','Trama','-f','Test Mono:size=12','-o','pad=0x0'])
                self.assertFalse(font_command('Unknown'))
        for name in PALETTES:
            self.assertEqual(make_theme(name).background, PALETTES[name][0])


class WorkspaceUI(LocalProject, unittest.IsolatedAsyncioTestCase):
    async def test_shell_layout_save_cancel_and_restart(self):
        for language, labels in (("es", ["Vista central", "Panel inferior"]), ("en", ["Center view", "Bottom panel"])):
            self.data.mkdir(exist_ok=True)
            Preferences(language=language).save(self.data)
            app = Trama(self.data)
            self.addCleanup(app.store.db.close)
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.press("f9")
                select = app.screen.query_one("#pick-shell-layout")
                self.assertEqual(select.value, "center")
                select.scroll_visible(animate=False)
                await pilot.pause()
                await pilot.click(select)
                overlay = select.query_one("SelectOverlay")
                self.assertEqual([str(option.prompt) for option in overlay.options], labels)
                await pilot.press("down", "enter")
                await pilot.click("#save-settings")
                self.assertEqual(app.prefs.shell_layout, "bottom")
            for cancel in ("cancel", "escape"):
                app = Trama(self.data)
                self.addCleanup(app.store.db.close)
                async with app.run_test() as pilot:
                    await pilot.press("f9")
                    select = app.screen.query_one("#pick-shell-layout")
                    self.assertEqual(select.value, "bottom")
                    select.value = "center"
                    if cancel == "cancel":
                        await pilot.click("#cancel")
                    else:
                        await pilot.press("escape")
                    self.assertEqual(app.prefs.shell_layout, "bottom")
                self.assertEqual(Preferences.load(self.data).shell_layout, "bottom")

    async def test_permission_settings(self):
        for language, label, scope, risk in (
                ("es", "Permisos totales por defecto", "todos los proyectos", "fuera del proyecto sin confirmación"),
                ("en", "Full permissions by default", "all projects", "outside the project without confirmation")):
            home = self.data / language
            other = self.root / language
            other.mkdir()
            git.configure(other, "Test", "test@example.org")
            home.mkdir(parents=True)
            Preferences(language=language).save(home)
            with patch("panel.preferences.installed", return_value=dict.fromkeys(TOOLS, True)):
                app = Trama(home)
                async with app.run_test(size=(80, 24)) as pilot:
                    app.open_project(self.project)
                    await pilot.press("f9")
                    control = app.screen.query_one("#full-permissions")
                    self.assertEqual(str(control.label), label)
                    self.assertFalse(control.value)
                    warning = str(app.screen.query_one("#permission-warning").content)
                    self.assertIn(scope, warning)
                    self.assertIn(risk, warning)
                    control.focus()
                    await pilot.pause(.3)
                    await pilot.press("space")
                    viewport = app.screen.query_one("#settings-scroll").region
                    self.assertTrue(viewport.contains_region(app.screen.query_one("#permission-warning").region))
                    self.assertFalse(app.prefs.full_permissions)
                    await pilot.click("#save-settings")
                    self.assertTrue(app.prefs.full_permissions)
                app = Trama(home)
                async with app.run_test(size=(100, 40)) as pilot:
                    app.open_project(other)
                    await pilot.press("f9")
                    app.screen.query_one("#pick-tool").value = "pi"
                    await pilot.click("#save-settings")
                    self.assertEqual(app.prefs.tool, "pi")
                    for action in ("cancel", "escape", "save-settings"):
                        await pilot.press("f9")
                        control = app.screen.query_one("#full-permissions")
                        self.assertTrue(control.value)
                        await pilot.click(control)
                        self.assertFalse(control.value)
                        if action == "escape":
                            await pilot.press("escape")
                        else:
                            await pilot.click("#" + action)
                        self.assertEqual(app.prefs.full_permissions, action != "save-settings")
                        self.assertEqual(Preferences.load(home).full_permissions, action != "save-settings")

    async def test_settings_dropdown_sizes_and_mouse(self):
        app = Trama(self.data)
        with patch("panel.preferences.installed",return_value=dict.fromkeys(TOOLS, True)), \
                patch("panel.preferences.fonts",return_value=[f"Font {i}" for i in range(18)]):
            async with app.run_test(size=(80,24)) as pilot:
                await pilot.press("f9")
                for name, count in (("theme",12), ("font",12), ("tool",4), ("language",2)):
                    select = app.screen.query_one("#pick-" + name)
                    select.scroll_visible(animate=False)
                    await pilot.pause()
                    await pilot.click(select)
                    await pilot.pause()
                    overlay = select.query_one("SelectOverlay")
                    self.assertEqual(overlay.content_region.height, count)
                    self.assertTrue(app.screen.region.contains_region(overlay.region))
                    if name == "language":
                        await pilot.click(overlay, offset=(3,2))
                        self.assertEqual(select.value, "en")
                    else:
                        await pilot.press("escape")

    async def test_tabs_drag_tree_and_settings(self):
        app = Trama(self.data)
        two = self.root / 'two'
        two.mkdir()
        git.configure(two, 'Test', 'test@example.org')
        app.store.add(two)
        app.store.add(self.project)
        async with app.run_test(size=(148,38)) as pilot:
            self.assertEqual(app.prefs.theme, 'GitHub Dark')
            await pilot.press('enter')
            for name in ('create', 'develop'):
                button = app.w(name)
                self.assertEqual(button.styles.border_top[0], 'round')
                self.assertEqual(button.styles.background.a, 0)
            await pilot.click('#next')
            self.assertFalse(app.w('files').display)
            await pilot.press('f7')
            await pilot.click('#tree', offset=(1,0))
            tree = app.w('tree')
            self.assertIn(self.project/'openspec/changes', tree.paths)
            with patch.object(tree, 'open_external') as opener:
                await pilot.click('#tree', offset=(1,2))
                opener.assert_called_once_with(self.project/'a file')
            width = app.w('left').region.width
            await pilot.mouse_down('#split-left', offset=(0,4))
            await pilot.hover('#split-left', offset=(7,4))
            await pilot.mouse_up('#split-left', offset=(0,4))
            self.assertEqual(app.w('left').region.width, width + 7)
            await pilot.click('#new-tab')
            self.assertIsNone(app.project)
            await pilot.press('down','enter')
            self.assertEqual(app.project, two)
            await pilot.click('#tabstrip', offset=(3,0))
            self.assertEqual(app.project, self.project)
            self.assertEqual(app.doc, 1)
            self.assertIn(self.project/'openspec/changes', tree.paths)
            await pilot.press('ctrl+pagedown','ctrl+w')
            self.assertEqual(len(app.pages), 1)
            self.assertEqual(app.project, self.project)
            await pilot.press('f9')
            app.screen.query_one('#pick-theme').value = 'Catppuccin Mocha'
            await pilot.pause()
            await pilot.press('escape')
            self.assertEqual(app.theme, make_theme('GitHub Dark').name)
            with patch('panel.preferences.installed', return_value={'pi':'pi','codex':'codex','claude':None,'opencode':None}):
                await pilot.click('#settings')
                app.screen.query_one('#pick-language').value = 'en'
                app.screen.query_one('#pick-theme').value = 'Catppuccin Mocha'
                app.screen.query_one('#pick-tool').value = 'pi'
                await pilot.click('#save-settings')
                await pilot.pause()
                saved = Preferences.load(self.data)
                self.assertEqual((saved.left, saved.language, saved.tool, saved.theme),
                                 (width+7, 'en', 'pi', 'Catppuccin Mocha'))
                self.assertEqual(str(app.w('develop').label), 'Develop')
            await pilot.resize_terminal(80,24)
            await pilot.pause()
            self.assertFalse(app.w('files').display)
            await pilot.press('f7')
            self.assertTrue(app.w('files').display)
            await pilot.press('escape')
            self.assertTrue(app.w('center').display)

    async def test_diff_click_and_refresh(self):
        app = Trama(self.data)
        branch = git.create_branch(self.project, self.data, specs.scan(self.project)[0])
        app.store.save_branch(self.project, branch)
        (branch.tree / 'a file').write_text('after\n')
        git.git(branch.tree, 'commit', '-am', 'Change')
        (branch.tree / 'b').write_text('second\n')
        with patch.object(app, 'branch_states'):
            async with app.run_test(size=(120,32)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                self.assertFalse(app.w('files').display)
                await pilot.click('#show-files')
                self.assertEqual(app.w('tree').folder, branch.folder)
                await pilot.click('#tree-root')
                self.assertEqual(app.w('tree').folder, self.project)
                await pilot.click('#diff')
                viewer = app.screen
                self.assertIsInstance(viewer, DiffViewer)
                self.assertIn('+after', str(viewer.query_one('#patch').content))
                await pilot.click('#patch-files', offset=(1,1))
                self.assertIn('+second', str(viewer.query_one('#patch').content))
                await pilot.click('#since-head')
                self.assertEqual(viewer.comparison.files, [('b','M')])
                (branch.tree / 'b').write_text('deleted\n')
                await pilot.click('#reload-diff')
                self.assertFalse(viewer.comparison.files)
                await pilot.press('escape')
                self.assertEqual(len(app.screen_stack), 1)


class ExplicitSections(LocalProject, unittest.IsolatedAsyncioTestCase):
    async def test_sections(self):
        from panel.agent_protocol import Rejected
        for width in (60, 140):
            app = Trama(self.data / str(width))
            with patch("panel.services.containers", return_value=[]), patch("panel.services.listening_ports", return_value=[]):
                async with app.run_test(size=(width, 33)) as pilot:
                    await app.set_section("sessions", True)
                    await pilot.pause()
                    await app.set_section("sessions", False)
                    await pilot.pause()
                    self.assertTrue(app.at_home)
                    app.open_project(self.project)
                    await pilot.pause()
                    before = app.key, app.doc, app.w("reader").scroll_y, app.active_page.id
                    for panel in ("services", "files", "progress", "specs", "expanded"):
                        for visible in (True, True, False, False):
                            await app.set_section(panel, visible)
                            self.assertEqual(app.section_states()[panel], visible)
                        self.assertEqual((app.key, app.doc, app.w("reader").scroll_y, app.active_page.id), before)
                    await app.set_section("settings", True)
                    await pilot.pause()
                    screen = app.screen
                    screen.query_one("#full-permissions").value = True
                    focus = app.focused
                    for panel, opened in (("settings", False), ("files", True)):
                        with self.assertRaises(Rejected):
                            await app.set_section(panel, opened)
                        self.assertIs(screen, app.screen)
                        self.assertIs(app.focused, focus)
                    await pilot.press("escape")
                    app.prefs.shell_layout = "bottom"
                    with patch.object(app.mux, "sessions", return_value={"shell"}), \
                            patch.object(app.mux, "frame", return_value="0 0 0 0 0\n"), patch.object(app.mux, "close") as close:
                        app.store.remember("shell", self.project, "shell", "", [], "shell")
                        for opened in (True, False, True):
                            await app.set_section("terminal", opened)
                            self.assertEqual(app.bottom.name_id, "shell" if opened else "")
                        close.assert_not_called()
