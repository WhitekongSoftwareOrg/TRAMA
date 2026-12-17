import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from subprocess import CompletedProcess

from textual.events import Paste
from textual.widgets import OptionList, Select, TextArea
from panel import repository as git, specs
from panel.app import Trama
from panel.agents import Tmux, FULL_PERMISSION_FLAGS
from panel.attachments import Attachment
from panel.clone import Clone, clone_repo, repo_name
from panel.git_ui import GitSetup
from panel.preferences import Preferences, Settings, TOOLS
from panel.services import containers, listening_ports
from panel.recent import SessionHistory
from panel.widgets import FreeSessionFolder, NewSpec


class ServiceTests(unittest.TestCase):
    def test_ports(self):
        sample = ('tcp LISTEN 0 128 127.0.0.1:8080 0.0.0.0:* users:(("node",pid=234,fd=5))\n'
                  'udp UNCONN 0 0 [::]:123 [::]:*\n')
        with patch("subprocess.run", return_value=CompletedProcess([], 0, sample, "")):
            self.assertEqual(listening_ports(), [(123, "UDP", "[::]", ""), (8080, "TCP", "127.0.0.1", "node")])

    def test_docker(self):
        with patch("shutil.which", return_value=None):
            self.assertIsNone(containers())
        sample = "web\tnginx:1\tUp 1 minute\t127.0.0.1:8080->80/tcp\ndb\timage\tUp 2 hours\t\n"
        with patch("shutil.which", return_value="/usr/bin/docker"), patch("subprocess.run", return_value=CompletedProcess([],0,sample,"")):
            self.assertEqual(containers()[0], ['web','nginx:1','Up 1 minute','127.0.0.1:8080->80/tcp'])
            self.assertEqual(containers()[1][-1], "")

    def test_url(self):
        for url in ("git@custom.example:org/name.git", "https://github.com/org/name/",
                    "ssh://git@custom.example:123/team/name.git", "git://host/name"):
            self.assertEqual(repo_name(url), "name")
        for invalid in ("ext::sh", "--help", "https://user:pass@host/secret.git", "https://host/..", ""):
            with self.assertRaises(git.GitError):
                repo_name(invalid)


class IssueLaunch(unittest.TestCase):
    def test_clients(self):
        mux = Tmux("test")
        project = Path("/project folder")
        image = Path("/data/screen.png")
        report = 'error $openspec-demo\n["/data/screen.png", "/data/app log"]'
        with patch("shutil.which", side_effect=lambda tool: tool), patch.object(mux, "spawn") as spawn, \
                patch("panel.agents.supports_full_permissions", return_value=True) as supports:
            for tool in ("codex", "claude", "pi", "opencode"):
                for full in (False, True):
                    with self.subTest(tool=tool, full=full):
                        mux.start(project, "issue", "", report, tool, images=(image,), full_permissions=full)
                        expected = [tool]
                        if tool == "codex":
                            expected.extend(["--no-daemon", "-C", str(project)])
                            if not full:
                                expected.extend(["--sandbox", "workspace-write"])
                        if full:
                            supports.assert_called_once_with(tool, tool, False)
                            if tool != "pi":
                                expected.append(FULL_PERMISSION_FLAGS[tool])
                        else:
                            supports.assert_not_called()
                        if tool == "codex":
                            expected.extend([f"--image={image}", "--"])
                        if tool == "opencode":
                            expected.append("--prompt")
                        expected.append(specs.prompt("issue", "", report))
                        spawn.assert_called_once_with(project, expected, openspec=False)
                        spawn.reset_mock()
                        supports.reset_mock()


class ExtraUI(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
        env.start()
        self.addCleanup(env.stop)
        self.project = self.root / "example folder"
        self.project.mkdir()
        git.configure(self.project, 'Test', 'test@example.org')
        self.app = Trama(self.root / "data")
        self.addCleanup(self.app.store.db.close)
        self.app.free_root = self.root / "Trama [test]"
        self.app.free_root.mkdir()

    async def test_free_session_folder(self):
        app = self.app
        installation = app.free_root
        chosen = []
        app.prefs.tool = "claude"
        self.enterContext(patch("panel.preferences.installed", return_value={"pi": True, "claude": True}))
        async with app.run_test(size=(80, 24)) as pilot:
            for language, project_label, installation_label in (
                ("es", "Proyecto actual", "Carpeta de Trama"),
                ("en", "Current project", "Trama folder"),
            ):
                app.prefs.language = language
                for mouse in (False, True):
                    for index, folder in enumerate((self.project, installation)):
                        app.push_screen(FreeSessionFolder(self.project, installation, *app.prefs.free_tools()),
                                        chosen.append)
                        await pilot.pause()
                        options = app.screen.query_one("#free-destination", OptionList)
                        self.assertIs(app.focused, options)
                        self.assertEqual([options.render_line(i).text.strip() for i in range(options.size.height)],
                                         [project_label, str(self.project), installation_label, str(installation)])
                        self.assertEqual(app.screen.query_one("#free-label").content,
                                         "Agente" if language == "es" else "Agent")
                        tool = app.screen.query_one(Select)
                        self.assertEqual(tool.value, "claude")
                        if mouse:
                            await pilot.click(tool)
                        else:
                            await pilot.press("tab", "enter")
                        menu = tool.query_one(OptionList)
                        self.assertEqual([str(menu.get_option_at_index(i).prompt) for i in range(menu.option_count)],
                                         ["Claude Code", "Pi"])
                        if mouse:
                            await pilot.click(menu, offset=(2, 2))
                        else:
                            await pilot.press("down", "enter", "tab")
                        self.assertEqual(tool.value, "pi")
                        self.assertFalse(chosen)
                        if mouse:
                            await pilot.click(options, offset=(2, 2 * index + 1))
                        else:
                            if index:
                                await pilot.press("down")
                            await pilot.press("enter")
                        self.assertEqual(chosen.pop(), (folder, "pi"))

    async def test_cancel_free_session(self):
        app = self.app
        self.enterContext(patch("panel.preferences.installed", return_value=dict.fromkeys(TOOLS, True)))
        app.prefs.free_tool = "pi"
        for name in ("first", "second"):
            (self.project / "openspec/changes" / name).mkdir(parents=True)
        with patch.object(app.mux, "start") as start, patch.object(app.store, "remember") as remember:
            async with app.run_test(size=(110, 32)) as pilot:
                app.open_project(self.project)
                app.select("changes/second")
                await pilot.pause()
                origin = app.active_page
                for shortcut in (False, True):
                    if shortcut:
                        await pilot.press("ctrl+n")
                    else:
                        await pilot.click("#free")
                    self.assertIsInstance(app.screen, FreeSessionFolder)
                    self.assertEqual(len(app.pages), 1)
                    start.assert_not_called()
                    await pilot.press("down", "tab", "enter", "down", "enter")
                    self.assertEqual(app.screen.query_one(Select).value, "opencode")
                    await pilot.press("escape")
                    self.assertEqual(app.prefs.free_tool, "pi")
                    self.assertEqual(len(app.screen_stack), 1)
                    self.assertEqual(len(app.pages), 1)
                    self.assertIs(app.active_page, origin)
                    self.assertEqual(app.current.key, "changes/second")
                    start.assert_not_called()
                    remember.assert_not_called()

    def mock_sessions(self, *names, app=None):
        self.enterContext(patch("panel.preferences.installed", return_value=dict.fromkeys(TOOLS, True)))
        mux = self.enterContext(patch.object(app or self.app, "mux"))
        mux.start.side_effect = names
        mux.sessions.return_value = set(names)
        mux.frame.return_value = "0 0 0 0 0\nIdle"
        mux.run.return_value = "0\nIdle"
        return mux

    async def test_issue_access_and_cancel(self):
        app = self.app
        app.prefs.tool = "claude"
        mux = self.mock_sessions("free")
        with patch("panel.widgets.read_clipboard", return_value=("", [Attachment("a.log", b"trace")])):
            async with app.run_test(size=(160, 32)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                self.assertIsNone(app.current)
                for mouse in (True, False):
                    if not mouse:
                        app.w("issue").focus()
                        await pilot.pause()
                    origin = app.active_page, app.key, app.focused
                    if mouse:
                        self.assertTrue(await pilot.click("#issue"))
                    else:
                        await pilot.press("enter")
                    self.assertIsInstance(app.screen, NewSpec)
                    self.assertIsInstance(app.focused, TextArea)
                    target = app.screen.query_one("#issue-target").content
                    self.assertIn(str(self.project), target)
                    self.assertIn("Claude Code", target)
                    await pilot.press("x", "ctrl+v")
                    if mouse:
                        await pilot.resize_terminal(48, 24)
                        await pilot.press("ctrl+v", "ctrl+v")
                        self.assertGreater(app.screen.query_one(TextArea).content_size.height, 1)
                        self.assertLessEqual(app.screen.query_one("#submit").region.bottom, 24)
                        await pilot.click("#cancel")
                        await pilot.resize_terminal(160, 32)
                        await pilot.pause()
                    else:
                        await pilot.press("escape")
                    self.assertEqual((app.active_page, app.key, app.focused), origin)
                    self.assertEqual(len(app.pages), 1)
                    self.assertFalse(app.store.active({"free"}))
                    mux.start.assert_not_called()
                await pilot.press("f1")
                for context in ("home", "free"):
                    self.assertTrue(app.at_home if context == "home" else app.active_page.free)
                    self.assertTrue(app.w("issue").disabled)
                    app.action_issue()
                    self.assertEqual(len(app.screen_stack), 1)
                    await pilot.press("ctrl+n")
                    self.assertIsInstance(app.screen, FreeSessionFolder)
                    await pilot.press("enter" if context == "home" else "escape")

    async def test_issue_tabs_and_history(self):
        app = self.app
        mux = self.mock_sessions("first", "second")
        mux.close.side_effect = mux.sessions.return_value.remove
        with patch("panel.app.shutil.which", return_value="/fake"), patch("panel.recent.history_index", return_value=([], {})):
            async with app.run_test(size=(120, 32)) as pilot:
                app.open_project(self.project)
                for name, report in [("first", "a"), ("second", "b")]:
                    app.switch_tab(0)
                    app.action_issue()
                    await pilot.press(report, "ctrl+s")
                    self.assertEqual(app.terminal.name_id, name)
                    self.assertIn("Incidencia", app.w("tabstrip").content.plain)
                    self.assertIn("Incidencia", app.agent_location(app.agent))
                self.assertEqual([call.args[3] for call in mux.start.call_args_list], ["a", "b"])
                self.assertEqual(app.store.free_tabs(), {"first", "second"})
                (self.project / "openspec/changes/parallel").mkdir(parents=True)
                app.switch_tab(0)
                app.poll()
                self.assertFalse(app.local_agents)
                self.assertEqual([a.key for a in app.store.active({"first", "second"})], ["", ""])
                for index, name in [(2, "second"), (1, "first")]:
                    app.switch_tab(index)
                    await pilot.press("x")
                    mux.send.assert_called_with(name, "x", True)
                await pilot.press("ctrl+w")
                mux.close.assert_called_once_with("first")
                self.assertEqual(app.store.free_tabs(), {"second"})
                app.switch_tab(0)
                await pilot.press("f3")
                self.assertEqual(app.screen.selected_entry().key, "second")
                self.assertIn("Incidencia", app.screen.items[0][2].plain)
                await pilot.press("enter")
                self.assertEqual(app.terminal.name_id, "second")
                self.assertEqual(len(app.pages), 2)
                self.assertEqual(mux.start.call_count, 2)

    async def test_issue_retry(self):
        app = self.app
        log = self.root / "missing.log"
        files = [Attachment(log.name, log)]
        mux = self.mock_sessions("success")
        mux.start.side_effect = [OSError("tmux"), "vanished", "success"]
        app.prefs.tool = "claude"
        with patch("panel.app.shutil.which", return_value="/fake") as which, \
                patch("panel.widgets.read_clipboard", return_value=("", files)), patch.object(app, "notify") as notify:
            async with app.run_test(size=(110, 30)) as pilot:
                app.open_project(self.project)
                origin = app.active_page
                app.action_issue()
                await pilot.press("a", "ctrl+v")
                for failure, lang, reason, calls in [
                    ("root", "es", "Carpeta no disponible", 0),
                    ("tool", "en", "Claude Code · Not installed", 0),
                    ("file", "es", "No se pudieron preparar los adjuntos", 0),
                    ("tmux", "en", "Could not start", 1),
                    ("vanished", "es", "No se pudo iniciar", 2),
                ]:
                    app.prefs.language = lang
                    which.side_effect = lambda tool: None if tool == "claude" and failure == "tool" else "/fake"
                    if calls:
                        log.write_text("trace")
                    with patch("panel.app.os.access", return_value=failure != "root"):
                        await pilot.press("ctrl+s")
                    self.assertIn(reason, notify.call_args.args[0])
                    if failure == "file":
                        self.assertIn(log.name, notify.call_args.args[0])
                    self.assertEqual(app.screen.query_one(TextArea).text, "a")
                    self.assertEqual(app.screen.attachments, files)
                    self.assertIs(app.active_page, origin)
                    self.assertEqual(len(app.pages), 1)
                    self.assertEqual(mux.start.call_count, calls)
                    self.assertEqual(app.store.db.execute("SELECT count(*) FROM agents").fetchone()[0], 0)
                    self.assertFalse(app.store.free_tabs())
                await pilot.press("ctrl+enter")
                self.assertEqual(app.agent.name, "success")
                self.assertEqual(mux.start.call_count, 3)
                self.assertEqual(app.store.free_tabs(), {"success"})
                self.assertIn(log.name, mux.start.call_args.args[3])

    async def test_issue_submission(self):
        app = self.app
        app.prefs.tool, app.prefs.free_tool = "claude", "pi"
        app.prefs.full_permissions = True
        app.prefs.save(app.store.home)
        mux = self.mock_sessions("report")
        with patch("panel.app.shutil.which", return_value="/fake"), patch.object(app, "workspace") as branch, \
                patch.object(specs, "prepare") as prepare:
            async with app.run_test() as pilot:
                app.open_project(self.project)
                app.action_issue()
                await pilot.pause()
                form = app.screen
                form.query_one(TextArea).load_text("error")
                form.action_submit()
                form.action_submit()
                await pilot.pause()
                mux.start.assert_called_once_with(self.project, "issue", "", "error", tool="claude",
                                                  language="es", images=(), full_permissions=True)
                self.assertEqual((app.agent.tool, app.agent.mode, app.agent.key), ("claude", "issue", ""))
                self.assertEqual(len(app.pages), 2)
                branch.assert_not_called()
                prepare.assert_not_called()
                await pilot.press("ctrl+n")
                self.assertEqual(app.screen.query_one(Select).value, "pi")
                self.assertEqual((app.prefs.tool, app.prefs.free_tool), ("claude", "pi"))
                saved = Preferences.load(app.store.home)
                self.assertEqual((saved.tool, saved.free_tool), ("claude", "pi"))

    async def test_free_session_without_active_project(self):
        app = self.app
        app.prefs.tool = "codex"
        mux = self.mock_sessions("from-home", "from-free")
        async with app.run_test(size=(80, 24)) as pilot:
            app.open_project(self.project)
            await pilot.press("f1")
            self.assertTrue(app.at_home)
            for language, name, label in (("es", "from-home", "Abrir"), ("en", "from-free", "Open")):
                app.prefs.language = language
                origin = app.active_page
                count = len(app.pages)
                starts = mux.start.call_count
                with patch.object(app.store, "remember") as remember:
                    await pilot.press("ctrl+n", "tab", "enter", "down", "enter", "escape")
                    self.assertIs(app.active_page, origin)
                    self.assertEqual(len(app.pages), count)
                    remember.assert_not_called()
                    self.assertEqual(mux.start.call_count, starts)
                await pilot.click("#free")
                self.assertIsInstance(app.screen, FreeSessionFolder)
                self.assertIn(str(app.free_root), app.screen.query_one("#free-path").content.plain)
                self.assertEqual(str(app.focused.label), label)
                if language == "es":
                    await pilot.press("tab", "enter", "down", "enter", "tab", "enter")
                else:
                    await pilot.click("#free-destination")
                self.assertEqual(len(app.screen_stack), 1)
                self.assertEqual(app.agent.name, name)
                self.assertIsNone(app.project)
                self.assertEqual(len(app.pages), count + 1)
            self.assertEqual(mux.start.call_args_list[0].kwargs["tool"], "claude")
            self.assertEqual(app.pages[0].path, self.project)
            self.assertEqual([call.args[0] for call in mux.start.call_args_list],
                             [app.free_root, app.free_root])
            self.assertEqual([agent.project for agent in app.agents], [app.free_root, app.free_root])

    async def test_free_session_destinations(self):
        app = self.app
        app.prefs.tool = "codex"
        other = self.root / "other"
        other.mkdir()
        git.configure(other, "Test", "test@example.org")
        (self.project / "openspec/changes/feature").mkdir(parents=True)
        branch = git.create_branch(self.project, app.store.home, specs.scan(self.project)[0])
        app.store.save_branch(self.project, branch)
        mux = self.mock_sessions("project1", "common1", "project2", "common2")
        self.enterContext(patch.object(app, "branch_states"))
        async with app.run_test(size=(110, 32)) as pilot:
            app.open_project(other)
            app.open_project(self.project)
            self.assertEqual(app.current.key, branch.key)
            self.assertTrue(app.current.path.is_relative_to(branch.folder))
            projects = app.store.projects()
            for origin, full_permissions in ((1, False), (0, True)):
                app.prefs.full_permissions = full_permissions
                app.switch_tab(origin)
                project, key = app.project, app.key
                for destination in (project, app.free_root):
                    count = len(app.pages)
                    await pilot.press("ctrl+n")
                    self.assertIsInstance(app.screen, FreeSessionFolder)
                    options = app.screen.query_one("#free-destination", OptionList)
                    self.assertEqual(options.render_line(1).text.strip(), str(project))
                    self.assertEqual(options.render_line(3).text.strip(), str(app.free_root))
                    app.screen.query_one(Select).value = "pi"
                    if destination == app.free_root:
                        await pilot.press("down")
                    await pilot.press("enter")
                    mux.start.assert_called_once_with(
                        destination, "free", "", tool="pi", language="es", full_permissions=full_permissions
                    )
                    mux.start.reset_mock()
                    self.assertEqual(len(app.pages), count + 1)
                    self.assertTrue(app.active_page.free)
                    self.assertEqual(app.agent.tool, "pi")
                    self.assertEqual(app.prefs.tool, "codex")
                    agent, = app.store.active({app.active_page.session})
                    self.assertEqual((agent.project, agent.mode, agent.key, agent.tool),
                                     (destination, "free", "", "pi"))
                    self.assertEqual(app.store.projects(), projects)
                    app.switch_tab(origin)
                    await pilot.pause()
                    self.assertEqual((app.project, app.key), (project, key))

    async def test_free_agent_across_projects_and_settings(self):
        app = self.app
        app.prefs.tool = "codex"
        self.mock_sessions("free-pi")
        async with app.run_test() as pilot:
            app.open_project(self.project)
            await pilot.press("ctrl+n")
            app.screen.query_one(Select).value = "pi"
            await pilot.press("enter")
            self.assertEqual(app.agent.tool, "pi")

        other = self.root / "other"
        other.mkdir()
        git.configure(other, "Test", "test@example.org")
        (other / "openspec/changes/feature").mkdir(parents=True)
        again = Trama(app.store.home)
        again.free_root = app.free_root
        mux = self.mock_sessions("edit", "develop", "create", app=again)
        async with again.run_test(size=(128, 40)) as pilot:
            again.open_project(other)
            await pilot.press("ctrl+n")
            self.assertEqual(again.screen.query_one(Select).value, "pi")
            options = again.screen.query_one("#free-destination", OptionList)
            self.assertEqual([options.render_line(i).text.strip() for i in (1, 3)],
                             [str(other), str(again.free_root)])
            await pilot.press("escape")
            with patch.object(specs, "prepare", return_value=[]), patch.object(again, "ensure_watcher"), \
                    patch("panel.app.shutil.which", return_value="/fake"):
                for mode in ("edit", "develop", "create"):
                    await again.launch(mode, "Example")
                    self.assertEqual((again.agent.mode, again.agent.tool), (mode, "codex"))
                    self.assertEqual(mux.start.call_args.args[4], "codex")
                    await pilot.press("f2")
            await pilot.press("f9")
            general = again.screen.query_one("#pick-tool", Select)
            self.assertEqual(general.value, "codex")
            general.value = "claude"
            await pilot.click("#save-settings")
            await pilot.press("ctrl+n")
            self.assertEqual(again.screen.query_one(Select).value, "pi")
            saved = Preferences.load(again.store.home)
            self.assertEqual((saved.tool, saved.free_tool), ("claude", "pi"))

    async def test_restoring_pi_keeps_new_free_agent(self):
        app = self.app
        mux = self.mock_sessions("old", "new")
        async with app.run_test() as pilot:
            for tool in ("pi", "opencode"):
                await pilot.press("ctrl+n")
                app.screen.query_one(Select).value = tool
                await pilot.press("enter")
                self.assertEqual(app.agent.tool, tool)
        again = Trama(app.store.home)
        again.free_root = app.free_root
        again.mux = mux
        async with again.run_test() as pilot:
            await pilot.press("ctrl+pagedown")
            self.assertEqual((again.agent.name, again.agent.tool), ("old", "pi"))
            await pilot.press("ctrl+n")
            self.assertEqual(again.screen.query_one(Select).value, "opencode")
            self.assertEqual(mux.start.call_count, 2)

    async def test_free_session_save_after_open(self):
        app = self.app
        app.prefs.tool, app.prefs.free_tool = "claude", "unknown"
        mux = self.mock_sessions("first", "second")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.press("ctrl+n")
            self.assertEqual(app.screen.query_one(Select).value, "claude")
            self.assertFalse((app.store.home / "settings.json").exists())
            await pilot.press("enter")
            saved = Preferences.load(app.store.home)
            self.assertEqual((saved.tool, saved.free_tool), ("claude", "claude"))
            origin = app.active_page
            with patch.object(mux, "start", side_effect=OSError("tmux")), patch.object(app, "notify") as notify:
                await pilot.press("ctrl+n")
                app.screen.query_one(Select).value = "pi"
                await pilot.press("enter")
                notify.assert_called_once_with("tmux", title="No se pudo abrir la sesión", severity="error")
            self.assertIs(app.active_page, origin)
            self.assertEqual(app.prefs.free_tool, "claude")
            self.assertEqual(Preferences.load(app.store.home).free_tool, "claude")
            app.prefs.language = "en"
            with patch.object(app.prefs, "save", side_effect=OSError), patch.object(app, "notify") as notify:
                await pilot.press("ctrl+n")
                app.screen.query_one(Select).value = "pi"
                await pilot.press("enter")
                notify.assert_called_once_with("Could not save the agent for free sessions.", severity="warning")
            self.assertEqual((app.agent.name, app.agent.tool), ("second", "pi"))
            self.assertIs(app.focused, app.terminal)
            self.assertEqual(app.store.free_tabs(), {"first", "second"})
            self.assertEqual(Preferences.load(app.store.home).free_tool, "claude")

    async def test_free_session_unavailable_tools(self):
        app = self.app
        app.prefs.tool, app.prefs.free_tool = "codex", "claude"
        with patch("panel.preferences.installed") as installed, patch.object(app.mux, "spawn") as spawn, \
                patch.object(app.store, "remember") as remember, patch.object(app.prefs, "save") as save:
            async with app.run_test(size=(80, 24)) as pilot:
                origin = app.active_page
                for language, unavailable, missing, title in (
                    ("es", "No hay agentes disponibles.", "Pi · no instalado", "No se pudo abrir la sesión"),
                    ("en", "No agents available.", "Pi · not installed", "Could not open session"),
                ):
                    app.prefs.language = language
                    installed.return_value = {}
                    with patch.object(app, "notify") as notify:
                        await pilot.press("ctrl+n")
                        notify.assert_called_once_with(unavailable, severity="warning")
                    self.assertEqual(len(app.screen_stack), 1)
                    installed.return_value = dict.fromkeys(TOOLS, True)
                    await pilot.press("ctrl+n")
                    app.screen.query_one(Select).value = "pi"
                    with patch("panel.agents.shutil.which", side_effect=lambda key: None if key == "pi" else "/fake"), \
                            patch.object(app, "notify") as notify:
                        await pilot.press("enter")
                        notify.assert_called_once_with(missing, title=title, severity="error")
                    self.assertIs(app.active_page, origin)
                    self.assertEqual(len(app.pages), 1)
                    self.assertEqual((app.prefs.tool, app.prefs.free_tool), ("codex", "claude"))
                    spawn.assert_not_called()
                    remember.assert_not_called()
                    save.assert_not_called()

    async def test_free_session_missing_destination(self):
        app = self.app
        app.prefs.tool, app.prefs.free_tool = "codex", "pi"
        self.enterContext(patch("panel.preferences.installed", return_value=dict.fromkeys(TOOLS, True)))
        async with app.run_test(size=(110, 32)) as pilot:
            app.open_project(self.project)
            origin = app.active_page
            with patch.object(app.mux, "start") as start, patch.object(app.store, "remember") as remember:
                for destination, language, message, title in (
                    (app.free_root, "es", "Carpeta no disponible", "No se pudo abrir la sesión"),
                    (self.project, "en", "Folder unavailable", "Could not open session"),
                ):
                    app.prefs.language = language
                    await pilot.press("ctrl+n")
                    self.assertIsInstance(app.screen, FreeSessionFolder)
                    app.screen.query_one(Select).value = "claude"
                    if destination == app.free_root:
                        await pilot.press("down")
                    moved = destination.rename(self.root / "moved")
                    with patch.object(app, "notify") as notify:
                        await pilot.press("enter")
                        notify.assert_called_once_with(f"{message} · {destination}", title=title, severity="error")
                    moved.rename(destination)
                    self.assertEqual((app.prefs.tool, app.prefs.free_tool), ("codex", "pi"))
                    self.assertIs(app.active_page, origin)
                    self.assertEqual(len(app.pages), 1)
                    start.assert_not_called()
                    remember.assert_not_called()

    async def test_unsupported_and_rejected_permissions(self):
        app = self.app
        app.free_root = self.project
        app.prefs.tool = "codex"
        app.prefs.full_permissions = True
        fake = self.root / "codex"
        active = set()
        launches = []

        def run(*cmd, **kwargs):
            if cmd[0] == "new-session":
                name = cmd[cmd.index("-s")+1]
                active.add(name)
                argv = cmd[cmd.index("/usr/bin/env"):cmd.index(";")]
                launches.append(argv)
                result = subprocess.run(argv, cwd=self.project, capture_output=True, text=True, timeout=2)
                frame.return_value = f"0 0 0 0 {int(bool(result.returncode))}\n{result.stderr}"
                self.assertIn("remain-on-exit", cmd)
            return ""

        with patch.dict(os.environ, PATH=str(self.root)+":"+os.environ["PATH"]), \
                patch.object(app.mux, "run", side_effect=run), patch.object(app.mux, "sessions", return_value=active), \
                patch.object(app.mux, "frame") as frame, patch.object(app, "notify") as notify, \
                patch.object(app.mux, "send") as send, patch.object(app.mux, "paste") as paste:
            async with app.run_test(size=(128, 36)) as pilot:
                fake.write_text('#!/bin/sh\nif [ "$1" = --help ]; then echo "  --sandbox"; fi\n')
                fake.chmod(0o700)
                for language, message in (("es", "Codex usará sus permisos habituales"),
                                          ("en", "Codex will use its usual permissions")):
                    app.prefs.language = language
                    notify.reset_mock()
                    await pilot.press("ctrl+n", "enter")
                    notify.assert_called_once()
                    self.assertIn(message, notify.call_args.args[0])
                    self.assertEqual(launches[-1][-2:], ("--sandbox", "workspace-write"))
                fake.write_text('#!/bin/sh\nif [ "$1" = --help ]; then echo "  --dangerously-bypass-approvals-and-sandbox"; '
                                'exit 0; fi\necho "Denied by policy" >&2\nexit 1\n')
                await pilot.press("ctrl+n", "enter")
                await pilot.pause(.2)
                self.assertTrue(app.terminal.dead)
                self.assertIn("Denied by policy", str(app.terminal.content))
                self.assertEqual(launches[-1][-1], "--dangerously-bypass-approvals-and-sandbox")
                self.assertEqual(len(launches), 3)
                send.assert_not_called()
                paste.assert_not_called()

    async def test_shell_permissions(self):
        app = self.app
        app.prefs.full_permissions = True
        with patch.dict(os.environ, SHELL="/bin/sh"), patch.object(app.mux, "sessions", return_value=set()), \
                patch.object(app.mux, "run", return_value="") as run, \
                patch("panel.agents.supports_full_permissions") as permissions:
            async with app.run_test(size=(128, 32)) as pilot:
                app.open_project(self.project)
                await pilot.press("f5")
                permissions.assert_not_called()
                cmd, = [call.args for call in run.call_args_list if call.args[0] == "new-session"]
                self.assertEqual(cmd[cmd.index("/usr/bin/env"):cmd.index(";")],
                                 ("/usr/bin/env", "TERM=tmux-256color", "/bin/sh", "-i"))

    def make_document(self):
        folder = self.project / "openspec/changes/hello"
        folder.mkdir(parents=True)
        (folder / "proposal.md").write_text("# Ejemplo\n\n" + "Contenido\n\n" * 50)

    async def test_shell_center_with_worktree(self):
        app = self.app
        self.make_document()
        git.git(self.project, "add", ".")
        git.git(self.project, "commit", "-qm", "Initial")
        branch = git.create_branch(self.project, app.store.home, specs.scan(self.project)[0])
        app.store.save_branch(self.project, branch)
        with patch.object(app.mux, "sessions", return_value={"shell"}), \
                patch.object(app.mux, "start", return_value="shell") as start, \
                patch.object(app.mux, "frame", return_value="0 0 1 0 0\n$"):
            async with app.run_test(size=(128, 32)) as pilot:
                app.open_project(self.project)
                self.assertEqual(app.current.branch, branch.name)
                await pilot.press("f5")
                self.assertIs(app.focused, app.terminal)
                self.assertEqual(app.agent.name, "shell")
                self.assertFalse(app.w("shell-panel").display)
                await pilot.press("f2")
                self.assertTrue(await pilot.click("#shell"))
                self.assertIs(app.focused, app.terminal)
                self.assertEqual(app.agent.name, "shell")
                self.assertTrue(await pilot.click("#leave"))
                self.assertIsNone(app.agent)
                start.assert_called_once_with(self.project, "shell", "", tool="shell", language="es", full_permissions=False)

    async def test_bottom_layout(self):
        app = self.app
        self.make_document()
        app.prefs.shell_layout = "bottom"
        app.store.remember("shell", self.project, "shell", "", [], "shell")
        app.store.remember("chat", self.project, "edit", "changes/hello", [], "codex")
        with patch.object(app.mux, "sessions", return_value={"shell", "chat"}), \
                patch.object(app.mux, "frame", return_value="0 0 1 0 0\n$"):
            async with app.run_test(size=(128, 32)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                await pilot.click("#shell")
                panel = app.w("shell-panel")
                for upper in (app.w("reader"), app.terminal):
                    if upper is app.terminal:
                        app.connect(next(a for a in app.agents if a.name == "chat"))
                        await pilot.press("f5")
                    for width, height in ((128, 32), (80, 24), (128, 32)):
                        await pilot.resize_terminal(width, height)
                        await pilot.pause(.25)
                        self.assertIs(app.focused, app.bottom)
                        self.assertGreaterEqual(upper.content_size.height, 2)
                        self.assertLessEqual(upper.region.bottom, panel.region.y)
                        self.assertEqual(panel.region.bottom, app.w("center").region.bottom)
                        self.assertTrue(panel.region.contains_region(app.w("hide-shell").region))
                        self.assertGreaterEqual(app.bottom.content_size.height, 2)
                        self.assertTrue(app.screen.region.contains_region(app.bottom.region))
                    self.assertTrue(await pilot.click("#hide-shell"))
                    self.assertIs(app.focused, upper)
                    self.assertFalse(panel.display)

    async def test_bottom_keeps_end_of_document(self):
        app = self.app
        self.make_document()
        app.prefs.shell_layout = "bottom"
        app.store.remember("shell", self.project, "shell", "", [], "shell")
        with patch.object(app.mux, "sessions", return_value={"shell"}), \
                patch.object(app.mux, "frame", return_value="0 0 1 0 0\n$"):
            async with app.run_test(size=(80, 24)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                reader = app.w("reader")
                reader.scroll_end(animate=False)
                await pilot.pause()
                position = reader.scroll_y
                self.assertGreater(position, 0)
                await pilot.press("f5")
                await pilot.pause(.3)
                self.assertEqual(reader.scroll_y, position)
                await pilot.press("f5")
                self.assertEqual(reader.scroll_y, position)

    @unittest.skipUnless(os.getenv("TRAMA_TEST_TMUX"), "requiere sockets de tmux")
    async def test_bottom_focus_and_exit(self):
        app = self.app
        self.make_document()
        app.prefs.shell_layout = "bottom"
        app.mux.env.update(HOME=str(self.root), HISTFILE="/dev/null")
        self.addCleanup(app.mux.run, "kill-server", optional=True)
        with patch.dict(os.environ, HOME=str(self.root), SHELL="/bin/bash"):
            async with app.run_test(size=(128, 32)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                reader = app.w("reader")
                reader.scroll_to(y=16, animate=False)
                await pilot.pause()
                self.assertEqual(reader.scroll_y, 16)
                await pilot.press("f5")
                shell = app.bottom.name_id
                self.assertTrue(shell)
                reader.focus()
                await pilot.press("f5")
                self.assertIs(app.focused, app.bottom)
                await pilot.press("f5")
                self.assertIs(app.focused, reader)
                self.assertEqual(reader.scroll_y, 16)
                self.assertFalse(app.w("shell-panel").display)
                self.assertTrue(await pilot.click("#shell"))
                self.assertEqual(app.bottom.name_id, shell)
                await pilot.click("#hide-shell")
                self.assertEqual(reader.scroll_y, 16)
                self.assertIs(app.focused, reader)
                await pilot.press("f5")
                self.assertEqual(app.bottom.name_id, shell)
                await pilot.press("e", "x", "i", "t", "enter")
                await pilot.pause(1.1)
                self.assertFalse(app.w("shell-panel").display)
                self.assertIs(app.focused, reader)
                self.assertNotIn(shell, app.mux.sessions())
                await pilot.press("f5")
                self.assertNotEqual(app.bottom.name_id, shell)
                self.assertEqual(app.mux.sessions(), {app.bottom.name_id})
                cwd = app.mux.run("display-message", "-p", "-t", app.bottom.name_id, "#{pane_current_path}")
                self.assertEqual(cwd.strip(), str(self.project))

    async def test_shell_history_across_tabs(self):
        self.enterContext(patch("panel.preferences.installed", return_value={"codex": True}))
        app = self.app
        self.make_document()
        other = self.root / "otro"
        other.mkdir()
        git.configure(other, "Test", "test@example.org")
        app.prefs.shell_layout = "bottom"
        app.store.remember("chat", self.project, "edit", "changes/hello", [], "codex")
        app.store.remember("primer", self.project, "shell", "", [], "shell")
        app.store.remember("segundo", other, "shell", "", [], "shell")
        with patch.dict(os.environ, HOME=str(self.root)), \
                patch.object(app.mux, "sessions", return_value={"chat", "primer", "segundo", "libre"}), \
                patch.object(app.mux, "start", return_value="libre") as start, \
                patch.object(app.mux, "frame", return_value="0 0 1 0 0\n$"):
            async with app.run_test(size=(128, 32)) as pilot:
                app.open_project(self.project)
                app.connect(next(a for a in app.agents if a.name == "chat"))
                await pilot.press("f5")
                self.assertEqual(app.bottom.name_id, "primer")
                app.open_project(other)
                self.assertFalse(app.w("shell-panel").display)
                await pilot.press("f5")
                self.assertEqual(app.bottom.name_id, "segundo")
                await pilot.press("f3")
                app.screen.query_one("#session-search").value = "primer"
                await pilot.pause()
                await pilot.press("enter")
                self.assertEqual(app.project, self.project)
                self.assertEqual(app.active_page.session, "chat")
                self.assertEqual(app.terminal.name_id, "chat")
                self.assertEqual(app.bottom.name_id, "primer")
                self.assertIs(app.focused, app.bottom)
                await pilot.press("ctrl+n", "down", "enter")
                self.assertTrue(app.active_page.free)
                self.assertFalse(app.w("shell-panel").display)
                self.assertEqual(app.agent.name, "libre")
                self.assertIs(app.focused, app.terminal)
                app.prefs.shell_layout = "center"
                await pilot.press("f3")
                app.screen.query_one("#session-search").value = "segundo"
                await pilot.pause()
                await pilot.press("enter")
                self.assertEqual(app.project, other)
                self.assertEqual(app.agent.name, "segundo")
                self.assertIs(app.focused, app.terminal)
                self.assertFalse(app.w("shell-panel").display)
                self.assertEqual(len(app.pages), 3)
                start.assert_called_once_with(app.free_root, "free", "", tool=app.prefs.tool, language="es", full_permissions=False)

    @unittest.skipUnless(os.getenv("TRAMA_TEST_TMUX"), "requiere sockets de tmux")
    async def test_live_shell_changes_layout(self):
        app = self.app
        self.make_document()
        sub = self.project / "sub"
        sub.mkdir()
        app.prefs.shell_layout = "bottom"
        app.mux.env.update(HOME=str(self.root), HISTFILE="/dev/null", PS1="$ ")
        self.addCleanup(app.mux.run, "kill-server", optional=True)
        with patch.dict(os.environ, HOME=str(self.root), SHELL="/bin/bash"):
            chat = app.mux.spawn(self.project, ["/bin/sh", "-c", "echo Conversación && cat"])
            app.store.remember(chat, self.project, "edit", "changes/hello", [], "codex")
            async with app.run_test(size=(128, 32)) as pilot:
                app.open_project(self.project)
                app.connect(next(a for a in app.agents if a.name == chat))
                await pilot.press("f5")
                await pilot.pause(.3)
                shell = app.bottom.name_id
                self.assertIn("Conversación", str(app.terminal.content))
                self.assertEqual(app.terminal.last_size, tuple(app.terminal.content_size))
                self.assertEqual(app.bottom.last_size, tuple(app.bottom.content_size))

                async def run(command):
                    app.mux.paste(shell, command)
                    app.mux.send(shell, "Enter")
                    await pilot.pause(.2)

                await run("pwd > inicio && echo $$ >> inicio && cd sub")
                cwd, pid = (self.project / "inicio").read_text().splitlines()
                self.assertEqual(cwd, str(self.project))
                await pilot.press("f5")
                self.assertIs(app.focused, app.terminal)
                await run("echo SALIDA_$((6*7))")
                self.assertFalse(app.w("shell-panel").display)
                await pilot.press("f5")
                await pilot.pause(.3)
                self.assertEqual(app.bottom.name_id, shell)
                self.assertIn("SALIDA_42", str(app.bottom.content))
                await run("pwd > vuelta && echo $$ >> vuelta")
                self.assertEqual((sub / "vuelta").read_text().splitlines(), [str(sub), pid])

                await pilot.press("f9")
                app.screen.query_one("#pick-shell-layout").value = "center"
                app.screen.query_one("#pick-language").value = "en"
                await pilot.click("#save-settings")
                self.assertEqual(str(app.w("hide-shell").label), "Hide")
                self.assertEqual(app.bottom.name_id, shell)
                self.assertEqual(app.agent.name, chat)
                await pilot.click("#hide-shell")
                await pilot.press("f5")
                self.assertFalse(app.bottom.name_id)
                self.assertIs(app.focused, app.terminal)
                self.assertEqual(app.terminal.name_id, shell)
                await run("pwd > centro && echo $$ >> centro")
                self.assertEqual((sub / "centro").read_text().splitlines(), [str(sub), pid])
                await pilot.press("f9")
                app.screen.query_one("#pick-shell-layout").value = "bottom"
                await pilot.click("#save-settings")
                self.assertEqual(app.agent.name, shell)
                await pilot.press("f5")
                self.assertIsNone(app.agent)
                self.assertTrue(app.w("detail").display)
                self.assertFalse(app.terminal.name_id)
                self.assertEqual(app.bottom.name_id, shell)
                self.assertEqual(app.mux.sessions(), {chat, shell})

    async def test_clone(self):
        folder = self.project / "openspec/changes/hello"
        folder.mkdir(parents=True)
        (folder / "tasks.md").write_text("- [ ] Item")
        git.git(self.project, "add", ".")
        git.git(self.project, "commit", "-qm", "Initial")
        app = self.app
        app.start = self.root / "projects"
        app.start.mkdir()
        url = self.project.as_uri()
        with patch.object(app, "probe_access"), patch.object(git, "identity", return_value=("Test","test@example.org")):
            async with app.run_test(size=(110,33)) as pilot:
                await pilot.click("#clone")
                self.assertIsInstance(app.screen, Clone)
                with patch("panel.clone.read_clipboard", return_value=(url+"\n", [])):
                    await pilot.press("ctrl+v")
                self.assertEqual(app.screen.query_one("#repo-url").value, url)
                self.assertIsNone(app.project)
                await pilot.press("enter")
                await pilot.pause(.3)
                self.assertEqual(app.project, app.start/self.project.name)
                self.assertEqual(app.current.title, "hello")
                self.assertEqual(git.git(app.project, "remote", "get-url", "origin"),url)
                with self.assertRaises(git.GitError):
                    await clone_repo(url, app.start)
                self.assertTrue((app.project/"openspec/changes/hello/tasks.md").exists())

    async def test_clone_paste(self):
        app = self.app
        https = "https://example.org/team/project.git"
        ssh = "git@example.org:team/other.git"
        async with app.run_test(size=(80,24)) as pilot:
            await pilot.press("c")
            panel = app.screen
            url = panel.query_one("#repo-url")
            parent = panel.query_one("#repo-parent")
            self.assertIs(app.focused, url)
            url.post_message(Paste(https + "\n"))
            await pilot.pause()
            self.assertEqual(url.value, https)
            parent.focus()
            await pilot.pause()
            with patch("panel.clone.read_clipboard", return_value=(str(self.root), [])):
                await pilot.press("ctrl+v")
            self.assertEqual(parent.value, str(self.root))
            with patch("panel.clone.read_clipboard", return_value=(ssh + "\nignored", [])) as clip:
                await pilot.click("#paste-url")
                clip.assert_called_once_with(text_only=True)
            self.assertIs(app.focused, url)
            self.assertEqual(url.value, ssh)
            self.assertIn(str(self.root / "other"), str(panel.query_one("#clone-note").content))
            self.assertIsNone(panel.worker)
            with patch("panel.clone.read_clipboard", side_effect=OSError), patch.object(panel, "notify") as warn:
                await pilot.press("ctrl+v")
                warn.assert_called_once()
            self.assertEqual(url.value, ssh)
            url.selection = type(url.selection)(ssh.index("other"), ssh.index(".git"))
            app.copy_to_clipboard("copied")
            with patch("panel.clone.read_clipboard", return_value=("", [])):
                await pilot.press("ctrl+v")
            self.assertEqual(url.value, ssh.replace("other", "copied"))

    async def test_clone_failure_and_retry(self):
        target = self.root / "failed"
        with self.assertRaises(git.GitError):
            await clone_repo((self.root / "missing/failed.git").as_uri(), self.root)
        self.assertFalse(target.exists())
        async with self.app.run_test(size=(80,24)) as pilot:
            await pilot.press("c")
            self.app.screen.query_one("#repo-url").value = "--help"
            await pilot.click("#clone-go")
            await pilot.pause()
            self.assertIn("URL", str(self.app.screen.query_one("#clone-note").content))
            self.assertFalse(self.app.screen.query_one("#clone-go").disabled)
            await pilot.press("escape")
            self.assertEqual(self.app.projects, [])

    @unittest.skipUnless(os.getenv('TRAMA_TEST_TMUX'), 'requiere hilos de integración')
    async def test_services_worker(self):
        app = self.app
        with patch("panel.services.listening_ports",return_value=[(4321,"TCP","127.0.0.1","app")]) as ports, \
                patch("panel.services.containers", side_effect=PermissionError()):
            async with app.run_test(size=(150,32)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                ports.assert_not_called()
                await pilot.click("#show-services")
                await pilot.pause(.2)
                self.assertIn("4321", str(app.w("port-data").content))
                self.assertIn("permisos", str(app.w("docker-data").content))
                await pilot.press("f12")
                app.w("service-list").next_read = 0
                app.poll()
                ports.assert_called_once()

    async def test_settings_and_services(self):
        app = self.app
        async with app.run_test(size=(170,35)) as pilot:
            app.open_project(self.project)
            await pilot.press('f9')
            self.assertIsInstance(app.screen, Settings)
            await pilot.click('#settings-git')
            self.assertIsInstance(app.screen, GitSetup)
            await pilot.press('escape')
            self.assertIsInstance(app.screen, Settings)
            await pilot.press('escape')
            self.assertFalse(app.w("files").display)
            self.assertFalse(app.w("services").display)
            panel = app.w("service-list")
            with patch.object(panel, "refresh_data"):
                await pilot.press("f12")
                panel.render_data([(5012, "TCP", "*", "python"), (22, "TCP", "*", "sshd"), (3000, "TCP", "*", "node")], [["web","nginx","Up","5012->80"]])
                self.assertTrue(app.w("services").display)
                self.assertIn("python",str(app.w("port-data").content))
                self.assertIn("5012->80",str(app.w("docker-data").content))
                await pilot.press("f7")
                self.assertTrue(app.w("files").display and app.w("services").display)
                await pilot.click("#hide-services")
                self.assertFalse(app.w("services").display)
                await pilot.resize_terminal(80,24)
                await pilot.press("f12")
                self.assertEqual(app.view, "services")
                await pilot.press("escape")
                self.assertFalse(app.w("services").display)

    @unittest.skipUnless(os.getenv('TRAMA_TEST_TMUX'), 'requiere sockets de tmux')
    async def test_rejected_permissions_in_tmux(self):
        app = self.app
        app.free_root = self.project
        app.prefs.tool = "claude"
        app.prefs.full_permissions = True
        fake = self.root / "claude"
        fake.write_text("""#!/bin/sh
if [ "$1" = --help ]; then
    echo "  --dangerously-skip-permissions"
    exit 0
fi
echo "$*" >> launches
echo "Denied by policy" >&2
exit 1
""")
        fake.chmod(0o700)
        self.addCleanup(app.mux.run, "kill-server", optional=True)
        with patch.dict(os.environ, PATH=str(self.root)+":"+os.environ["PATH"]):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.press("ctrl+n", "enter")
                for _ in range(20):
                    await pilot.pause(.1)
                    if app.terminal.dead:
                        break
                self.assertTrue(app.terminal.dead)
                self.assertIn("Denied by policy", str(app.terminal.content))
                self.assertEqual((self.project / "launches").read_text().splitlines(),
                                 ["--dangerously-skip-permissions"])

    @unittest.skipUnless(os.getenv('TRAMA_TEST_TMUX'), 'requiere sockets de tmux')
    async def test_saved_permissions_in_tmux(self):
        app = self.app
        app.free_root = self.project
        app.prefs.tool = "codex"
        config = self.root / ".codex/config.toml"
        config.parent.mkdir()
        config.write_text("# original")
        fake = self.root / "codex"
        fake.write_text("""#!/bin/sh
if [ "$1" = --help ]; then
    echo "  --dangerously-bypass-approvals-and-sandbox"
    exit 0
fi
echo "$*" >> launches
cat
""")
        fake.chmod(0o700)
        self.addCleanup(app.mux.run, "kill-server", optional=True)
        app.mux.env.update(HOME=str(self.root), CODEX_HOME=str(config.parent))
        with patch.dict(os.environ, PATH=str(self.root)+":"+os.environ["PATH"], CODEX_HOME=str(config.parent)):
            async with app.run_test(size=(128, 40)) as pilot:
                for enabled in (True, True, False):
                    if app.prefs.full_permissions != enabled:
                        await pilot.press("f9")
                        await pilot.click("#full-permissions")
                        await pilot.click("#save-settings")
                    await pilot.press("ctrl+n", "enter")
                    await pilot.pause(.2)
                self.assertEqual(len(app.mux.sessions()), 3)
                base = f"--no-daemon -C {self.project} "
                full = base + "--dangerously-bypass-approvals-and-sandbox"
                self.assertEqual((self.project / "launches").read_text().splitlines(),
                                 [full, full, base + "--sandbox workspace-write"])
                self.assertEqual(config.read_text(), "# original")

    @unittest.skipUnless(os.getenv('TRAMA_TEST_TMUX'), 'requiere sockets de tmux')
    async def test_independent_sessions(self):
        app = self.app
        app.prefs.tool = "codex"
        fake = self.root / "codex"
        fake.write_text('#!/bin/sh\npwd > where\nprintf "%s\\n" "$@" > args\ncat\n')
        fake.chmod(0o700)
        self.addCleanup(app.mux.run, "kill-server", optional=True)
        app.mux.env["HOME"] = str(self.root)
        app.mux.env["HISTFILE"] = "/dev/null"  # Avoid a history write racing temporary folder cleanup.
        with patch.dict(os.environ, PATH=str(self.root)+":"+os.environ["PATH"], SHELL="/bin/bash"):
            async with app.run_test(size=(128,32)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                self.assertTrue(await pilot.click("#shell"))
                await pilot.pause(.2)
                self.assertEqual(app.agent.mode, "shell")
                shell = app.agent.name
                app.mux.paste(shell, "pwd > shellpwd")
                app.mux.send(shell, "Enter")
                await pilot.pause(.2)
                self.assertEqual((self.project/"shellpwd").read_text().strip(), str(self.project))
                await pilot.press("f2")
                await pilot.click("#free")
                self.assertIsInstance(app.screen, FreeSessionFolder)
                await pilot.press("enter")
                await pilot.pause(.2)
                self.assertEqual(app.agent.mode, "free")
                first = app.agent.name
                self.assertIsNone(app.project)
                self.assertEqual(app.focused, app.terminal)
                await pilot.press("ctrl+pageup")
                self.assertEqual(app.project, self.project)
                await pilot.press("ctrl+n")
                self.assertIsInstance(app.screen, FreeSessionFolder)
                await pilot.press("down", "enter")
                await pilot.pause(.2)
                second = app.agent.name
                self.assertNotEqual(first, second)
                self.assertEqual(len(app.pages), 3)
                for name, folder in ((first, self.project), (second, app.free_root)):
                    agent, = app.store.active({name})
                    self.assertEqual((agent.mode, agent.key, agent.project), ("free", "", folder))
                    self.assertEqual((folder / "where").read_text().strip(), str(agent.project))
                    self.assertNotIn("openspec", (folder / "args").read_text().lower())
                self.assertEqual(app.store.projects(), [self.project])
                await pilot.press("ctrl+pageup")
                self.assertEqual(app.agent.name, first)
                await pilot.press("f1")
                self.assertTrue(app.at_home)
                self.assertEqual(len(app.pages), 4)
                await pilot.click("#tabstrip",offset=(2,0))
                self.assertEqual(app.project, self.project)
                self.assertFalse((self.project/"openspec").exists())
                self.assertFalse(app.branches)
                await pilot.press("f5")
                self.assertEqual(app.agent.name, shell)
                await pilot.press("f9")
                self.assertFalse(app.screen.query("#settings-agents"))
                await pilot.press("escape", "f3")
                self.assertIsInstance(app.screen, SessionHistory)
                await pilot.press("enter")
                self.assertEqual(app.agent.mode, "free")
                self.assertFalse(app.agent.key)
                await pilot.press("f10")
            self.assertEqual(app.mux.sessions(), {shell, first, second})
            again = Trama(app.store.home)
            async with again.run_test(size=(128,32)) as pilot:
                self.assertTrue(again.at_home)
                self.assertEqual({t.session for t in again.pages if t.free}, {first,second})
                for name, folder in ((first, self.project), (second, app.free_root)):
                    await pilot.press("ctrl+pagedown")
                    self.assertEqual((again.agent.name, again.agent.project), (name, folder))
                    self.assertIsNone(again.project)
                    self.assertEqual(again.focused, again.terminal)
                await pilot.press("ctrl+pageup")
                await pilot.press("ctrl+w")
                self.assertEqual(again.mux.sessions(), {shell, second})
                await pilot.press("f10")
            restored = Trama(app.store.home)
            async with restored.run_test(size=(128,32)) as pilot:
                self.assertEqual([t.session for t in restored.pages if t.free], [second])
                await pilot.pause()
                restored.poll()
                _, right, _ = restored.w("tabstrip").hits[1]
                await pilot.click("#tabstrip", offset=(right-2,0))
                self.assertEqual(restored.mux.sessions(), {shell})
                self.assertTrue(restored.at_home)
