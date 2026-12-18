import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from panel import repository as git, specs
from panel.agents import Store
from panel.pulls import ReviewStatus
from panel.app import Trama
from panel.git_ui import GitSetup, ReviewPush, history_lanes, render_history


def change(folder, name):
    path = folder / 'openspec/changes' / name
    path.mkdir(parents=True)
    (path / 'tasks.md').write_text('- [ ] Tarea')
    return path


class Repo:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        env = patch.dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
        env.start()
        self.addCleanup(env.stop)
        self.project = self.home / 'proyecto con espacios'
        self.project.mkdir()
        self.state = self.home / 'trama'
        self.remote = self.home / 'remoto.git'
        git.git(self.home, 'init', '-q', '--bare', self.remote)

    def configured(self):
        git.configure(self.project, 'Cuenta Prueba', 'test@example.org', str(self.remote))
        (self.project / 'archivo').write_text('original')
        git.git(self.project, 'add', 'archivo')
        git.git(self.project, 'commit', '-qm', 'Inicial')


class BranchTests(Repo, unittest.TestCase):
    def test_pending_push_requires_github_and_verified_local_work(self):
        self.configured()
        branch = git.create_branch(self.project, self.state)
        git.git(branch.tree, "commit", "--allow-empty", "-qm", "change")
        head = git.git(branch.tree, "rev-parse", "HEAD")
        newer = git.git(self.project, "commit-tree", "HEAD^{tree}", "-p", head, "-m", "remote")

        def state(heads, github=True):
            return branch.state(git.Access("origin", heads=heads), revision=branch.base, github=github)

        self.assertIs(state({}).pending_push, True)
        self.assertIs(state({branch.name: branch.base}).pending_push, True)
        self.assertIs(state({branch.name: newer}).pending_push, False)
        self.assertIsNone(state({branch.name: "a" * 40}).pending_push)
        self.assertIsNone(state(None).pending_push)
        self.assertIsNone(state({}, github=False).pending_push)
        self.assertIsNone(branch.state(git.Access()).pending_push)
        published = {branch.name: head}
        (branch.tree / ".env").write_text("private")
        self.assertIs(state(published).pending_push, False)
        (branch.tree / "archivo").write_text("modified")
        self.assertIs(state(published).pending_push, True)
        self.assertIs(state(published).integrated, False)
        self.assertIsNone(state(published, github=False).pending_push)
        self.assertIsNone(state(None).pending_push)

    def test_missing_github_credentials(self):
        for prompt in ("Username for 'https://github.com'", "Password for 'https://sam@github.com'"):
            error = f"fatal: could not read {prompt}: terminal prompts disabled".encode()
            with patch('panel.repository.subprocess.run', return_value=subprocess.CompletedProcess([], 128, stderr=error)):
                with self.assertRaisesRegex(git.GitHubAuthError, "F9 → Git"):
                    git.git(self.project, 'push')

    def test_ssh_option_only_for_matching_github_remote(self):
        self.configured()
        p = self.project
        for url in ('https://github.com.evil/org/project', 'https://gitlab.com/org/project',
                    'git@github.com:org/project.git', 'https://github.com/org/project/extra'):
            git.git(p, 'remote', 'set-url', 'origin', url)
            self.assertIsNone(git.github_ssh_option(p, 'origin'))
        git.git(p, 'remote', 'set-url', 'origin', 'https://github.com/org/project.git')
        option = git.github_ssh_option(p, 'origin')
        self.assertEqual(option, git.GitHubSSH('origin', 'git@github.com:org/project.git', False))
        git.git(p, 'remote', 'set-url', '--push', 'origin', 'git@github.com:fork/project.git')
        self.assertIsNone(git.github_ssh_option(p, 'origin'))
        with patch.object(git, 'check_push'), self.assertRaisesRegex(git.GitError, 'ha cambiado'):
            option.toggle(p)
        self.assertEqual(git.destination(p, 'origin'), 'git@github.com:fork/project.git')

    def test_identity_and_access(self):
        self.assertFalse(all(git.identity(self.project)))
        with self.assertRaises(git.GitError):
            git.create_branch(self.project, self.state)
        self.assertFalse((self.project / '.git').exists())
        with self.assertRaises(git.GitError):
            git.configure(self.project, 'Test', '')
        self.configured()
        self.assertEqual(git.identity(self.project), ('Cuenta Prueba', 'test@example.org'))
        self.assertEqual(git.identity(self.home), ('', ''))
        self.assertEqual(git.probe(self.project, 'origin').heads, {})
        self.assertFalse(git.git(self.remote, 'show-ref', optional=True))
        self.remote.rename(self.home / 'inaccesible')
        self.assertIn('Sin acceso', git.probe(self.project, 'origin').warning)

    def test_branch_ignores_imported_proposals_after_merge(self):
        self.configured()
        branch = git.create_branch(self.project, self.state)
        change(branch.folder, "archive/2026-01-01-original")
        git.git(branch.tree, "add", "openspec")
        git.git(branch.tree, "commit", "-qm", "Cerrar propuesta")
        change(self.project, "ajena")
        git.git(self.project, "add", "openspec")
        git.git(self.project, "commit", "-qm", "Otra propuesta")
        git.git(branch.tree, "merge", "--no-edit", git.git(self.project, "rev-parse", "HEAD"))
        self.assertEqual(Store.branch_item(branch).title, "original")
        folder = change(branch.folder, "segunda")
        self.assertEqual(Store.branch_item(branch).title, "segunda")
        folder.rename(folder.parent / "archive/2026-02-02-segunda")
        item = Store.branch_item(branch)
        self.assertEqual((item.title, item.state()), ("segunda", "Hecha"))

    def test_branch_isolation_and_publication(self):
        self.configured()
        original = git.git(self.project, 'branch', '--show-current')
        (self.project / 'archivo').write_text('pendiente')
        git.git(self.project, 'add', 'archivo')
        index = git.git(self.project, 'write-tree')
        a, b = [git.create_branch(self.project, self.state) for _ in range(2)]
        self.assertNotEqual(a.name, b.name)
        self.assertEqual((a.folder / 'archivo').read_text(), 'original')
        ca = change(a.folder, 'a')
        change(b.folder, 'b')
        (a.tree / '.env').write_text('secret')
        store = Store(self.state)
        for branch in [a, b]:
            store.save_branch(self.project, branch)
        store.db.close()
        store = Store(self.state)
        self.addCleanup(store.db.close)
        branches = store.branches(self.project)
        items = store.catalog(self.project, branches)
        self.assertEqual({s.name for s in items}, {'a', 'b'})
        self.assertEqual(specs.locate(items, a.key).title, 'a')
        archived = ca.parent / 'archive/2026-01-01-a'
        archived.parent.mkdir()
        ca.rename(archived)
        items = store.catalog(self.project, branches)
        self.assertEqual(specs.locate(items, a.key).state(), 'Hecha')
        access = git.probe(self.project, 'origin')
        self.assertEqual(a.status(access), 'Sin publicar')
        git.publish(git.preview(a, 'origin'))
        self.assertEqual(a.status(git.probe(self.project, 'origin')), 'Sincronizada')
        files = git.git(self.remote, 'ls-tree', '-r', '--name-only', a.name)
        self.assertIn('archive/2026-01-01-a/tasks.md', files)
        self.assertNotIn('.env', files)
        self.assertNotIn('changes/b', files)
        self.assertEqual(git.git(self.project, 'write-tree'), index)
        self.assertEqual(git.git(self.project, 'branch', '--show-current'), original)
        self.assertEqual((self.project / 'archivo').read_text(), 'pendiente')
        (a.tree / 'archivo').write_text('otro')
        self.assertEqual(a.status(git.probe(self.project, 'origin')), 'Modificada')
        plan = git.preview(a, 'origin')
        (a.tree / 'archivo').write_text('modificación durante la revisión')
        with self.assertRaises(git.GitError):
            git.publish(plan)
        plan = git.preview(a, 'origin')
        (a.tree / 'nuevo').write_text('nuevo')
        with self.assertRaises(git.GitError):
            git.publish(plan)
        git.git(a.tree, 'switch', '-qc', 'otra')
        with self.assertRaises(git.GitError):
            a.check()

    def test_branch_origin_survives_base_change(self):
        self.configured()
        p = self.project
        git.git(p, 'branch', '-m', 'develop')
        remote = 'refs/remotes/origin/release/a'
        git.git(p, 'update-ref', remote, 'HEAD')
        store = Store(self.state)
        origins = {}
        for ref in ('refs/heads/develop', remote, ''):
            branch = git.create_branch(p, self.state, base_ref=ref)
            store.save_branch(p, branch)
            origins[branch.name] = ref or 'refs/heads/develop'
        git.git(p, 'checkout', '--detach', '-q')
        detached = git.create_branch(p, self.state)
        self.assertEqual(detached.base_ref, '')
        self.assertTrue(detached.base)
        store.db.execute("INSERT INTO branches VALUES (?,?,?,?,?,?,?,?,?)",
                         (str(p), 'legacy', '.', '.', '', '[]', '[]', '[]', branch.base))
        store.set_base_ref(p, 'refs/heads/main')
        store.db.close()
        store = Store(self.state)
        self.addCleanup(store.db.close)
        self.assertEqual({k:b.base_ref for k,b in store.branches(p).items()}, dict(origins, legacy=''))

    def test_publication_state(self):
        self.configured()
        branch = git.create_branch(self.project, self.state)
        def inspect():
            return branch.inspect(git.probe(self.project, 'origin'))

        self.assertEqual(branch.inspect(git.Access()).publication, 'local')
        self.assertEqual(inspect().publication, 'unpublished')
        head = git.publish(git.preview(branch, 'origin'))
        self.assertEqual(inspect(), git.BranchState(head, False, 'matching'))
        (branch.tree / 'archivo').write_text('cambios')
        self.assertEqual(inspect(), git.BranchState(head, True, 'matching'))
        git.git(branch.tree, 'commit', '-qam', 'cambios')
        self.assertEqual(inspect().publication, 'different')
        self.assertEqual(inspect().label, '↑1 ↓0')
        self.remote.rename(self.home / 'ausente')
        self.assertEqual(inspect().publication, 'unknown')
        self.assertTrue(inspect().head)

    def test_publication_work(self):
        self.configured()
        branch = git.create_branch(self.project, self.state)
        base = git.base_name(branch.base_ref)
        heads = {base: branch.base}
        access = git.Access('origin', heads=heads)

        def work(remote=access):
            return git.publication_work(branch, branch.inspect(remote), remote, ReviewStatus(), False)

        self.assertEqual(work(), (False, False))
        (branch.tree / 'archivo').write_text('cambio')
        self.assertEqual(work(), (True, False))
        git.git(branch.tree, 'commit', '-qam', 'trabajo')
        head = git.git(branch.tree, 'rev-parse', 'HEAD')
        self.assertEqual(work(), (True, False))
        self.assertEqual(work(git.Access()), (True, False))
        self.assertEqual(work(git.Access('origin')), (False, False))
        heads[branch.name] = branch.base
        self.assertEqual(branch.inspect(access).ahead, 1)
        self.assertEqual(work(), (True, False))
        heads[branch.name] = head
        self.assertEqual(work(), (False, True))
        git.git(branch.tree, 'commit', '--allow-empty', '-qm', 'otro')
        heads[branch.name] = git.git(branch.tree, 'rev-parse', 'HEAD')
        git.git(branch.tree, 'reset', '--soft', head)
        self.assertEqual(branch.inspect(access).behind, 1)
        self.assertEqual(work(), (False, False))
        heads[base] = head
        del heads[branch.name]
        self.assertEqual(work(), (False, False))

    def test_integration_requires_current_work(self):
        self.configured()
        git.git(self.project, 'branch', 'develop')
        branch = git.create_branch(self.project, self.state, base_ref='refs/heads/develop')
        local = git.Access()
        def result(review=ReviewStatus(), access=local, verified=True):
            return git.integration(branch, branch.inspect(access), access, review, verified)

        self.assertEqual(result(), ('develop', False))
        self.assertEqual(result(ReviewStatus('main')), ('develop', False))
        archive = branch.tree / 'openspec/changes/archive/2026-01-01-a'
        archive.mkdir(parents=True)
        (archive / 'tasks.md').write_text('- [x] Hecha')
        head = git.publish(git.preview(branch, 'origin'))
        self.assertEqual(result(), ('develop', False))
        remote = git.Access('origin', heads={'main': branch.base})
        closed = ReviewStatus('main', 42, 'closed', head)
        merged = ReviewStatus('main', 42, 'merged', head)
        self.assertEqual(result(closed, remote), ('main', False))
        self.assertEqual(result(merged, remote), ('main', True))
        self.assertEqual(result(merged, remote, False), ('main', False))
        self.assertEqual(result(closed, git.Access('origin')), ('main', None))
        self.assertEqual(result(closed, git.Access('origin', heads={'main':'a'*40})), ('main', None))
        git.git(self.project, 'update-ref', 'refs/heads/develop', head)
        self.assertEqual(result(), ('develop', True))
        self.assertEqual(result(access=remote), ('develop', None))
        included = git.Access('origin', heads={'main': head})
        self.assertEqual(result(closed, included), ('main', True))
        (branch.tree / 'archivo').write_text('después')
        self.assertEqual(result(merged, included), ('main', False))
        git.git(branch.tree, 'commit', '-qam', 'posterior')
        self.assertEqual(result(merged, included), ('main', False))

    def test_import_existing_spec(self):
        self.configured()
        change(self.project, 'pendiente')
        change(self.project, 'otra')
        item = next(s for s in specs.scan(self.project) if s.name == 'pendiente')
        branch = git.create_branch(self.project, self.state, item)
        self.assertEqual([s.name for s in specs.scan(branch.folder)], ['pendiente'])
        self.assertFalse((branch.folder / 'openspec/changes/otra').exists())

    def test_new_repository_only_uploads_assigned_changes(self):
        git.configure(self.project, 'Test', 'test@example.org', str(self.remote))
        (self.project / 'personal.txt').write_text('fuera de la propuesta')
        change(self.project, 'original')
        change(self.project, 'otra')
        item = next(s for s in specs.scan(self.project) if s.name == 'original')
        branch = git.create_branch(self.project, self.state, item)
        store = Store(self.state)
        self.addCleanup(store.db.close)
        store.save_branch(self.project, branch)
        branch = store.branches(self.project)[branch.name]
        self.assertEqual(branch.changes(), ('openspec/changes/original/tasks.md',))
        (branch.folder / 'personal.txt').write_text('editado')
        self.assertIn('personal.txt', branch.changes())


class GitUITests(Repo, unittest.IsolatedAsyncioTestCase):
    async def test_ssh_toggle_checks_access_and_preserves_fetch(self):
        self.configured()
        https, ssh = 'https://github.com/org/project', 'git@github.com:org/project.git'
        git.git(self.project, 'remote', 'set-url', 'origin', https)
        app = Trama(self.state)
        self.addCleanup(app.store.db.close)
        with patch.object(app, 'probe_access'), patch.object(git, 'check_push') as check:
            async with app.run_test(size=(80,24)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                app.action_git()
                await pilot.pause()
                await pilot.click('#git-ssh')
                check.side_effect = git.GitError('Permission denied')
                await pilot.click('#save-git')
                await pilot.pause(.4)
                self.assertIn('SSH', str(app.screen.query_one('#git-feedback').content))
                self.assertEqual(git.destination(self.project, 'origin'), https)
                check.side_effect = None
                await pilot.click('#save-git')
                await pilot.pause()
                check.assert_called_with(self.project, ssh)
                self.assertEqual(git.destination(self.project, 'origin'), ssh)
                self.assertEqual(git.git(self.project, 'remote', 'get-url', 'origin'), https)
                app.action_git()
                await pilot.pause()
                self.assertTrue(app.screen.query_one('#git-ssh').value)
                await pilot.click('#git-ssh')
                await pilot.click('#save-git')
                await pilot.pause()
                self.assertEqual(git.destination(self.project, 'origin'), https)

    async def test_required_identity(self):
        app = Trama(self.state)
        async with app.run_test(size=(80,24)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            self.assertIsInstance(app.screen, GitSetup)
            await pilot.click('#save-git')
            self.assertIsInstance(app.screen, GitSetup)
            await pilot.press('escape')
            self.assertIsNone(app.project)
            self.assertFalse((self.project / '.git').exists())
            app.open_project(self.project)
            await pilot.pause()
            app.screen.query_one('#git-name').value = 'Test'
            app.screen.query_one('#git-email').value = 'test@localhost'
            await pilot.click('#save-git')
            self.assertEqual(git.identity(self.project), ('Test', 'test@localhost'))
            self.assertTrue(app.w('git-note').display)

    @unittest.skipUnless(os.getenv('TRAMA_TEST_TMUX'), 'requiere hilos de integración')
    async def test_upload_and_warning(self):
        self.configured()
        change(self.project, 'prueba')
        app = Trama(self.state)
        async with app.run_test(size=(110,30)) as pilot:
            app.open_project(self.project)
            await pilot.pause(0.25)
            await pilot.click('#upload')
            self.assertIsInstance(app.screen, ReviewPush)
            branch = app.current.branch
            await pilot.click('#publish')
            await pilot.pause(0.7)
            self.assertIn(branch, git.probe(self.project, 'origin').heads)
            self.remote.rename(self.home / 'sin-acceso')
            app.next_probe = 0
            app.poll()
            await pilot.pause(0.5)
            self.assertIn('Sin acceso', app.access.warning)
            self.assertTrue(app.w('git-note').display)


class GitTreeTests(Repo, unittest.TestCase):
    def test_connected_lanes(self):
        edges = {"merge": ["base", "left"], "left": ["root"], "right": ["root"],
                 "base": ["root"], "root": []}
        rows = [line for _, above, node, _ in history_lanes(edges, 2)
                for line in (above, node) if line]
        self.assertEqual(rows, ["●─╮", "│ ●", "│ │ ●", "● │ │", "●─┴─╯"])

    def test_graph_columns_and_branch_colors(self):
        edges = {"aaaaaaa": ["bbbbbbb", "ccccccc"], "ccccccc": ["ddddddd"],
                 "bbbbbbb": ["ddddddd"], "ddddddd": []}
        heads = {"main": "aaaaaaa", "topic": "ccccccc"}
        commits = {oid: git.Commit(subject, "Ana", "2026-12-18")
                   for oid, subject in zip(edges, ["Merge", "Feature", "Fix", "Start"])}
        tree = git.GitTree("main", "aaaaaaa", heads, edges, commits, {"main": [], "topic": []},
                           [], {"main": True, "topic": True}, True)
        history = render_history(tree, 120, str, expanded=True, colors=("blue", "green"))
        header, merge, feature, fix, start = history.split("\n")[1:]
        self.assertIn("main  Merge", merge.plain)
        self.assertIn("topic  Feature", feature.plain)
        self.assertEqual(header.plain.index("Asunto"), start.plain.index("Start"))
        self.assertEqual(fix.plain.index("Fix"), start.plain.index("Start"))
        self.assertEqual(merge.plain[:4], "●──╮")
        self.assertEqual(start.plain[:4], "●──╯")
        self.assertEqual(merge.spans[0].style, "bold blue")
        self.assertEqual(feature.spans[3].style, "bold green")
        self.assertTrue(any(span.style == "bold reverse green" for span in feature.spans))

    def test_fork_and_merge(self):
        self.configured()

        def run(*args):
            return git.git(self.project, *args)

        origin = run("rev-parse", "HEAD")
        for name in ("left", "right"):
            tip = run("commit-tree", "HEAD^{tree}", "-p", origin, "-m", name)
            run("branch", name, tip)
        run("commit", "--allow-empty", "-qm", "linear")
        run("merge", "--no-ff", "-qm", "join", "left")
        graph = git.git_tree(self.project)
        left, right = graph.heads["left"], graph.heads["right"]
        linear = run("rev-parse", "HEAD^1")
        self.assertEqual(graph.parents[graph.revision], [linear, left])
        self.assertEqual(graph.parents[linear], [origin])
        self.assertEqual(graph.commits[linear].subject, "linear")
        self.assertEqual(graph.commits[left].author, "Cuenta Prueba")
        self.assertRegex(graph.commits[left].date, r"^\d{4}-\d{2}-\d{2}$")
        graph.heads["alias"] = left
        graph.integrated["alias"] = True
        graph.linked["alias"] = []
        drawing = render_history(graph, 40, str).plain
        self.assertEqual(drawing.count("●"), len(graph.parents))
        for label in ("alias", "left", "right", "join", "linear", "Sin integrar", "Integrada"):
            self.assertIn(label, drawing)
        self.assertNotIn("▶", drawing)
        with patch.object(git, "RECENT_COMMITS", 0):
            compact = git.git_tree(self.project)
        self.assertEqual(compact.parents, {graph.revision: [origin, left], left: [origin],
                                           right: [origin], origin: []})

    def test_remote_base_and_refresh(self):
        self.configured()
        branch = git.create_branch(self.project, self.state)
        ref = "refs/remotes/origin/develop"
        git.git(self.project, "update-ref", ref, "HEAD")
        branches = {branch.name: branch}
        tree = git.git_tree(self.project, ref, branches=branches)
        self.assertEqual(tree.base, "origin/develop")
        self.assertIs(tree.integrated[branch.name], True)
        (branch.tree / "archivo").write_text("pending")
        refreshed = git.git_tree(self.project, ref, branches=branches, previous=tree)
        self.assertIs(refreshed.parents, tree.parents)
        self.assertIs(refreshed.integrated[branch.name], False)
        git.git(branch.tree, "commit", "-qam", "new tip")
        refreshed = git.git_tree(self.project, ref, branches=branches, previous=tree)
        self.assertNotEqual(refreshed.parents, tree.parents)

    def test_links_use_catalog_identity(self):
        self.configured()
        git.git(self.project, "branch", "topic")
        archived = specs.Spec("archive", "2026-01-01-same", self.project, branch="topic")
        current = specs.Spec("specs", "same", self.project)
        graph = git.git_tree(self.project, items=[archived, current])
        self.assertEqual(len(graph.parents), 1)
        self.assertEqual(graph.linked, {graph.base: [], "topic": [archived]})
        self.assertEqual(graph.unassigned, [current])

    def test_integration_and_missing_objects(self):
        from panel.pulls import Review
        self.configured()
        branch = git.create_branch(self.project, self.state)
        git.git(self.project, "branch", "old")
        git.git(branch.tree, "commit", "--allow-empty", "-qm", "topic")
        head = git.git(branch.tree, "rev-parse", "HEAD")
        git.git(self.project, "commit", "--allow-empty", "-qm", "squash")
        merge = git.git(self.project, "rev-parse", "HEAD")

        def compare(state, oid=""):
            review = Review("https://example.org/1", branch.name, "main", head, state, oid)
            return git.git_tree(self.project, branches={branch.name: branch},
                                reviews={branch.name: review}).integrated

        self.assertIs(compare("open")[branch.name], False)
        self.assertIsNone(compare("merged", "b" * 40)[branch.name])
        self.assertIs(compare("merged", merge)[branch.name], True)
        (branch.tree / "archivo").write_text("pending")
        self.assertIs(compare("merged", merge)[branch.name], False)
        git.git(branch.tree, "commit", "-qam", "later")
        self.assertIs(compare("merged", merge)[branch.name], False)
        (self.project / ".git/refs/heads/broken").write_text("a" * 40 + "\n")
        states = compare("merged", merge)
        self.assertIsNone(states["broken"])
        self.assertIs(states["old"], True)


class TreeWorkerTests(Repo, unittest.IsolatedAsyncioTestCase):
    async def test_late_main(self):
        import asyncio
        import threading
        self.configured()
        git.git(self.project, "branch", "develop")
        git.git(self.project, "commit", "--allow-empty", "-qm", "later")
        git.git(self.project, "branch", "topic")
        git.git(self.project, "branch", "-M", "main")
        app = Trama(self.state)
        self.addCleanup(app.store.db.close)
        started, release = threading.Event(), threading.Event()
        read = git.git_tree

        def delayed(project, selected, *args, **kwargs):
            result = read(project, selected, *args, **kwargs)
            if result.base == "main":
                started.set()
                release.wait(5)
            return result

        with patch.object(git, "git_tree", delayed), \
                patch.object(app, "draw_git_tree") as draw:
            async with app.run_test():
                app.open_project(self.project)
                app.base_ref = "refs/heads/main"
                app.refresh_git_tree()
                self.assertTrue(await asyncio.to_thread(started.wait, 3))
                app.base_ref = "refs/heads/develop"
                app.refresh_git_tree()
                for _ in range(100):
                    if app.tree_result:
                        break
                    await asyncio.sleep(.01)
                release.set()
                await app.workers.wait_for_complete()
                self.assertEqual(app.tree_result.base, "develop")
                self.assertIs(app.tree_result.integrated["topic"], False)
                draw.assert_called_once()
