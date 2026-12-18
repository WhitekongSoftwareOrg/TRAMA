import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from panel import base
from panel.releases import Release
from panel.app import Trama
from panel.pulls import Forge
from panel.repository import Access, GitError, configure, create_branch, git


class Projects:
    def setUp(self):
        env = patch.dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
        env.start()
        self.addCleanup(env.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "upstream"
        self.project = self.root / "local project"
        self.source.mkdir()
        configure(self.source, "Demo", "demo@example.org")
        git(self.source, "symbolic-ref", "HEAD", "refs/heads/main")
        (self.source / "code").write_text("before")
        git(self.source, "add", ".")
        git(self.source, "commit", "-qm", "Initial")
        git(self.source, "branch", "topic")
        git(self.root, "clone", "-q", self.source, self.project)
        configure(self.project, "Demo", "demo@example.org")
        self.before = git(self.project, "rev-parse", "HEAD")
        spec = self.source / "openspec/changes/finished"
        spec.mkdir(parents=True)
        (spec / "tasks.md").write_text("- [x] Imported")
        (self.source / "code").write_text("after")
        git(self.source, "add", ".")
        git(self.source, "commit", "-qm", "Upstream")
        git(self.source, "branch", "-f", "topic")
        git(self.source, "tag", "unrelated")
        self.after = git(self.source, "rev-parse", "HEAD")


class BaseTests(Projects, unittest.TestCase):
    def test_follow_head_and_isolate_specs(self):
        p = self.project
        branch = create_branch(p, self.root / "data")
        (branch.folder / "code").write_text("in progress")
        fetch_head = p / ".git/FETCH_HEAD"
        fetch_head.write_text("untouched")
        refs = git(p, "show-ref")
        self.assertEqual(base.sync(p, ""), base.Status(behind=1))
        self.assertEqual(git(p, "show-ref"), refs)
        self.assertEqual((p / "code").read_text(), "before")
        self.assertEqual(base.sync(p, "", apply=True).behind, 1)
        self.assertEqual((p / "code").read_text(), "after")
        self.assertEqual(git(p, "rev-parse", "HEAD"), self.after)
        self.assertEqual(git(p, "rev-parse", "origin/main"), self.after)
        self.assertEqual(fetch_head.read_text(), "untouched")
        self.assertEqual(git(p, "rev-parse", "origin/topic"), self.before)
        self.assertFalse(git(p, "tag"))
        self.assertEqual(base.sync(p, "", apply=True), base.Status())
        self.assertEqual(git(branch.tree, "rev-parse", "HEAD"), self.before)
        self.assertEqual((branch.folder / "code").read_text(), "in progress")
        self.assertEqual(create_branch(p, self.root / "data").base, self.after)
        with self.assertRaisesRegex(GitError, "especificación"):
            base.sync(p, "refs/heads/" + branch.name, apply=True)

    def test_other_local_branch_and_named_upstream(self):
        p = self.project
        git(p, "remote", "rename", "origin", "team")
        git(p, "branch", "--track", "my-base", "team/topic")
        (p / "code").write_text("local edits")
        git(p, "add", "code")
        index = git(p, "write-tree")
        base.sync(p, "refs/heads/my-base", apply=True)
        self.assertEqual(git(p, "rev-parse", "my-base"), self.after)
        self.assertEqual(git(p, "rev-parse", "HEAD"), self.before)
        self.assertEqual(git(p, "write-tree"), index)
        self.assertEqual((p / "code").read_text(), "local edits")

    def test_remote_selection_waits_for_explicit_update(self):
        ref = "refs/remotes/origin/topic"
        p = self.project
        self.assertEqual(base.sync(p, ref).behind, 1)
        self.assertEqual(git(p, "rev-parse", ref), self.before)
        base.sync(p, ref, apply=True)
        self.assertEqual(git(p, "rev-parse", ref), self.after)
        self.assertEqual(git(p, "rev-parse", "HEAD"), self.before)
        self.assertEqual(create_branch(p, self.root / "data", base_ref=ref).base, self.after)

    def test_local_changes_and_divergence(self):
        p = self.project
        (p / "code").write_text("local edits")
        git(p, "add", "code")
        with self.assertRaisesRegex(GitError, "cambios locales"):
            base.sync(p, "", apply=True)
        self.assertEqual(git(p, "rev-parse", "HEAD"), self.before)
        git(p, "commit", "-qm", "Local")
        local = git(p, "rev-parse", "HEAD")
        self.assertEqual(base.sync(p, "", apply=True), base.Status(1, 1))
        self.assertEqual(git(p, "rev-parse", "HEAD"), local)
        self.assertEqual((p / "code").read_text(), "local edits")

    def test_head_changes_and_ignored_files(self):
        p = self.project
        with self.assertRaisesRegex(GitError, "ha cambiado"):
            base.sync(p, "", apply=True, checkout="develop")
        (p / ".git/info/exclude").write_text("openspec/\n")
        local = p / "openspec/changes/finished/tasks.md"
        local.parent.mkdir(parents=True)
        local.write_text("local only")
        with self.assertRaises(GitError):
            base.sync(p, "", apply=True)
        self.assertEqual(local.read_text(), "local only")
        self.assertEqual(git(p, "rev-parse", "HEAD"), self.before)

    def test_upstream_rechecked_after_fetch(self):
        p = self.project
        fetch = base.fetch

        def reconfigure(*args):
            tip = fetch(*args)
            git(p, "config", "branch.main.merge", "refs/heads/topic")
            return tip

        with patch.object(base, "fetch", reconfigure), self.assertRaisesRegex(GitError, "ha cambiado"):
            base.sync(p, "", apply=True)
        self.assertEqual(git(p, "rev-parse", "HEAD"), self.before)

    def test_worktree_in_use_and_missing_remote(self):
        p = self.project
        git(p, "branch", "topic", self.before)
        git(p, "worktree", "add", "-q", self.root / "occupied", "topic")
        with self.assertRaisesRegex(GitError, "otra copia"):
            base.sync(p, "refs/heads/topic", apply=True)
        self.assertEqual(git(p, "rev-parse", "topic"), self.before)
        self.source.rename(self.root / "offline")
        with self.assertRaises(GitError):
            base.sync(p, "", apply=True)
        self.assertEqual(git(p, "rev-parse", "HEAD"), self.before)


class BaseUI(Projects, unittest.IsolatedAsyncioTestCase):
    async def test_branch_states_follow_selected_base_and_ignore_late_results(self):
        app = Trama(self.root / "data")
        self.addCleanup(app.store.db.close)
        p = self.project
        branch = create_branch(p, app.store.home)
        git(branch.tree, "commit", "--allow-empty", "-qm", "change")
        head = git(branch.tree, "rev-parse", "HEAD")
        git(p, "branch", "develop")
        git(p, "merge", "--ff-only", branch.name)
        git(p, "remote", "set-url", "--push", "origin", "git@github.com:org/demo.git")
        with patch.object(app, "poll_bases"), patch.object(app, "probe_access"):
            async with app.run_test() as pilot:
                app.open_project(p)
                await pilot.pause()
                app.access = Access("origin", heads={"main": head})
                app.branches = {branch.name: branch}

                async def check(ref, expected):
                    app.base_ref = ref
                    app.update_git()
                    await app.workers.wait_for_complete()
                    state = app.git_states[branch.name]
                    self.assertIs(state.integrated, expected)
                    self.assertIs(state.pending_push, True)
                    self.assertEqual(state.main, "En main")

                await check("refs/heads/develop", False)
                old = app.status_context
                await check("refs/heads/main", True)
                await app.branch_states(old, app.branches).wait()
                self.assertIs(app.git_states[branch.name].integrated, True)
                await check("refs/remotes/origin/topic", False)
                await check("", True)
                await check("refs/heads/missing", None)
                app.forge = Forge.parse("https://gitlab.com/org/demo")
                app.update_git()
                await app.workers.wait_for_complete()
                self.assertIsNone(app.git_states[branch.name].pending_push)

    async def test_updates_catalog_and_checks_inactive_tabs(self):
        app = Trama(self.root / "data")
        self.addCleanup(app.store.db.close)
        async with app.run_test(size=(110, 32)) as pilot:
            self.assertFalse(app.w("update-base").display)
            app.open_project(self.project)
            await pilot.pause(.4)
            self.assertIn("↓1", str(app.w("update-base").label))
            self.assertFalse(app.items)
            tab = app.active_page
            app.action_home()
            with patch("panel.git_ui.base.sync", return_value=base.Status(behind=2)) as sync:
                app.poll()
                sync.assert_not_called()
                tab.base_due = 0
                app.poll()
                app.poll()
                await pilot.pause(.2)
                sync.assert_called_once_with(self.project, "", apply=False, checkout=None)
            app.switch_tab(app.pages.index(tab))
            await pilot.pause()
            self.assertIn("↓2", str(app.w("update-base").label))
            await pilot.click("#update-base")
            await pilot.pause(.5)
            self.assertEqual(tab.base_status, base.Status())
            self.assertEqual(git(self.project, "rev-parse", "HEAD"), self.after)
            self.assertIn("finished", [s.name for s in app.items])
            app.base_ref = "refs/remotes/origin/feature/long-branch-name"
            app.w("crumb").update(" / very-long-project-name-for-the-top-bar")
            tab.base_status = base.Status(behind=132)
            for lang in ("es", "en"):
                app.prefs.language = lang
                app.localize()
                for width in (160, 135, 118, 110, 96, 80, 64, 48, 160):
                    await pilot.resize_terminal(width, 32)
                    await pilot.pause()
                    self.assertEqual(app.w("update-base").region.height, 1)
                    self.assertIn("↓132", str(app.w("update-base").label))
                    self.assertLessEqual(app.w("quit" if width >= 80 else "settings").region.right, width)
                    self.assertEqual(app.w("issue").tooltip, app.tr("Resolver incidencia"))
                    if width == 160:
                        for name, label in (("free", "＋ Sesión libre"), ("issue", "Resolver incidencia"),
                                            ("connections", "Conexiones")):
                            self.assertEqual(str(app.w(name).label), app.tr(label))

    async def test_release_and_git_actions_are_independent(self):
        app = Trama(self.root / "data")
        async with app.run_test(size=(160, 32)) as pilot:
            app.open_project(self.project)
            await pilot.pause(.4)
            app.base_ref = "refs/remotes/origin/feature/long-branch-name"
            app.w("crumb").update(" / very-long-project-name-for-the-top-bar")
            app.active_page.base_status = base.Status(behind=132)
            app.offer = Release("0.10.2", "a" * 64)
            update = app.w("update-trama")
            for lang, label in (("es", "Actualizar y reiniciar"), ("en", "Update and restart")):
                app.prefs.language = lang
                app.localize()
                app.layout_panels()
                for width in (160, 110, 80, 48, 160):
                    await pilot.resize_terminal(width, 32)
                    await pilot.pause()
                    buttons = [w for w in app.w("bar").children if w.display and w.can_focus]
                    self.assertEqual(buttons[-1], update)
                    for name in ("git-base", "update-base", "connections", "settings"):
                        self.assertIn(app.w(name), buttons)
                    for left, right in zip(buttons, buttons[1:]):
                        self.assertLessEqual(left.region.right, right.region.x)
                    self.assertLessEqual(update.region.right, width)
                    self.assertEqual(str(update.label), label if width == 160 else "⇧")
                    self.assertIn(label, str(update.tooltip))
            with patch.object(app, "action_update_base") as sync, patch.object(app, "action_update_trama") as install:
                await pilot.click("#update-base")
                sync.assert_called_once()
                install.assert_not_called()
                self.assertTrue(update.display)
                await pilot.click("#update-trama")
                install.assert_called_once()
                sync.assert_called_once()
