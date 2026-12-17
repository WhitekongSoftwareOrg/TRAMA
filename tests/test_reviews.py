import os
import json
from pathlib import Path
import tempfile
from threading import Event
import unittest
from unittest.mock import patch
import subprocess

from panel import repository as git, specs
from panel.app import Trama
from panel.agents import Store
from panel.pulls import Forge, Review, PullRequest, push_for_review, remote_base
from panel.scenery import SCENES, load_scene, palette
from textual.widgets import Link


class ProviderTests(unittest.TestCase):
    def test_read_only_lookup_and_association(self):
        for host in ("github.com", "gitlab.com"):
            forge = Forge.parse(f"https://{host}/org/demo.git")
            source, sha = "spec/a", "a" * 40
            def row(state="open", number=42):
                if forge.github:
                    repo = dict(full_name=forge.repo)
                    return dict(number=number, html_url=forge.link(number),
                                head=dict(ref=source, sha=sha, repo=repo), base=dict(ref="main", repo=repo),
                                state="closed" if state=="merged" else state, merged_at=state=="merged")
                return dict(iid=number, web_url=forge.link(number), source_branch=source,
                            target_branch="main", source_project_id=3, target_project_id=3,
                            state="opened" if state=="open" else state, sha=sha)
            with patch.object(Forge, "request") as create, patch.object(Forge, "api") as api, \
                    patch("panel.pulls.shutil.which", return_value="cli") as which:
                api.return_value = [row(), row(number=43)]
                self.assertIsNone(forge.lookup(source))
                api.return_value = [row()]
                self.assertIsNone(forge.lookup("spec/b"))
                opened = forge.lookup(source)
                self.assertEqual(opened, Review("main", 42, "open", sha))
                for state in ("closed", "merged"):
                    api.return_value = row(state)
                    self.assertEqual(forge.lookup(source, opened), Review("main", 42, state, sha))
                    self.assertIsNone(forge.lookup(source, Review("other", 42)))
                api.return_value = row(number=12)
                self.assertIsNone(forge.lookup(source, opened))
                api.return_value = [row() | {("html_url" if forge.github else "web_url"): forge.link(42)+"?x"}]
                self.assertIsNone(forge.lookup(source))
                api.side_effect = git.GitError("offline")
                self.assertIsNone(forge.lookup(source))
                self.assertTrue(all(len(c.args)==1 and not c.kwargs for c in api.call_args_list))
                api.reset_mock()
                which.return_value = None
                self.assertIsNone(forge.lookup(source))
                api.assert_not_called()
                create.assert_not_called()
            with tempfile.TemporaryDirectory() as home:
                store = Store(Path(home))
                store.save_review(home, source, forge, opened)
                store.db.close()
                store = Store(Path(home))
                self.assertEqual(store.review(home, source, forge), opened)
                self.assertFalse(store.review(home, "other", forge).number)
                self.assertFalse(store.review(home, source, Forge.parse(f"https://{host}/org/new")).number)
                store.db.close()

    def test_create_and_reuse(self):
        for url, tool, key, page in [
                ('git@github.com:org/demo.git','gh','html_url','https://github.com/org/demo/pull/42'),
                ('https://gitlab.com/group/sub/demo.git','glab','web_url','https://gitlab.com/group/sub/demo/-/merge_requests/42')]:
            provider = Forge.parse(url)
            self.assertEqual(provider.cli,tool)
            repo = dict(full_name=provider.repo)
            data = (dict(number=42, head=dict(ref="spec/azul", sha="abc", repo=repo),
                         base=dict(ref="main", repo=repo), state="open") if provider.github else
                    dict(iid=42, source_branch="spec/azul", target_branch="main", sha="abc",
                         state="opened", source_project_id=1, target_project_id=1))
            result = {key:page, **data}
            responses = [[], result, [result]]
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

    async def test_review_destination_after_reopen(self):
        app, p = self.app, self.project
        url = "https://github.com/org/demo.git"
        forge = Forge.parse(url)
        git.git(p, "remote", "add", "origin", url)
        git.git(p, "branch", "develop")
        branch = git.create_branch(p, app.store.home, specs.scan(p)[0], "refs/heads/develop")
        app.store.save_branch(p, branch)
        with patch.object(app, "probe_access"), patch("panel.pulls.default_base", return_value="main"), \
                patch("panel.pulls.shutil.which", return_value="gh") as which, \
                patch("panel.pulls.push_for_review", return_value=branch.base) as push, \
                patch.object(Forge, "lookup", return_value=Review()), patch.object(Forge, "request") as request:
            async with app.run_test(size=(112,35)) as pilot:
                app.open_project(p)
                await pilot.pause()
                await pilot.press("p", "escape")
                push.assert_not_called()
                self.assertEqual(app.store.review(p, branch.name, forge), Review())
                for number, status in enumerate(("", "Solicitud creada.", "Ya existe una solicitud abierta.")):
                    which.return_value = "gh" if number else None
                    request.return_value = (status, forge.link(number))
                    await pilot.press("p")
                    await pilot.click("#pr-submit")
                    await pilot.pause(.15)
                    await pilot.press("escape")
                    await pilot.pause(.15)
                    self.assertEqual(app.access.heads[branch.name], branch.base)
                    if not number:
                        self.assertIn("Sin comprobar", app.last["trail-pr"].plain)
                        self.assertIn("develop", app.last["trail-base"].plain)
                    store = Store(app.store.home)
                    self.assertEqual(store.branches(p)[branch.name].base_ref, "refs/heads/develop")
                    self.assertEqual(store.review(p, branch.name, forge),
                                     Review("main", number, "open" if number else ""))
                    store.db.close()
                self.assertEqual(request.call_count, 2)

    async def test_late_review_does_not_follow_selection(self):
        app, p = self.app, self.project
        git.git(p, "remote", "add", "origin", "https://github.com/org/demo.git")
        branch = git.create_branch(p, app.store.home, specs.scan(p)[0])
        app.store.save_branch(p, branch)
        other = p / "openspec/changes/other"
        other.mkdir()
        (other / "tasks.md").write_text("- [ ] Local")
        release = Event()
        def delayed(*args):
            release.wait(4)
            return Review("main", 42, "open", branch.base)

        with patch.object(app, "probe_access"), patch.object(Forge, "lookup", side_effect=delayed) as lookup:
            async with app.run_test(size=(112,35)) as pilot:
                app.open_project(p)
                await pilot.pause(.3)
                for _ in range(5):
                    app.refresh_layout()
                lookup.assert_called_once()
                app.select("changes/other")
                self.assertEqual(app.current.tasks, ((False, "Local"),))
                release.set()
                await pilot.pause(.2)
                self.assertFalse(app.review.number)
                self.assertFalse(app.store.review(p, branch.name, app.forge).number)
                lookup.side_effect = git.GitError("offline")
                app.select(branch.key)
                await pilot.pause(.2)
                app.poll()
                app.refresh_layout()
                self.assertEqual(lookup.call_count, 2)
                self.assertFalse(app.review_verified)
                self.assertTrue(app.current.tasks)

    async def test_trail_and_p_share_review(self):
        app, p = self.app, self.project
        url = "https://github.com/org/demo.git"
        forge = Forge.parse(url)
        git.git(p, "remote", "add", "origin", url)
        with patch.object(app, "probe_access"), patch("panel.pulls.default_base", return_value="main"), \
                patch("panel.pulls.shutil.which", return_value="gh"), \
                patch("panel.pulls.push_for_review", return_value=git.git(p, "rev-parse", "HEAD")) as push, \
                patch.object(Forge, "lookup", return_value=Review()), \
                patch.object(Forge, "request", return_value=("Ya existe una solicitud abierta.",forge.link(42))) as request:
            async with app.run_test(size=(125,42)) as pilot:
                app.open_project(p)
                await pilot.pause()
                self.assertFalse(app.w("trail-create").display)
                await pilot.press("p")
                self.assertEqual(len(app.screen_stack), 1)
                await pilot.press("b")
                await pilot.pause(.2)
                self.assertTrue(app.w("trail-create").display)
                await pilot.click("#trail-create")
                self.assertIsInstance(app.screen, PullRequest)
                plan = app.screen.plan
                await pilot.press("escape", "p")
                self.assertEqual(app.screen.plan, plan)
                await pilot.press("escape")
                request.assert_not_called()
                push.assert_not_called()
                app.w("trail-create").focus()
                await pilot.press("enter")
                self.assertEqual(app.screen.plan, plan)
                await pilot.click("#pr-submit")
                await pilot.pause(.2)
                await pilot.press("escape")
                await pilot.pause(.2)
                push.assert_called_once()
                request.assert_called_once()
                self.assertFalse(app.w("trail-create").display)
                link = app.w("trail-link")
                self.assertEqual(link.url, forge.link(42))
                self.assertIn("PR abierta #42 → main", link.text)
                with patch.object(app, "open_url") as open_url:
                    await pilot.click(link)
                    open_url.assert_called_once_with(forge.link(42))
                push.assert_called_once()
                request.assert_called_once()

    async def test_read_only_trail(self):
        bare = self.root / "bare.git"
        git.git(self.root, "clone", "--bare", self.project, bare)
        app = self.app
        with patch.object(app, "probe_access"), patch.object(git, "preview") as preview:
            async with app.run_test(size=(110,35)) as pilot:
                app.open_project(bare)
                await pilot.pause()
                self.assertTrue(app.current.source)
                self.assertTrue(app.w("trail").display)
                self.assertFalse(app.w("trail-create").display)
                await pilot.press("p")
                await pilot.click(".task-point")
                self.assertIs(app.focused, app.query_one(".task-detail"))
                preview.assert_not_called()

    async def test_reservar_butacas_example(self):
        app, p = self.app, self.project
        folder = p / "openspec/changes/reservar-butacas"
        folder.mkdir()
        (folder / "tasks.md").write_text("- [x] 1.1 Elegir butaca\n- [ ] 1.2 Confirmar reserva")
        git.git(p, "branch", "develop")
        git.git(p, "remote", "add", "origin", "https://github.com/org/demo.git")
        item = specs.locate(specs.scan(p), "changes/reservar-butacas")
        branch = git.create_branch(p, app.store.home, item, "refs/heads/develop")
        app.store.save_branch(p, branch)
        git.git(branch.tree, "add", ".")
        git.git(branch.tree, "commit", "-qm", "Reserva")
        head = git.git(branch.tree, "rev-parse", "HEAD")
        (branch.tree / "butaca").write_text("A3")
        remote = git.Access("origin", heads={branch.name:head, "main":branch.base})
        with patch.object(git, "probe", return_value=remote), \
                patch.object(Forge, "lookup", return_value=Review("main",42,"open",head)) as lookup:
            async with app.run_test(size=(135,40)) as pilot:
                app.open_project(p)
                await pilot.pause(.4)
                self.assertIn("│ reservar-butacas", app.last["trail-start"].plain)
                self.assertIn(f"│ {branch.name} · desde develop", app.last["trail-start"].plain)
                self.assertIn("● Desarrollo · En curso", app.last["trail-start"].plain)
                self.assertEqual([str(w.content) for w in app.query(".task-point")],
                                 ["├ ✓ 1.1 Elegir butaca", "├ ○ 1.2 Confirmar reserva"])
                self.assertEqual(app.last["trail-push"].plain, "◐ Remoto con cambios locales")
                self.assertEqual(app.w("trail-link").text, "✓ PR abierta #42 → main ↗")
                self.assertEqual(app.last["trail-base"].plain, "○ En rama base · main")
                (branch.tree / "butaca").unlink()
                lookup.return_value = Review("main",42,"merged",head)
                app.review_cache.clear()
                app.next_status = 0
                app.poll()
                await pilot.pause(.4)
                self.assertEqual(app.last["trail-base"].plain, "✓ En rama base · main")
                self.assertEqual(app.last["trail-push"].plain, "✓ Sincronizada")
                self.assertEqual(app.current.kind, "changes")
                lookup.return_value = None
                app.review_cache.clear()
                app.poll()
                await pilot.pause(.2)
                self.assertIn("Sin comprobar", app.w("trail-link").text)
                self.assertIn("Último dato · PR fusionada #42", app.w("trail-link").text)
                self.assertEqual(app.last["trail-base"].plain, "○ En rama base · main")
                lookup.return_value = Review("main",42,"closed",head)
                app.review_cache.clear()
                app.poll()
                await pilot.pause(.2)
                self.assertIn("PR cerrada", app.w("trail-link").text)
                self.assertTrue(app.w("trail-create").display)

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

    @unittest.skipUnless(os.getenv('TRAMA_TEST_TMUX'), 'requiere hilos de integración')
    async def test_branch_from_import_and_pull_request(self):
        app,p = self.app,self.project
        git.git(p,'remote','add','origin','git@github.com:org/demo.git')
        git.git(p,'update-ref','refs/remotes/origin/main','HEAD')
        git.git(p,'symbolic-ref','refs/remotes/origin/HEAD','refs/remotes/origin/main')
        with patch.object(app,'probe_access'), patch.object(Forge,'lookup',return_value=None), \
                patch('panel.pulls.push_for_review',return_value=git.git(p,'rev-parse','HEAD')) as push, \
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
