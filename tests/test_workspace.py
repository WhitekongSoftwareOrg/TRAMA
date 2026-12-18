from panel.services import Listener, Endpoint
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rich.color import Color
from textual.events import MouseScrollDown, MouseScrollUp
from textual.widgets import Button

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
class AgentSettings(unittest.TestCase):
    @staticmethod
    def choices(prefs):
        return prefs.tool, prefs.planning_tool, prefs.development_tool, prefs.conflict_tool

    def test_antigravity_path_and_preferences(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, PATH=tmp):
            home = Path(tmp)
            for name in ("gemini", "antigravity", "agy", "opencode", "pi", "claude", "codex"):
                cli = home / name
                cli.touch(mode=0o700)
                choices, selected = Preferences().free_tools()
                if name in ("gemini", "antigravity"):
                    self.assertEqual((choices, selected), ([], None))
                else:
                    self.assertEqual(selected, name)
                    self.assertEqual(choices[-1], ("Google Antigravity", "agy"))
            self.assertEqual([key for _, key in choices], ["codex", "claude", "pi", "opencode", "agy"])
            prefs = Preferences(tool="pi", planning_tool="agy", development_tool="claude",
                                conflict_tool="opencode", free_tool="agy")
            prefs.save(home)
            self.assertEqual(Preferences.load(home), prefs)
            (home / "agy").unlink()
            self.assertFalse(installed()["agy"])
            self.assertEqual(self.choices(Preferences.load(home)), ("pi", "codex", "claude", "opencode"))

    def test_mode_and_fallback_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            Preferences(tool="pi", planning_tool="claude", development_tool="codex",
                        conflict_tool="opencode").save(home)
            with patch("panel.preferences.installed", return_value=dict.fromkeys(TOOLS, True)):
                prefs = Preferences.load(home)
                modes = ("free", "create", "edit", "develop", "resolve", "baseline", "shell")
                self.assertEqual([prefs.tool_for(mode) for mode in modes],
                                 ["pi", "claude", "claude", "codex", "opencode", "codex", "shell"])
            (home / "settings.json").write_text(
                '{"tool":"pi","planning_tool":"unknown","development_tool":[],"conflict_tool":"opencode"}')
            for installed, first in ((list(TOOLS), "codex"), (["opencode", "pi", "claude"], "claude"),
                                     (["opencode", "pi"], "pi"), (["opencode"], "opencode"), ([], "codex")):
                with self.subTest(installed=installed), patch("panel.preferences.installed",
                                                              return_value=dict.fromkeys(installed, True)):
                    self.assertEqual(self.choices(Preferences.load(home)),
                                     ("pi" if "pi" in installed else first, first, first,
                                      "opencode" if installed else first))

    @patch("panel.preferences.installed", return_value=dict.fromkeys(TOOLS, True))
    def test_migrate_and_save_independent_choices(self, installed):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            settings = home / "settings.json"
            self.assertEqual(self.choices(Preferences.load(home)), ("codex",) * 4)
            self.assertFalse(settings.exists())
            settings.write_text('{"tool":"pi"}')
            prefs = Preferences.load(home)
            self.assertEqual(self.choices(prefs), ("pi",) * 4)
            self.assertEqual(settings.read_text(), '{"tool":"pi"}')
            prefs.tool = "codex"
            prefs.save(home)
            self.assertEqual(self.choices(Preferences.load(home)), ("codex", "pi", "pi", "pi"))
            prefs = Preferences(tool="pi", planning_tool="claude", development_tool="codex",
                                conflict_tool="opencode", full_permissions=True)
            prefs.save(home)
            loaded = Preferences.load(home)
            self.assertEqual(loaded, prefs)
            loaded.tool = "codex"
            loaded.save(home)
            final = Preferences.load(home)
            self.assertEqual(self.choices(final), ("codex", "claude", "codex", "opencode"))
            self.assertTrue(final.full_permissions)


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
    async def test_tool_selectors_with_keyboard(self):
        ids = ("pick-tool", "pick-planning-tool", "pick-development-tool", "pick-conflict-tool")
        for language, labels in (
                ("es", ("Agente para sesiones libres", "Agente para planificación (N y M)",
                        "Agente para desarrollo (D)", "Agente para conflictos de Git")),
                ("en", ("Agent for free sessions", "Planning agent (N and M)",
                        "Development agent (D)", "Agent for Git conflicts"))):
            home = self.data / language
            home.mkdir(parents=True)
            Preferences(language=language, full_permissions=True).save(home)
            with patch("panel.preferences.installed", return_value=dict.fromkeys(TOOLS, True)):
                app = Trama(home)
                async with app.run_test(size=(72, 22)) as pilot:
                    await pilot.press("f9")
                    fields = [str(widget.content) for widget in app.screen.query("#settings-scroll .field")]
                    self.assertEqual(fields[2:6], list(labels))
                    app.screen.query_one("#pick-accent").focus()
                    for name in ids:
                        await pilot.press("tab")
                        self.assertEqual(app.focused.id, name)
                        await pilot.press("enter", "end", "enter")
                        self.assertEqual(app.screen.query_one("#" + name).value, "agy")
                    await pilot.press("tab")
                    self.assertEqual(app.focused.id, "pick-shell-layout")
                    await pilot.press("tab")
                    self.assertEqual(app.focused.id, "full-permissions")
                    await pilot.click("#save-settings")
                    for action in ("cancel", "escape"):
                        await pilot.press("f9")
                        for name in ids:
                            control = app.screen.query_one("#" + name)
                            self.assertEqual(control.value, "agy")
                            control.value = "pi"
                        if action == "cancel":
                            await pilot.click("#cancel")
                        else:
                            await pilot.press("escape")
                        self.assertEqual(AgentSettings.choices(app.prefs), ("agy",) * 4)
                        self.assertTrue(app.prefs.full_permissions)
                        self.assertEqual(Preferences.load(home), app.prefs)

    async def test_no_agent_installed(self):
        with patch("panel.preferences.installed", return_value=dict.fromkeys(TOOLS, None)):
            app = Trama(self.data)
            async with app.run_test(size=(80, 24)) as pilot:
                app.open_project(self.project)
                await pilot.press("f9")
                for key in ("tool", "planning-tool", "development-tool", "conflict-tool"):
                    control = app.screen.query_one("#pick-" + key)
                    self.assertTrue(control.disabled)
                    self.assertEqual(control.query_one("SelectCurrent").label, "Ninguno instalado")
                app.screen.query_one("#pick-language").value = "en"
                await pilot.click("#save-settings")
                self.assertEqual(app.prefs.language, "en")
                self.assertIn("Example", app.last["markdown"][2])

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
                        control.scroll_visible(animate=False)
                        await pilot.pause()
                        await pilot.click(control)
                        self.assertFalse(control.value)
                        if action == "escape":
                            await pilot.press("escape")
                        else:
                            await pilot.click("#" + action)
                        self.assertEqual(app.prefs.full_permissions, action != "save-settings")
                        self.assertEqual(Preferences.load(home).full_permissions, action != "save-settings")
    async def test_panel_tabs_keyboard_and_mouse(self):
        app = Trama(self.data)
        branch = git.create_branch(self.project, self.data, specs.scan(self.project)[0])
        app.store.save_branch(self.project, branch)
        (branch.tree / 'b').write_text('changed')
        git.git(branch.tree, 'commit', '-am', 'Change')
        (branch.tree / 'local').write_text('pending')
        pressed = set()

        def record(message):
            if isinstance(message, Button.Pressed):
                pressed.add(message.button.id)

        async def exercise(first, second, content, expected):
            buttons = [app.screen.query_one('#' + name) for name in (first, second)]
            for button in buttons:
                self.assertEqual(button.region.height, 3)
                self.assertTrue(app.screen.region.contains_region(button.region))
                self.assertIn(str(button.label), button.render_lines(button.outer_size.region)[1].text)
            self.assertEqual(buttons[0].region.right, buttons[1].region.x)
            self.assertEqual(buttons[0].region.y, buttons[1].region.y)
            for i, point in enumerate((None, (0, 0), (1, 1), (-1, 1), (0, 1), (-1, 2))):
                index = 1 - i % 2
                button = buttons[index]
                pressed.clear()
                if point is None:
                    button.focus()
                    await pilot.press('enter')
                else:
                    x, y = point
                    self.assertTrue(await pilot.click(button, offset=(x % button.region.width, y)))
                self.assertEqual(pressed, {button.id})
                self.assertEqual(content(), expected[index])
                self.assertEqual([b.id for b in buttons if b.has_class('selected')], [button.id])
                self.assertEqual([p.path for p in app.pages], [self.project])

        with patch.object(app, 'branch_states'), patch('panel.service_ui.Services.check'):
            async with app.run_test(size=(148, 38), message_hook=record) as pilot:
                app.open_project(self.project)
                for language in ('es', 'en'):
                    app.prefs.language = language
                    app.localize()
                    for size in ((148, 38), (80, 24), (148, 38)):
                        await pilot.resize_terminal(*size)
                        await pilot.press('f2')
                        await exercise('all', 'changes', lambda: app.category, ('all', 'changes'))
                        await pilot.press('f7')
                        await exercise('tree-branch', 'tree-project', lambda: app.w('tree').folder,
                                       (branch.folder, self.project))
                        await pilot.press('f7', 'f12')
                        app.w('service-list').render_data([Listener(Endpoint(22, 'TCP', '*'))], [])
                        await exercise('dev-ports', 'all-ports', lambda: bool(app.w('service-list').rows),
                                       (False, True))
                        await pilot.press('f12', 'f8')
                        await exercise('since-base', 'since-head', lambda: len(app.screen.comparison.files), (2, 1))
                        await pilot.press('escape')

    async def test_navigation_restores_reading(self):
        app = Trama(self.data)
        two = self.make_project('two')
        current = two / 'openspec/specs/current'
        current.mkdir(parents=True)
        (current / 'spec.md').write_text('# Second')
        async with app.run_test(size=(148, 38)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            await pilot.click('#changes')
            await pilot.click('#next')
            app.open_project(two)
            await pilot.pause()
            await pilot.click('#base')
            strip = app.w('tabstrip')
            for previous, following in ((MouseScrollUp, MouseScrollDown), ('#prev-tab', '#next-tab'),
                                        ('ctrl+pageup', 'ctrl+pagedown')):
                for action, path, category, doc, text in (
                    (previous, self.project, 'changes', 1, 'First'), (following, two, 'base', 0, 'Second')
                ):
                    if action in (MouseScrollUp, MouseScrollDown):
                        strip.post_message(action(strip, 3, 1, 0, 0, 0, False, False, False))
                        await pilot.pause()
                    elif action.startswith('#'):
                        await pilot.click(action)
                    else:
                        await pilot.press(action)
                    self.assertEqual((app.project, app.category, app.doc), (path, category, doc))
                    self.assertIn(text, app.w('body').source)
            for action, target in (('#new-tab', self.project), ('ctrl+t', two)):
                if action == '#new-tab':
                    await pilot.click(action)
                else:
                    await pilot.press(action)
                self.assertTrue(app.at_home)
                app.w('projects').highlighted = app.projects.index(target)
                await pilot.press('enter')
                self.assertEqual(app.project, target)
                self.assertEqual([p.path for p in app.pages], [self.project, two])
            await pilot.press('ctrl+w')
            self.assertEqual([p.path for p in app.pages], [self.project])
            self.assertEqual((app.project, app.category, app.doc), (self.project, 'changes', 1))

    async def test_minimum_panel_widths(self):
        app = Trama(self.data)
        app.prefs.left, app.prefs.files, app.prefs.services = 22, 17, 22
        groups = (
            ('left', 22, 'filters', {'all': 'Todas', 'changes': 'Cambios', 'base': 'Vigentes'}),
            ('files', 17, 'tree-actions', {'tree-branch': 'Rama', 'tree-project': 'Proyecto'}),
            ('services', 22, 'port-filter', {'dev-ports': 'Desarrollo', 'all-ports': 'Todos'}),
        )
        with patch('panel.service_ui.Services.check'):
            async with app.run_test(size=(148, 38)) as pilot:
                app.open_project(self.project)
                await pilot.press('f7', 'f12')
                for lang in ('es', 'en'):
                    app.prefs.language = lang
                    app.localize()
                    app.layout_panels()
                    await pilot.pause()
                    for panel, width, group, options in groups:
                        self.assertEqual(app.w(panel).region.width, width)
                        band = app.w(group).region
                        self.assertEqual(band.height, 6 if group == 'filters' else 3)
                        self.assertEqual(len({str(app.w(k).label) for k in options}), len(options))
                        for name, full in options.items():
                            button = app.w(name)
                            self.assertTrue(band.contains_region(button.region), name)
                            self.assertIn(app.tr(full), str(button.tooltip))
                            center = button.render_lines(button.outer_size.region)[1].text
                            self.assertIn(str(button.label), center)
                            self.assertTrue(await pilot.hover(button))
                    for name in ('open-path', 'reload-tree', 'hide-files', 'reload-services', 'hide-services'):
                        action = app.w(name)
                        self.assertTrue(action.parent.region.contains_region(action.region))
                        self.assertTrue(await pilot.hover(action))

    def make_project(self, name):
        project = self.root / name
        project.mkdir()
        git.configure(project, 'Test', 'test@example.org')
        return project

    async def test_view_tabs_focus_and_hover(self):
        app = Trama(self.data)
        async with app.run_test(size=(148, 38)) as pilot:
            app.open_project(self.project)
            await pilot.press('f7')
            app.w('changes').focus()
            await pilot.hover('#base')
            await pilot.pause()
            self.assertTrue(app.w('changes').has_focus)
            self.assertTrue(app.w('base').mouse_hover)
            for name in ('all', 'changes', 'base'):
                button = app.w(name)
                top, middle, bottom = button.render_lines(button.outer_size.region)
                self.assertRegex(top.text, '^╭─+╮$')
                self.assertIn(str(button.label), middle.text)
                self.assertRegex(bottom.text, '^│ +│$' if name == 'all' else '^└─+┘$')
                if name != 'all':
                    self.assertTrue(button.styles.text_style.underline)
                    self.assertNotEqual(button.styles.color, app.w('all').styles.color)
            for name in ('copy-doc', 'copy-terminal', 'paste-terminal', 'reload-tree'):
                self.assertEqual(app.w(name).styles.height.value, 1)
                self.assertFalse(app.w(name).styles.border_top[0])

    async def test_tab_surface(self):
        app = Trama(self.data)
        paths = [self.project, self.make_project('two')]
        async with app.run_test(size=(148, 38)) as pilot:
            for path in paths:
                app.open_project(path)
            await pilot.pause()
            strip = app.w('tabstrip')
            edge = strip.hits[0][1].right
            for x, y in ((0, 0), (0, 1), (2, 1), (4, 1), (10, 1), (9, 2), (edge - 1, 1)):
                await pilot.click(strip, offset=(x, y))
                self.assertEqual(app.project, paths[0])
                await pilot.click(strip, offset=(edge, 1))
                self.assertEqual(app.project, paths[1])
                self.assertEqual([p.path for p in app.pages], paths)
            for y in range(3):
                await pilot.click(strip, offset=(2 * edge, y))
                self.assertEqual(app.project, paths[1])
                self.assertEqual([p.path for p in app.pages], paths)

    async def test_close_only_inside_control(self):
        app = Trama(self.data)
        paths = [self.project, self.make_project('界' * 24), self.make_project('three')]
        async with app.run_test(size=(148, 38)) as pilot:
            for path in paths:
                app.open_project(path)
            strip = app.w('tabstrip')
            for size in ((148, 38), (80, 24), (148, 38)):
                await pilot.resize_terminal(*size)
                await pilot.pause()
                for dx in range(3):
                    target = app.pages[1].path
                    _, tab, close = strip.hits[1]
                    self.assertEqual(strip.render_line(1).crop(close.x, close.right).text, ' × ')
                    for y in (0, 2):
                        app.switch_tab(0)
                        await pilot.click(strip, offset=(close.x + dx, y))
                        self.assertEqual(app.project, target)
                        self.assertEqual(len(app.pages), 3)
                    for button, point in ((1, (close.x + dx, 1)), (2, (tab.x, dx))):
                        app.switch_tab(0)
                        before = [p.path for p in app.pages]
                        await pilot.click(strip, offset=point, button=button)
                        self.assertEqual([p.path for p in app.pages], [before[0], before[2]])
                        self.assertEqual(app.project, before[0])
                        app.open_project(before[1])

    async def test_tab_window_with_alert(self):
        app = Trama(self.data)
        paths = [self.make_project(f'{i}-' + ('界' if i == 5 else 'a') * 32) for i in range(6)]
        app.store.remember('question', paths[-1], 'edit', '', [], 'pi')
        with patch.object(app.mux, 'sessions', return_value={'question'}), patch.object(app, 'update_activity'):
            async with app.run_test(size=(148, 38)) as pilot:
                for path in paths:
                    app.open_project(path)
                await pilot.pause()
                strip = app.w('tabstrip')
                width = strip.size.width
                app.waiting.add('question')
                app.unread['question'] = paths[-1].name
                app.draw_alerts()
                await pilot.pause()
                self.assertEqual(strip.size.width, width)
                for size in ((148, 38), (80, 24), (148, 38)):
                    await pilot.resize_terminal(*size)
                    await pilot.pause()
                    bell = app.w('agent-alert')
                    self.assertTrue(bell.is_on_screen)
                    self.assertTrue(app.w('footer').region.contains_region(bell.region))
                    controls = ['prev-tab', 'tabstrip', 'next-tab', 'new-tab']
                    regions = [app.w(name).region for name in controls]
                    for region in regions:
                        self.assertGreater(region.width, 0)
                        self.assertTrue(app.w('tab-line').region.contains_region(region))
                    for a, b in zip(regions, regions[1:]):
                        self.assertLessEqual(a.right, b.x)
                    for key in ('ctrl+pagedown', 'ctrl+pageup'):
                        await pilot.press(key)
                        index, tab, close = next(hit for hit in strip.hits if hit[0] == app.page)
                        self.assertLessEqual(tab.right, strip.size.width)
                        self.assertEqual(tab.height, 3)
                        row = strip.render_line(1)
                        label = row.crop(tab.x, tab.right).text
                        self.assertTrue(label.startswith('│ ? 5-界' if index == 5 else '│ ◆ 0-'))
                        self.assertIn('…', label)
                        self.assertEqual(row.crop(close.x, close.right).text, ' × ')
                    first = strip.hits[0][0]
                    await pilot.click(strip, offset=(strip.hits[0][1].x, 0))
                    self.assertEqual(app.project, paths[first])
                    app.switch_tab(5)

    async def test_project_tab_outline(self):
        app = Trama(self.data)
        two = self.make_project('two')
        async with app.run_test(size=(148, 38)) as pilot:
            with patch.object(app, 'tab_badge', return_value=('?', app.tones['question'])):
                app.open_project(self.project)
                app.open_project(two)
                strip = app.w('tabstrip')
                for active in (0, 1):
                    app.switch_tab(active)
                    await pilot.pause()
                    for i, tab, _ in strip.hits:
                        top, middle, bottom = (strip.render_line(y).crop(tab.x, tab.right).text
                                               for y in range(3))
                        self.assertRegex(top, '^╭─+╮$')
                        self.assertEqual(middle, '│ ? ' + app.pages[i].path.name.ljust(tab.width - 8) + ' × │')
                        self.assertRegex(bottom, '^│ +│$' if i == active else '^└─+┘$')
                        tone = 'accent' if i == active else 'muted'
                        self.assertEqual(strip.content.get_style_at_offset(app.console, tab.x).color, Color.parse(app.tones[tone]))

    async def test_short_layout(self):
        app = Trama(self.data)
        app.store.add(self.project)
        async with app.run_test(size=(80, 24)) as pilot:
            for content in ('projects', 'reader'):
                strip, footer = app.w('tabstrip').region, app.w('footer').region
                self.assertEqual(strip.height, 3)
                self.assertEqual(footer.bottom, 24)
                region = app.w(content).content_region
                self.assertGreater(region.height, 0)
                self.assertGreaterEqual(region.y, strip.bottom)
                self.assertLessEqual(region.bottom, footer.y)
                for name in ('prev-tab', 'next-tab', 'new-tab'):
                    self.assertEqual(app.w(name).region.y, strip.y + 1)
                if content == 'projects':
                    await pilot.press('enter')
            self.assertIn('Example', app.w('body').source)

    async def test_settings_dropdown_sizes_and_mouse(self):
        app = Trama(self.data)
        with patch("panel.preferences.installed",return_value=dict.fromkeys(TOOLS, True)), \
                patch("panel.preferences.fonts",return_value=[f"Font {i}" for i in range(18)]):
            async with app.run_test(size=(80,24)) as pilot:
                await pilot.press("f9")
                for name, count in (("theme",12), ("font",12), ("tool",5), ("language",2)):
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
        two = self.make_project('two')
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
            self.assertTrue(app.w('tree-branch').disabled)
            self.assertTrue(app.w('tree-project').has_class('selected'))
            await pilot.click('#tree-branch')
            self.assertEqual(app.w('tree').folder, self.project)
            self.assertFalse(app.branches)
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

    async def test_diff_without_branch(self):
        app = Trama(self.data)
        async with app.run_test(size=(80, 24)) as pilot:
            app.open_project(self.project)
            await pilot.press('f8')
            viewer = app.screen
            self.assertTrue(viewer.query_one('#since-base').disabled)
            await pilot.click('#since-base')
            self.assertTrue(viewer.query_one('#since-head').has_class('selected'))
            self.assertIn('Proyecto entero', str(viewer.query_one('#diff-info').content))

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
                tree = app.w('tree')
                self.assertEqual(tree.folder, branch.folder)
                self.assertTrue(app.w('tree-branch').has_class('selected'))
                with patch.object(tree, 'open_external') as opener:
                    await pilot.click('#tree-project')
                    self.assertEqual(tree.folder, self.project)
                    self.assertTrue(app.w('tree-project').has_class('selected'))
                    tree.action_expand()
                    await pilot.pause(.2)
                    await pilot.click('#tree-project')
                    self.assertEqual(tree.folder, self.project)
                    self.assertIn(self.project / 'openspec/changes', tree.paths)
                    await pilot.click('#tree-branch')
                    self.assertEqual(tree.folder, branch.folder)
                    self.assertTrue(app.w('tree-branch').has_class('selected'))
                    opener.assert_not_called()
                await pilot.click('#diff')
                viewer = app.screen
                self.assertIsInstance(viewer, DiffViewer)
                self.assertTrue(viewer.query_one('#since-base').has_class('selected'))
                self.assertEqual(viewer.comparison.files, [('a file','M'), ('b','M')])
                self.assertIn('+after', str(viewer.query_one('#patch').content))
                await pilot.click('#patch-files', offset=(1,1))
                self.assertIn('+second', str(viewer.query_one('#patch').content))
                await pilot.click('#since-head')
                self.assertEqual(viewer.comparison.files, [('b','M')])
                await pilot.click('#reload-diff')
                self.assertTrue(viewer.query_one('#since-head').has_class('selected'))
                self.assertEqual(viewer.comparison.files, [('b','M')])
                await pilot.click('#since-base')
                self.assertTrue(viewer.query_one('#since-base').has_class('selected'))
                self.assertEqual(viewer.comparison.files, [('a file','M'), ('b','M')])
                await pilot.click('#since-head')
                (branch.tree / 'b').write_text('deleted\n')
                await pilot.click('#reload-diff')
                self.assertFalse(viewer.comparison.files)
                await pilot.press('escape')
                self.assertEqual(len(app.screen_stack), 1)


class JobsNavigation(LocalProject, unittest.IsolatedAsyncioTestCase):
    async def test_global_tab(self):
        for width in (48, 120):
            app = Trama(self.data / str(width))
            with patch.object(app, "mux") as mux:
                mux.sessions.return_value = {"cx-test"}
                mux.frame.return_value = "0 0 0 0 0\nIdle"
                mux.run.return_value = "0\nIdle"
                async with app.run_test(size=(width, 30)) as pilot:
                    await pilot.click("#jobs")
                    tab = app.active_page
                    self.assertTrue(tab.jobs)
                    await pilot.press("ctrl+t")
                    self.assertTrue(app.at_home)
                    app.open_project(self.project)
                    selection = app.key
                    await pilot.press("alt+j")
                    self.assertIs(app.active_page, tab)
                    self.assertEqual(tab.origin, self.project)
                    await pilot.press("ctrl+pagedown")
                    self.assertEqual((app.project, app.key), (self.project, selection))
                    app.store.remember("cx-test", self.project, "free", "", [])
                    app.open_free_tab(app.store.active({"cx-test"})[0])
                    await pilot.press("alt+j")
                    self.assertIs(app.active_page, tab)
                    self.assertIsNone(tab.origin)
                    await pilot.press("ctrl+pageup", "ctrl+pageup")
                    self.assertEqual(app.agent.name, "cx-test")
                    for name in ("jobs", "connections"):
                        self.assertTrue(app.screen.region.contains_region(app.w(name).region))
                    with patch.object(app, "action_connections") as open_connections:
                        await pilot.click("#connections")
                        open_connections.assert_called_once()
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
