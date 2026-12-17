import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from subprocess import CompletedProcess

from textual.events import Paste
from panel import repository as git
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

    async def test_port_tabs(self):
        app = self.app
        ports = [(port, "TCP", "localhost", "") for port in (22, 3000, 5173)]
        with patch("panel.services.listening_ports", return_value=ports), \
                patch("panel.services.containers", return_value=[("web", "nginx", "Up", "8080->80")]):
            async with app.run_test(size=(148, 38)) as pilot:
                app.open_project(self.project)
                await pilot.press("f12")
                await app.workers.wait_for_complete()
                for action in (None, "all-ports", "dev-ports"):
                    if action:
                        await pilot.click("#" + action)
                    show_all = action == "all-ports"
                    self.assertTrue(app.w("services").display)
                    self.assertEqual(app.w("all-ports").has_class("selected"), show_all)
                    self.assertEqual(app.w("dev-ports").has_class("selected"), not show_all)
                    listing = str(app.w("port-data").content)
                    self.assertEqual("22 TCP" in listing, show_all)
                    self.assertIn("3000 TCP", listing)
                    self.assertIn("5173 TCP", listing)
                    self.assertIn("web", str(app.w("docker-data").content))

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
