import os
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import subprocess

from panel import repository as git, specs
from panel.app import Trama
from panel.conflicts import Comparison, check, merge_preview
from panel.pulls import Forge, PullRequest, Review, push_for_review, remote_base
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

    def test_review_list_does_not_poll_mergeability(self):
        forge = Forge.parse("https://github.com/org/demo")
        def row(n, state="open", **fields):
            return dict(html_url=f"https://github.com/org/demo/pull/{n}", state=state,
                        head=dict(ref=f"spec/{n}", sha=str(n)*40, repo=dict(full_name="org/demo")),
                        base=dict(ref="develop"), **fields)
        rows = [row(1, "closed", merged_at="today", merge_commit_sha="7"*40),
                row(2), row(3), row(4, "closed", mergeable=False), row(5)]
        with patch.object(Forge, "read", return_value=rows) as read:
            found = forge.reviews({f"spec/{n}" for n in range(1,5)})
        self.assertEqual(read.call_count, 1)
        self.assertEqual(found["spec/1"].state, "merged")
        self.assertEqual(found["spec/2"].target, "develop")
        self.assertEqual(found["spec/2"].state, "open")
        gl = Forge.parse("git@gitlab.com:org/demo.git")
        data = dict(state="opened", source_branch="spec/a", target_branch="main", source_project_id=12,
                    target_project_id=12, web_url="https://gitlab.com/org/demo/-/merge_requests/6",
                    detailed_merge_status="conflict")
        self.assertEqual(gl.parse_review(data).state, "open")
        self.assertIsNone(gl.parse_review(dict(data, source_project_id=13)))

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

    def test_main_compares_actual_branch_and_merged_revision(self):
        p = self.project
        branch = git.create_branch(p, self.app.store.home, specs.scan(p)[0])
        base = git.git(p, "rev-parse", "main")
        (branch.tree/"first").write_text("one")
        git.git(branch.tree, "add", "first")
        git.git(branch.tree, "commit", "-qm", "change")
        head = git.git(branch.tree, "rev-parse", "HEAD")
        access = git.Access("origin", heads={"main":base, branch.name:head})
        self.assertEqual(branch.summary(access), ("Sincronizada", "Fuera de main"))
        self.assertEqual(branch.summary(git.Access("origin"))[1], "main sin comprobar")
        git.git(p, "merge", "--squash", branch.name)
        git.git(p, "commit", "-qm", "squash")
        merged = git.git(p, "rev-parse", "main")
        review = Review("https://github.com/org/demo/pull/1", branch.name, "main", head, "merged", merge_commit=merged)
        self.assertEqual(branch.summary(access, review)[1], "Fuera de main")
        access = git.Access("origin", heads={"main":merged})
        self.assertEqual(branch.summary(access, review)[1], "En main")
        (branch.tree/"first").write_text("two")
        self.assertEqual(branch.summary(access, review)[1], "Pendiente en main")
        git.git(branch.tree, "commit", "-qam", "another")
        self.assertEqual(branch.summary(access, review)[1], "Fuera de main")
        git.git(p, "merge", "--no-ff", "-m", "merge", "-Xtheirs", branch.name)
        self.assertEqual(branch.summary(git.Access())[1], "En main")

    def test_remote_main_without_moving_local_refs(self):
        p = self.project
        branch = git.create_branch(p, self.app.store.home, specs.scan(p)[0])
        (branch.tree/"first").write_text("one")
        git.git(branch.tree, "add", "first")
        git.git(branch.tree, "commit", "-qm", "change")
        upstream = self.root/"upstream"
        git.git(self.root, "clone", p, upstream)
        git.git(upstream, "merge", "--ff-only", "origin/" + branch.name)
        git.git(upstream, "-c", "user.name=Test", "-c", "user.email=t@example.org",
                "commit", "--allow-empty", "-qm", "next")
        git.git(p, "remote", "add", "origin", upstream)
        before = git.git(p, "show-ref")
        access = git.probe(p, "origin")
        self.assertEqual(branch.summary(access)[1], "En main")
        self.assertEqual(git.git(p, "show-ref"), before)
        self.assertFalse((p/".git/FETCH_HEAD").exists())

    async def test_conflict_stays_in_its_row(self):
        app, p = self.app, self.project
        branch = git.create_branch(p, app.store.home, specs.scan(p)[0])
        app.store.save_branch(p, branch)
        other = p / "openspec/changes/archive/2026-01-01-otra"
        other.mkdir(parents=True)
        (other / "proposal.md").write_text("# Otra")
        changes = branch.tree / "openspec/changes"
        (changes / "archive").mkdir()
        with patch.object(app, "update_git"), patch.object(app, "poll_bases"):
            async with app.run_test(size=(170, 42)) as pilot:
                app.open_project(p)
                app.forge = Forge.parse("git@github.com:org/demo.git")
                review = Review("https://github.com/org/demo/pull/8", branch.name, "main", "abc", "open")
                app.comparisons[branch.name] = Comparison(review.url, branch.name, "main", "abc", "def", ("file",), True)
                app.store.remember_review(app.forge, branch.name, review.url)
                app.reviews[branch.name] = review
                app.git_states[branch.name] = "Sincronizada"
                app.main_states[branch.name] = "Fuera de main"
                table = app.w("specs")
                for kind in ("changes", "archive"):
                    if kind == "archive":
                        (changes / "añadir-FILTROS").rename(changes / "archive/2026-02-01-añadir-FILTROS")
                    for lang in ("es", "en"):
                        app.prefs.language = lang
                        app.poll()
                        self.assertEqual(app.listed[0].kind, kind)
                        for size in (22, 28, 79):
                            app.resize_columns("left", size)
                            await pilot.pause()
                            lines = [table.render_line(y).text for y in range(table.virtual_size.height)]
                            first, second = "\n".join(lines).split("─" * table.scrollable_content_region.width)
                            for field in ("Sincronizada", "Fuera de main", "PR #8", "⚠ " + app.tr("Conflictos")):
                                self.assertIn(app.tr(field), first)
                                self.assertNotIn(app.tr(field), second)
                            if size != 22 or lang == "en":
                                self.assertIn("PR #8 ⚠ " + app.tr("Conflictos"), first)
                            self.assertIn("otra", second)
                            self.assertIn(app.tr("Sin rama propia"), second)
                            self.assertNotIn(app.tr("Sin rama propia"), first)
                            if lang == "es" and kind == "archive":
                                await pilot.click("#map", offset=(2, 0))
                                self.assertEqual(app.current.title, "otra")
                                y = next(i for i, line in enumerate(lines) if "Conflictos" in line)
                                await pilot.click("#specs", offset=(lines[y].index("Conflictos"), y))
                                self.assertEqual(app.current.branch, branch.name)

    def test_real_merge_preview_preserves_both_worktrees_and_index(self):
        p = self.project
        branch = git.create_branch(p, self.app.store.home, specs.scan(p)[0])
        file = Path("openspec/changes/añadir-FILTROS/tasks.md")
        for path, text in [(p, "base"), (branch.tree, "feature")]:
            (path/file).write_text(text)
            git.git(path, "commit", "-qam", text)
        upstream = self.root/"remote.git"
        git.git(self.root, "clone", "--bare", p, upstream)
        (branch.tree/file).write_text("staged")
        git.git(branch.tree, "add", file)
        (branch.tree/file).write_text("unstaged")
        before = git.git(p, "show-ref"), git.git(branch.tree, "write-tree")
        head, base, paths = merge_preview(branch.tree, str(upstream), branch.name, "main")
        self.assertEqual(paths, (str(file),))
        self.assertEqual(head, git.git(branch.tree, "rev-parse", "HEAD"))
        self.assertEqual(base, git.git(p, "rev-parse", "HEAD"))
        self.assertEqual(before, (git.git(p, "show-ref"), git.git(branch.tree, "write-tree")))
        self.assertEqual((branch.tree/file).read_text(), "unstaged")
        self.assertEqual((p/file).read_text(), "base")
        git.git(upstream, "update-ref", "refs/heads/main", head)
        self.assertEqual(merge_preview(branch.tree, str(upstream), branch.name, "main")[2], ())
        with self.assertRaises(git.GitError):
            merge_preview(branch.tree, str(upstream), branch.name, "missing")

    def test_unavailable_provider_marks_fallback_target_unconfirmed(self):
        p = self.project
        git.git(p, "remote", "add", "origin", "git@github.com:org/demo.git")
        branch = git.create_branch(p, self.app.store.home, specs.scan(p)[0])
        forge = Forge.parse("git@github.com:org/demo.git")
        url = "https://github.com/org/demo/pull/8"
        with patch.object(Forge, "detail", side_effect=git.GitError()), \
                patch("panel.conflicts.merge_preview", return_value=("a", "b", ("foo",))):
            known = Review(url, branch.name, "develop", "a", "open")
            self.assertEqual(check(branch, "origin", forge, url, known).target, "develop")
            fallback = check(branch, "origin", forge, url, None)
            self.assertFalse(fallback.confirmed)
            self.assertEqual(fallback.target, "main")

    async def test_manual_check_for_archived_pr_and_explicit_agent(self):
        app, p = self.app, self.project
        git.git(p, "remote", "add", "origin", "git@github.com:org/demo.git")
        branch = git.create_branch(p, app.store.home, specs.scan(p)[0])
        app.store.save_branch(p, branch)
        folder = branch.tree/"openspec/changes"
        (folder/"archive").mkdir()
        (folder/"añadir-FILTROS").rename(folder/"archive/2026-01-01-añadir-FILTROS")
        git.git(branch.tree, "add", ".")
        git.git(branch.tree, "commit", "-qm", "archive")
        oid = git.git(branch.tree, "rev-parse", "HEAD")
        review = Review("https://github.com/org/demo/pull/8", branch.name, "develop", oid, "open")
        access = git.Access("origin", heads={"main":branch.base,branch.name:oid, "develop":branch.base})
        with patch.object(app, "poll_bases"), patch.object(git, "probe", return_value=access), \
                patch.object(Forge, "reviews", return_value={branch.name:review}), \
                patch.object(Forge, "detail", return_value=review) as detail, \
                patch.object(Forge, "find", return_value=review.url), \
                patch("panel.conflicts.merge_preview", return_value=(oid,branch.base,("app.py",))) as preview, \
                patch.object(app.mux, "spawn", return_value="cx-test") as spawn, \
                patch.object(app, "connect"), patch("panel.app.shutil.which", side_effect=lambda name: "/usr/bin/" + name):
            async with app.run_test(size=(128,36)) as pilot:
                app.open_project(p)
                await pilot.pause(.3)
                app.poll()
                await pilot.pause(.2)
                app.poll()
                await pilot.pause()
                self.assertEqual(app.current.kind, "archive")
                self.assertNotIn("Conflictos", app.last["specs"][0].plain)
                self.assertTrue(app.w("check-conflicts").display)
                detail.assert_not_called()
                preview.assert_not_called()
                await pilot.click("#check-conflicts")
                await pilot.pause(.2)
                detail.assert_called_once_with("8", branch.name)
                self.assertIn("app.py", str(app.screen.query_one("#comparison-files").content))
                self.assertTrue(app.screen.query_one("#comparison-agent").display)
                await pilot.press("escape")
                app.poll()
                self.assertIn("PR #8 ⚠ Conflictos", app.last["specs"][0].plain)
                spawn.assert_not_called()
                preview.return_value = (oid, branch.base, ())
                await pilot.click("#check-conflicts")
                await pilot.pause(.2)
                self.assertIn("Sin conflictos", str(app.screen.query_one("#comparison-status").content))
                self.assertFalse(app.screen.query_one("#comparison-agent").display)
                await pilot.press("escape")
                spawn.assert_not_called()
                app.prefs.tool = "claude"
                preview.return_value = (oid, branch.base, ("app.py",))
                await pilot.click("#check-conflicts")
                await pilot.pause(.2)
                self.assertIn("Claude", str(app.screen.query_one("#comparison-agent").label))
                await pilot.click("#comparison-agent", offset=(6,1))
                await pilot.pause(.3)
                spawn.assert_called_once()
                path, args = spawn.call_args.args
                self.assertEqual(path, branch.folder)
                self.assertEqual(args[0], "/usr/bin/claude")
                message = args[-1]
                for word in (review.url, branch.name, "develop", "app.py", "Espera mis instrucciones"):
                    self.assertIn(word, message)
                self.assertEqual(app.store.active({"cx-test"})[0].mode, "resolve")
                self.assertEqual(git.git(p, "branch", "--show-current"), "main")
                self.assertEqual(git.git(branch.tree, "rev-parse", "HEAD"), oid)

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
