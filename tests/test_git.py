import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from panel import repository as git, specs
from panel.agents import Store
from panel.app import Trama
from panel.git_ui import GitSetup, ReviewPush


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
