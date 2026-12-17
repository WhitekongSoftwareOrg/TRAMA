import os
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import subprocess

from panel import repository as git, specs
from panel.app import Trama
from panel.pulls import Forge, PullRequest, push_for_review, remote_base
from panel.scenery import SCENES, load_scene, palette
from textual.widgets import Link


class ProviderTests(unittest.TestCase):
    def test_create_and_reuse(self):
        for url, tool, key, page in [
                ('git@github.com:org/demo.git','gh','html_url','https://github.com/org/demo/pull/42'),
                ('https://gitlab.com/group/sub/demo.git','glab','web_url','https://gitlab.com/group/sub/demo/-/merge_requests/42')]:
            provider = Forge.parse(url)
            self.assertEqual(provider.cli,tool)
            info = (dict(head=dict(ref="spec/azul", repo=dict(full_name="org/demo"))) if tool == "gh"
                    else dict(source_branch="spec/azul", source_project_id=5, target_project_id=5))
            responses = [[], {key:page}, [{key:page, **info}]]
            with patch('panel.pulls.subprocess.run', side_effect=[
                    subprocess.CompletedProcess([],0,json.dumps(r).encode()) for r in responses]) as api:
                for _ in range(2):
                    status, result = provider.request('spec/azul','main','Title','Body')
                    self.assertEqual(result,page)
                self.assertIn('existe',status)
                self.assertEqual(api.call_count,3)
                args = api.call_args_list[1]
                self.assertIn('POST',args.args[0])
                self.assertEqual(args.args[0][0],tool)
                fields = json.loads(args.kwargs['input'])
                self.assertEqual(fields['head' if tool == 'gh' else 'source_branch'], 'spec/azul')
                self.assertEqual(fields['base' if tool == 'gh' else 'target_branch'], 'main')

    def test_reuses_closed_request_without_cli_and_ignores_forks(self):
        forge = Forge.parse('git@github.com:org/demo.git')
        url = 'https://github.com/org/demo/pull/42'
        rows = [dict(state="closed", html_url=url, head=dict(ref="spec/a", repo=dict(full_name=repo)))
                for repo in ["fork/demo", "org/demo"]]
        with patch.object(Forge, "api", side_effect=git.GitError()), patch("panel.pulls.urlopen") as web:
            read = web.return_value.__enter__.return_value.read
            read.return_value = json.dumps(rows[:1])
            self.assertEqual(forge.find("spec/a"), "")
            read.return_value = json.dumps(rows)
            self.assertEqual(forge.find("spec/a"), url)
            self.assertIn("state=all", web.call_args.args[0])
            self.assertIn("head=org%3Aspec%2Fa", web.call_args.args[0])
            self.assertNotIn("base=", web.call_args.args[0])

    def test_remote_and_form(self):
        f = Forge.parse('ssh://git@github.com:22/team/test.git')
        url = f.form("spec/a","main","Title 1","one & two")
        self.assertIn('quick_pull=1',url)
        self.assertIn('one+%26+two',url)
        self.assertNotIn("git@",url)
        for u in ('/tmp/repo.git','https://unknown.example/foo/bar','https://github.com/a/../b'):
            with self.assertRaises(git.GitError):
                Forge.parse(u)

    def test_all_scenes(self):
        self.assertEqual(len(SCENES),15)
        for path in SCENES:
            meta, frames = load_scene(path)
            colors = palette(path,'#011627')
            n = meta['w'] * meta['h']
            self.assertEqual(len(frames), n * meta['frames'])
            self.assertNotEqual(frames[:n],frames[-n:])
            self.assertLess(max(frames),len(colors))


class ReviewTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
        env.start()
        self.addCleanup(env.stop)
        self.project = self.root/'project'
        self.project.mkdir()
        git.configure(self.project, 'Test', 'test@example.org')
        git.git(self.project,'symbolic-ref','HEAD','refs/heads/main')
        folder = self.project/'openspec/changes/añadir-FILTROS'
        folder.mkdir(parents=True)
        (folder/'tasks.md').write_text('- [ ] First')
        git.git(self.project,'add','.')
        git.git(self.project,'commit','-qm','Initial')
        self.app = Trama(self.root/'data')
        self.addCleanup(self.app.store.db.close)

    async def test_dashboard_cover(self):
        app = self.app
        async with app.run_test(size=(110,33)) as pilot:
            background = app.w('scenery')
            before = background.path
            background.frame = background.meta['frames']-1
            background.advance()
            self.assertNotEqual(background.path,before)
            for button in ("#add","#clone"):
                await pilot.click(button)
                self.assertFalse(app.w("library").display)
                self.assertIn("github.com/bas3line/ascii",str(app.w("credit").content))
                await pilot.press("escape")
                self.assertTrue(app.w("library").display)
            app.open_project(self.project)
            await pilot.pause()
            frame = background.frame
            background.advance()
            self.assertEqual(background.frame,frame)
            self.assertFalse(app.w('credit').display)

    async def test_publication_local_remote(self):
        upstream = self.root/'remote.git'
        git.git(self.root,'clone','--bare',self.project,upstream)
        git.git(self.project,'remote','add','origin',upstream)
        branch = git.create_branch(self.project,self.app.store.home,specs.scan(self.project)[0])
        base = git.preview(branch,'origin')
        self.assertEqual(remote_base(base),'main')
        for bad in ['main','missing',branch.name,'-bad']:
            with self.assertRaises(git.GitError):
                push_for_review(base,bad)
        file = branch.tree / "code.txt"
        file.write_text('review me')
        with self.assertRaises(git.GitError):
            push_for_review(base,'main')
        self.assertFalse(git.git(upstream,'rev-parse','--verify',branch.name,optional=True))
        head = push_for_review(git.preview(branch,'origin'),'main')
        self.assertEqual(head,git.git(upstream,'rev-parse',branch.name))
        self.assertEqual(git.git(self.project,'branch','--show-current'),'main')
        self.assertFalse((self.project/'code.txt').exists())

    async def test_existing_request_hides_both_buttons_and_blocks_shortcut(self):
        app, p = self.app, self.project
        git.git(p, "remote", "add", "origin", "git@github.com:org/demo.git")
        branch = git.create_branch(p, app.store.home, specs.scan(p)[0])
        app.store.save_branch(p, branch)
        url = "https://github.com/org/demo/pull/2"
        with patch.object(app, "probe_access"), patch.object(app, "poll_bases"), \
                patch.object(Forge, "find", return_value=url) as find, patch("panel.git_ui.git.preview") as preview:
            async with app.run_test(size=(112,35)) as pilot:
                app.open_project(p)
                await pilot.pause(.2)
                self.assertFalse(app.w("pull-request").display)
                self.assertTrue(app.w("existing-pr").display)
                self.assertEqual(app.w("existing-pr").url, url)
                self.assertTrue(app.w("upload").display)
                await pilot.press("p")
                preview.assert_not_called()
                app.action_git()
                await pilot.pause()
                self.assertFalse(app.screen.query_one("#git-spec").display)
                await pilot.press("escape")
                app.inspect_git()
                app.poll()
                await pilot.pause()
                find.assert_called_once_with(branch.name)
                self.assertFalse(app.w("pull-request").display)
                other = Forge.parse("git@github.com:org/other.git")
                self.assertFalse(app.store.review(other, branch.name))

    async def test_web_form_only_blocks_creation_after_confirmation(self):
        app, p = self.app, self.project
        git.git(p, "remote", "add", "origin", "git@github.com:org/demo.git")
        git.git(p, "update-ref", "refs/remotes/origin/main", "HEAD")
        git.git(p, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        branch = git.create_branch(p, app.store.home, specs.scan(p)[0])
        app.store.save_branch(p, branch)
        with patch.object(app, "probe_access"), patch.object(app, "poll_bases"), \
                patch.object(Forge, "find", return_value="") as find, patch("panel.pulls.push_for_review") as push, \
                patch("panel.pulls.shutil.which", return_value=None):
            async with app.run_test(size=(112,35)) as pilot:
                app.open_project(p)
                await pilot.pause(.2)
                await pilot.click("#pull-request")
                await pilot.click("#pr-submit")
                await pilot.pause()
                self.assertIn("/compare/", app.screen.query_one(Link).url)
                await pilot.press("escape")
                app.poll()
                await pilot.pause()
                self.assertTrue(app.w("pull-request").display)
                await pilot.press("p")
                find.return_value = "https://github.com/org/demo/pull/7"
                await pilot.click("#pr-submit")
                await pilot.pause()
                self.assertEqual(app.screen.query_one(Link).url, find.return_value)
                push.assert_called_once()
                await pilot.press("escape")
                self.assertFalse(app.w("pull-request").display)

    async def test_branch_from_import_and_pull_request(self):
        app,p = self.app,self.project
        git.git(p,'remote','add','origin','git@github.com:org/demo.git')
        git.git(p,'update-ref','refs/remotes/origin/main','HEAD')
        git.git(p,'symbolic-ref','refs/remotes/origin/HEAD','refs/remotes/origin/main')
        with patch.object(app,'probe_access'), patch.object(app,'poll_bases'), patch.object(Forge,'find',return_value=''), \
                patch('panel.pulls.push_for_review') as push, \
                patch.object(Forge,'request',return_value=('Solicitud creada.','https://github.com/org/demo/pull/2')) as request, \
                patch('panel.pulls.shutil.which',return_value='/usr/bin/gh'):
            async with app.run_test(size=(112,35)) as pilot:
                app.open_project(p)
                await pilot.pause()
                await pilot.click('#make-branch')
                await pilot.pause()
                self.assertRegex(app.current.branch,r'^spec/anadir-filtros-[0-9a-f]{10}$')
                self.assertEqual(len(app.branches),1)
                self.assertFalse(app.agents)
                self.assertEqual(git.git(p,'branch','--show-current'),'main')
                await pilot.press('b')
                self.assertEqual(len(app.branches),1)
                await pilot.click('#pull-request')
                self.assertIsInstance(app.screen,PullRequest)
                self.assertEqual(app.screen.query_one('#pr-base').value,'main')
                self.assertIn('añadir-FILTROS',app.screen.query_one('#pr-title').value)
                await pilot.press('escape')
                push.assert_not_called()
                request.assert_not_called()
                await pilot.press('f9')
                await pilot.click('#settings-git')
                await pilot.click('#git-spec')
                self.assertIsInstance(app.screen,PullRequest)
                await pilot.click('#pr-submit')
                await pilot.pause(.3)
                push.assert_called_once()
                request.assert_called_once()
                self.assertEqual(app.screen.query_one(Link).url,'https://github.com/org/demo/pull/2')
                await pilot.press('escape','escape','escape')
                self.assertEqual(len(app.screen_stack),1)
                self.assertFalse(app.w("pull-request").display)
                self.assertEqual(app.w("existing-pr").url, "https://github.com/org/demo/pull/2")


class LauncherTests(unittest.TestCase):
    def test_real_terminal_startup(self):
        # Headless mounts serialize widgets differently than the Linux terminal driver.
        import fcntl
        import pty
        import select
        import struct
        import termios
        import time

        with tempfile.TemporaryDirectory() as home:
            master, slave = pty.openpty()
            self.addCleanup(os.close, master)
            self.addCleanup(os.close, slave)
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 32, 116, 0, 0))
            env = dict(os.environ, XDG_DATA_HOME=home, TRAMA_FONT_ACTIVE='1', TERM='xterm-256color', TRAMA_RESTORE='', TRAMA_TERMINAL_BG='1')
            child = subprocess.Popen(['./trama'], env=env, stdin=slave, stdout=slave, stderr=slave)
            try:
                output = bytearray()
                deadline = time.monotonic() + 8
                sent = False
                while time.monotonic() < deadline and child.poll() is None:
                    if select.select([master], [], [], .1)[0]:
                        output.extend(os.read(master,65536))
                    if not sent and b'github.com/bas3line/ascii' in output:
                        os.write(master, b'\x1b[21~')
                        sent = True
                self.assertTrue(sent, output[-500:])
                self.assertEqual(child.poll(), 0, output[-500:])
                while select.select([master], [], [], .01)[0]:
                    output.extend(os.read(master,65536))
                self.assertNotIn(b'NoMatches:', output)
                self.assertIn(b'\x1b]11;#', output)
                self.assertGreater(output.rfind(b'\x1b]111\a'), output.rfind(b'\x1b]11;#'))
            finally:
                if child.poll() is None:
                    child.terminate()
                    child.wait(timeout=5)
