import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from subprocess import CompletedProcess

from textual.events import Paste
from panel import repository as git, specs
from panel.app import Trama
from panel.clone import Clone, clone_repo, repo_name
from panel.git_ui import GitSetup
from panel.preferences import Settings
from panel.services import containers, listening_ports
from panel.recent import SessionHistory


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
                start.assert_called_once_with(self.project, "shell", "", tool="shell", language="es")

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
                await pilot.press("ctrl+n")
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
                start.assert_called_once_with(app.free_root, "free", "", tool=app.prefs.tool, language="es")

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
    async def test_independent_sessions(self):
        app = self.app
        app.free_root = self.root / "installed"
        app.free_root.mkdir()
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
                await pilot.pause(.2)
                self.assertEqual(app.agent.mode, "free")
                first = app.agent.name
                self.assertIsNone(app.project)
                self.assertEqual(app.focused, app.terminal)
                self.assertEqual((app.free_root/"where").read_text().strip(), str(app.free_root))
                self.assertNotIn("openspec", (app.free_root/"args").read_text().lower())
                self.assertNotIn(app.free_root, app.store.projects())
                await pilot.press("ctrl+n")
                second = app.agent.name
                self.assertNotEqual(first, second)
                self.assertEqual(len(app.pages), 3)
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
            self.assertEqual(len(app.mux.sessions()),3)
            again = Trama(app.store.home)
            async with again.run_test(size=(128,32)) as pilot:
                self.assertTrue(again.at_home)
                self.assertEqual({t.session for t in again.pages if t.free}, {first,second})
                await pilot.press("ctrl+pagedown")
                self.assertEqual(again.agent.name,first)
                self.assertEqual(again.focused,again.terminal)
                await pilot.press("ctrl+w")
                self.assertIn(first,again.mux.sessions())
