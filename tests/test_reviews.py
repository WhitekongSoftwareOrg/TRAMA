import os
import json
from pathlib import Path
import shutil
import tempfile
from threading import Event
import unittest
from unittest.mock import patch
import subprocess

from panel.agents import Store
from panel import repository as git, specs
from panel.app import Trama
from panel.preferences import installed
from panel.conflicts import Comparison, check, merge_preview
from panel.pulls import Forge, PullRequest, Review, push_for_review, remote_base
from panel.pulls import ReviewStatus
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
                self.assertEqual(opened, ReviewStatus("main", 42, "open", sha))
                for state in ("closed", "merged"):
                    api.return_value = row(state)
                    self.assertEqual(forge.lookup(source, opened), ReviewStatus("main", 42, state, sha))
                    self.assertIsNone(forge.lookup(source, ReviewStatus("other", 42)))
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
                self.assertEqual(store.review_status(home, source, forge), opened)
                self.assertFalse(store.review_status(home, "other", forge).number)
                self.assertFalse(store.review_status(home, source, Forge.parse(f"https://{host}/org/new")).number)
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
        self.enterContext(patch.object(Forge, "find", return_value=""))
        self.enterContext(patch.object(Forge, "reviews", return_value={}))
        self.enterContext(patch.object(Forge, "lookup", return_value=None))
        self.enterContext(patch.object(self.app, "poll_bases"))

    async def test_needs_pr_requires_current_complete_batch(self):
        app, p = self.app, self.project
        url = "https://github.com/org/demo.git"
        git.git(p, "remote", "add", "origin", url)
        branch = git.create_branch(p, app.store.home, specs.scan(p)[0])
        app.store.save_branch(p, branch)
        name = branch.name
        git.git(branch.tree, "commit", "--allow-empty", "-qm", "work")
        head = git.git(branch.tree, "rev-parse", "HEAD")
        heads = {"main": branch.base, name: head}
        with patch.object(app, "probe_access"), patch.object(Forge, "reviews") as batch:
            async with app.run_test() as pilot:
                app.open_project(p)
                await pilot.pause()
                app.access = git.Access("origin", heads=heads)
                app.status_context = app.branch_context()
                await app.branch_states(app.status_context, app.branches).wait()
                self.assertFalse(app.needs_pr(name))
                async def refresh(refs):
                    await app.refresh_reviews(app.git_epoch, app.forge, {name}, refs).wait()
                batch.side_effect = git.GitError("offline")
                await refresh(heads)
                self.assertFalse(app.needs_pr(name))
                batch.side_effect = None
                batch.return_value = {}
                await refresh({**heads, name: branch.base})
                self.assertFalse(app.needs_pr(name))
                await refresh(heads)
                self.assertTrue(app.needs_pr(name))
                app.access = git.Access("origin", heads={**heads, "main": head})
                app.status_context = app.branch_context()
                await app.branch_states(app.status_context, app.branches).wait()
                await refresh(app.access.heads)
                self.assertFalse(app.needs_pr(name))
                app.access = git.Access("origin", heads=heads)
                app.status_context = app.branch_context()
                await app.branch_states(app.status_context, app.branches).wait()
                for state in ("open", "closed", "merged"):
                    app.review_cache.clear()
                    batch.return_value = {name: Review(app.forge.link(1), name, "main", head, state)}
                    await refresh(heads)
                    self.assertFalse(app.needs_pr(name))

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
                patch.object(Forge, "lookup", return_value=ReviewStatus()), patch.object(Forge, "request") as request:
            async with app.run_test(size=(112,35)) as pilot:
                app.open_project(p)
                await pilot.pause()
                await pilot.press("p", "escape")
                push.assert_not_called()
                self.assertEqual(app.store.review_status(p, branch.name, forge), ReviewStatus())
                for number, status in enumerate(("", "Solicitud creada.")):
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
                    self.assertEqual(store.review_status(p, branch.name, forge),
                                     ReviewStatus("main", number, "open" if number else ""))
                    store.db.close()
                await pilot.press("p")
                self.assertEqual(len(app.screen_stack), 1)
                request.assert_called_once()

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
            return ReviewStatus("main", 42, "open", branch.base)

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
                self.assertFalse(app.store.review_status(p, branch.name, app.forge).number)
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
                patch.object(Forge, "lookup", return_value=ReviewStatus()), \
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
                patch.object(Forge, "lookup", return_value=ReviewStatus("main",42,"open",head)) as lookup:
            async with app.run_test(size=(135,40)) as pilot:
                app.open_project(p)
                app.select(branch.key)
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
                lookup.return_value = ReviewStatus("main",42,"merged",head)
                app.status_cache.clear()
                app.next_status = 0
                app.poll()
                await pilot.pause(.4)
                self.assertEqual(app.last["trail-base"].plain, "✓ En rama base · main")
                self.assertEqual(app.last["trail-push"].plain, "✓ Sincronizada")
                self.assertEqual(app.current.kind, "changes")
                lookup.return_value = None
                app.status_cache.clear()
                app.poll()
                await pilot.pause(.2)
                self.assertIn("Sin comprobar", app.w("trail-link").text)
                self.assertIn("Último dato · PR fusionada #42", app.w("trail-link").text)
                self.assertEqual(app.last["trail-base"].plain, "○ En rama base · main")
                lookup.return_value = ReviewStatus("main",42,"closed",head)
                app.status_cache.clear()
                app.poll()
                await pilot.pause(.2)
                self.assertIn("PR cerrada", app.w("trail-link").text)
                self.assertFalse(app.w("trail-create").display)
                self.assertEqual(app.w("trail-link").url, app.forge.link(42))

    def test_main_compares_actual_branch_and_merged_revision(self):
        p = self.project
        branch = git.create_branch(p, self.app.store.home, specs.scan(p)[0])
        base = git.git(p, "rev-parse", "main")
        git.git(p, "branch", "develop")
        develop = git.git(p, "rev-parse", "develop")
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
        state = branch.state(access, review, revision=develop)
        self.assertEqual(state.main, "En main")
        self.assertIs(state.integrated, False)
        self.assertIs(branch.state(access, review, revision=merged).integrated, True)
        self.assertIsNone(branch.state(access, review, revision="a" * 40).integrated)
        (branch.tree/"first").write_text("two")
        self.assertEqual(branch.summary(access, review)[1], "Pendiente en main")
        self.assertIs(branch.state(access, review, revision=merged).integrated, False)
        git.git(branch.tree, "commit", "-qam", "another")
        self.assertEqual(branch.summary(access, review)[1], "Fuera de main")
        self.assertIs(branch.state(access, review, revision=merged).integrated, False)
        git.git(p, "merge", "--no-ff", "-m", "merge", "-Xtheirs", branch.name)
        self.assertEqual(branch.summary(git.Access())[1], "En main")
        self.assertIs(branch.state(access, revision=git.git(p, "rev-parse", "main")).integrated, True)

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

    async def test_archived_change_waiting_for_pr(self):
        app, p = self.app, self.project
        branch = git.create_branch(p, app.store.home, specs.scan(p)[0])
        app.store.save_branch(p, branch)
        changes = branch.tree / "openspec/changes"
        (changes / "archive").mkdir()
        (changes / "añadir-FILTROS").rename(changes / "archive/2026-02-01-añadir-FILTROS")
        with patch.object(app, "update_git"):
            async with app.run_test(size=(150, 40)) as pilot:
                app.open_project(p)
                app.category = "changes"
                app.forge = forge = Forge.parse("git@github.com:org/demo.git")
                app.main_states[branch.name] = "Pendiente en main"
                app.git_states[branch.name] = git.CatalogState("Modificada", "Pendiente en main")
                item = app.current
                self.assertEqual(item.kind, "archive")
                with patch.object(Forge, "find", side_effect=git.GitError("offline")):
                    await app.probe_review(app.git_epoch, forge, branch.name).wait()
                self.assertIn("PR sin comprobar", app.integration_label(item).plain)
                await app.refresh_reviews(app.git_epoch, forge, {branch.name}, app.access.heads).wait()
                for lang, pending in (("es", "Pendiente de PR"), ("en", "PR pending")):
                    app.prefs.language = lang
                    app.poll()
                    await pilot.pause()
                    table = app.w("specs")
                    row = "\n".join(table.render_line(i).text for i in range(table.virtual_size.height))
                    for text in (pending, app.tr("Hecha"), app.tr("Modificada"), app.tr("Pendiente en main")):
                        self.assertIn(text, row)
                app.main_states[branch.name] = "En main"
                self.assertNotIn("PR pending", app.integration_label(item).plain)
                app.main_states[branch.name] = "Fuera de main"
                app.store.remember_review(forge, branch.name, forge.link(8))
                label = app.integration_label(item).plain
                self.assertIn("PR #8", label)
                self.assertNotIn("PR pending", label)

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
                app.git_states[branch.name] = git.CatalogState("Sincronizada", "Fuera de main")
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
        # Restrict the comparison to Git, without any agent executables.
        (self.root / "git").symlink_to(shutil.which("git"))
        self.enterContext(patch.dict(os.environ, PATH=str(self.root)))
        self.assertFalse(any(installed().values()))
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
        self.assertEqual(before, (git.git(p, "show-ref"), git.git(branch.tree, "write-tree")))
        self.assertEqual((branch.tree/file).read_text(), "unstaged")
        self.assertEqual((p/file).read_text(), "base")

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
        app.prefs.tool, app.prefs.planning_tool = "pi", "claude"
        app.prefs.development_tool, app.prefs.conflict_tool = "codex", "opencode"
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
                preview.side_effect = git.GitError("Fallo de Git")
                await pilot.click("#check-conflicts")
                await pilot.pause(.2)
                self.assertIn("No se pudo comprobar", str(app.screen.query_one("#comparison-status").content))
                self.assertFalse(app.screen.query_one("#comparison-agent").display)
                await pilot.press("escape")
                spawn.assert_not_called()
                preview.side_effect = None
                preview.return_value = (oid, branch.base, ("app.py",))
                await pilot.click("#check-conflicts")
                await pilot.pause(.2)
                self.assertEqual(str(app.screen.query_one("#comparison-agent").label), "Abrir con OpenCode")
                spawn.assert_not_called()
                await pilot.click("#comparison-agent", offset=(6,1))
                await pilot.pause(.3)
                spawn.assert_called_once()
                path, args = spawn.call_args.args
                self.assertEqual(path, branch.folder)
                self.assertEqual(args[:-1], ["/usr/bin/opencode", "--prompt"])
                message = args[-1]
                for word in (review.url, branch.name, "develop", oid, branch.base, "app.py", "Espera mis instrucciones"):
                    self.assertIn(word, message)
                agent, = app.store.active({"cx-test"})
                self.assertEqual((agent.mode, agent.tool, agent.key), ("resolve", "opencode", branch.key))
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
                self.assertFalse(app.w("trail-create").display)
                self.assertEqual(app.w("trail-link").url, url)
                self.assertIn("Sin comprobar", app.w("trail-link").text)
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
