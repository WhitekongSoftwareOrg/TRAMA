import asyncio
from contextlib import nullcontext
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import threading
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, Mock, patch
from urllib.error import HTTPError

from panel import releases, updates, repository
from panel.app import Trama
from panel.releases import Release

OFFER = Release("0.2.0", "a" * 64)


def published(version, **changes):
    release = Release(version, OFFER.sha256)
    item = dict(draft=False, prerelease=False, tag_name="v" + version,
                body=f"SHA-256\n```\n{release.sha256}  {release.filename}\n```",
                assets=[dict(name=release.filename, state="uploaded", browser_download_url=release.url)])
    return item | changes


def page(items, more=False):
    return nullcontext(Mock(read=Mock(return_value=json.dumps(items).encode()),
                            headers={"Link": '<https://other.invalid>; rel="next"'} if more else {}))


class Selection(unittest.TestCase):
    def select(self, *pages, current="0.1.0"):
        with patch("panel.releases.build_opener") as build:
            fetch = build.return_value.open
            fetch.side_effect = pages
            result = releases.latest(current)
            self.assertEqual(fetch.call_count, len(pages))
            for n, call in enumerate(fetch.call_args_list, 1):
                req, = call.args
                self.assertEqual(req.full_url, f"https://api.github.com/repos/WhitekongSoftwareOrg/TRAMA/releases?per_page=100&page={n}")
                self.assertIsNone(req.data)
                self.assertEqual(req.headers, {"User-agent": "Trama", "Accept": "application/vnd.github+json"})
            return result

    def test_numeric_versions(self):
        for version in ("0.2.0", "1.0.0"):
            self.assertEqual(self.select(page([published(version)])).version, version)
        self.assertIsNone(self.select(page([published(v) for v in ("0.0.9", "0.1.0")])))

    def test_pages_and_unusable_releases(self):
        invalid = [published("2.0.0", **change) for change in (
            dict(draft=True), dict(prerelease=True), dict(assets=[]), dict(body=None), dict(body="bad"),
            dict(assets=published("3.0.0")["assets"]), dict(body=published("3.0.0")["body"]))]
        invalid.extend(published(v) for v in ("1.0.0-rc.1", "01.0.0", "2.0", "1.0.x"))
        first = page([published("0.2.0"), published("0.10.0")], True)
        second = page([*invalid, published("0.10.2"), published("0.2.1")])
        self.assertEqual(self.select(first, second, current="0.1.9").version, "0.10.2")
        self.assertEqual(self.select(first, second, current="0.10.0").version, "0.10.2")


class Isolated:
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.appdir = self.home / ".local/opt/trama"
        self.root = self.appdir / "versions/first"
        self.root.mkdir(parents=True)
        (self.appdir / ".trama-install").touch()
        (self.appdir / "current").symlink_to(self.root)
        (self.root / "pyproject.toml").write_text('[project]\nversion = "0.1.0"\n')
        env = patch.dict(os.environ, HOME=temp.name, XDG_DATA_HOME=temp.name + "/data",
                         XDG_CONFIG_HOME=temp.name + "/config", TRAMA_START_DIR=temp.name,
                         TRAMA_RESTORE="", GH_TOKEN="private")
        env.start()
        self.addCleanup(env.stop)


class Startup(Isolated, unittest.IsolatedAsyncioTestCase):
    def app(self, root=None):
        app = Trama()
        app.free_root = root or self.root
        self.timers = []
        real_timer = app.set_timer

        def timer(delay, callback=None, **options):
            if callback == app.start_release_check:
                self.timers.append((delay, callback))
                return
            return real_timer(delay, callback, **options)

        app.set_timer = timer
        return app

    async def advance(self, now):
        for delay, callback in list(self.timers):
            if delay <= now:
                self.timers.remove((delay, callback))
                callback()
        await asyncio.sleep(0)

    @patch("panel.releases.check", return_value=OFFER)
    async def test_only_once(self, check):
        app = self.app()
        async with app.run_test() as pilot:
            await pilot.press("ctrl+t")
            await self.advance(4.9)
            check.assert_not_called()
            await self.advance(5)
            check.assert_awaited_once()
            self.assertEqual(app.offer, OFFER)
            await pilot.press("ctrl+pageup")
            await self.advance(60)
            check.assert_awaited_once()

    @patch("panel.releases.check")
    async def test_development_and_early_quit(self, check):
        for name in ("clone", "worktree"):
            path = self.home / name
            path.mkdir()
            if name == "clone":
                (path / ".git").mkdir()
            else:
                (path / ".git").touch()
            async with self.app(path).run_test() as pilot:
                await pilot.pause()
                await self.advance(10)
                check.assert_not_called()
        async with self.app().run_test() as pilot:
            await pilot.pause()
            self.assertEqual(len(self.timers), 1)
            await pilot.press("f10")
        check.assert_not_called()

    async def test_slow_check_does_not_block_input_or_shutdown(self):
        waiting = asyncio.Event()
        child = Mock(returncode=None, communicate=waiting.wait, wait=AsyncMock())
        app = self.app()
        with patch("asyncio.create_subprocess_exec", return_value=child):
            async with app.run_test() as pilot:
                await pilot.pause()
                await self.advance(5)
                await pilot.press("a")
                field = app.screen.query_one("#path")
                field.focus()
                await pilot.press("x", "y")
                self.assertIn("xy", field.value)
                await pilot.press("escape", "f10")
            child.kill.assert_called_once()
            waiting.set()
            self.assertIsNone(app.offer)

    async def test_errors_and_deadline(self):
        for error in (OSError(), HTTPError("url", 429, "", {}, None), TimeoutError()):
            with patch("panel.releases.build_opener") as build, self.assertRaises(OSError):
                build.return_value.open.side_effect = [page([published("1.0.0")], True), error]
                releases.latest("0.1.0")
        with patch("panel.releases.build_opener") as build, self.assertRaises(ValueError):
            build.return_value.open.return_value = nullcontext(Mock(read=Mock(return_value=b"{")))
            releases.latest("0.1.0")
        for code, output in ((1, b""), (0, b"?"), (None, None)):
            child = Mock(returncode=code, wait=AsyncMock(), communicate=AsyncMock(return_value=(output, None)))
            if code is None:
                child.communicate = asyncio.Event().wait
            with patch("asyncio.create_subprocess_exec", return_value=child), patch.object(releases, "TIMEOUT", .05):
                app = self.app()
                async with app.run_test() as pilot:
                    await pilot.pause()
                    await self.advance(5)
                    await app.release_check
                    self.assertIsNone(app.offer)
                    self.assertEqual(len(app.screen_stack), 1)
                    if code is None:
                        child.kill.assert_called_once()


def package(version="0.2.0", extra=None):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as archive:
        for name, value in [("pyproject.toml", f'[project]\nversion = "{version}"\n'),
                            ("trama", "launcher"), ("scripts/install.sh", "#!/bin/sh\nexit 0\n")]:
            member = tarfile.TarInfo("trama-0.2.0/" + name)
            member.size = len(value)
            archive.addfile(member, io.BytesIO(value.encode()))
        if extra:
            archive.addfile(extra)
    return data.getvalue()


class Installation(Isolated, unittest.TestCase):
    def prepare(self, data, digest=None):
        with patch("panel.updates.build_opener") as build:
            build.return_value.open.return_value = io.BytesIO(data)
            result = updates.prepare(self.root, Release(OFFER.version, digest or hashlib.sha256(data).hexdigest()))
            build.return_value.open.assert_called_once_with(OFFER.url, timeout=30)
            self.addCleanup(result.lock.close)
            return result

    def intact(self):
        self.assertTrue(updates.managed(self.root))
        self.assertEqual(list(self.root.parent.iterdir()), [self.root])

    def test_bad_packages_and_retry(self):
        for name, kind in [("/outside", tarfile.REGTYPE), ("trama-0.2.0/../../outside", tarfile.REGTYPE),
                           ("trama-0.2.0/link", tarfile.SYMTYPE), ("trama-0.2.0/link", tarfile.LNKTYPE),
                           ("trama-0.2.0/pipe", tarfile.FIFOTYPE)]:
            extra = tarfile.TarInfo(name)
            extra.type = kind
            extra.linkname = "/outside"
            with self.assertRaises(ValueError):
                self.prepare(package(extra=extra))
            self.intact()
        with self.assertRaises(ValueError), patch("panel.updates.unpack") as unpack:
            self.prepare(package(), OFFER.sha256)
        unpack.assert_not_called()
        with self.assertRaises(ValueError):
            self.prepare(package("0.3.0"))
        self.intact()
        with patch("panel.updates.build_opener") as build, self.assertRaises(OSError):
            build.return_value.open.side_effect = ConnectionResetError()
            updates.prepare(self.root, OFFER)
        self.intact()
        with patch("panel.updates.subprocess.run", side_effect=subprocess.CalledProcessError(1, "npm")), \
                self.assertRaises(subprocess.CalledProcessError):
            self.prepare(package())
        self.intact()
        prepared = self.prepare(package())
        self.assertEqual(releases.version_at(prepared.target), OFFER.version)
        self.assertTrue(updates.managed(self.root))

    def test_concurrent_and_stale(self):
        first = self.prepare(package())
        with self.assertRaises(BlockingIOError):
            self.prepare(package())
        first.activate()
        first.lock.close()
        with patch("panel.updates.download") as download:
            for root, version in [(self.root, "0.2.0"), (first.target, "0.1.0"), (first.target, "0.2.0")]:
                with self.assertRaises(ValueError):
                    updates.prepare(root, Release(version, OFFER.sha256))
            download.assert_not_called()
        self.assertTrue(updates.managed(first.target))
        self.assertTrue(self.root.is_dir())

    def test_unavailable_launcher_restores_reference(self):
        prepared = self.prepare(package())
        (prepared.target / "trama").unlink()
        with patch("panel.updates.os.execve", side_effect=SystemExit) as fallback:
            with self.assertRaises(SystemExit):
                updates.restart(prepared, ([["", "", ""]], 0), self.home)
        fallback.assert_called_once()
        self.assertTrue(updates.managed(self.root))

    def test_confirm_or_restore_once(self):
        state = [[["", "", "tmux-session"], [str(self.home), "key", ""]], 1]
        for mode, command in (("failed", "exit 1"), ("timeout", "exec sleep 20"),
                              ("success", 'echo 1 >&"$TRAMA_READY_FD"')):
            prepared = self.prepare(package())
            launcher = prepared.target / "trama"
            launcher.write_text('#!/bin/bash\necho "$$" >> "$HOME/start"\n' + command + '\n')
            with patch("panel.updates.os.execve", side_effect=SystemExit) as fallback:
                if mode == "success":
                    self.assertEqual(updates.restart(prepared, state, self.home, .5), 0)
                    fallback.assert_not_called()
                    self.assertTrue(updates.managed(prepared.target))
                else:
                    with self.assertRaises(SystemExit):
                        updates.restart(prepared, state, self.home, .5)
                    fallback.assert_called_once()
                    path, args, env = fallback.call_args.args
                    self.assertEqual(args, [self.root / "trama"])
                    self.assertEqual(env["TRAMA_ROLLBACK"], "1")
                    self.assertNotIn("TRAMA_READY_FD", env)
                    self.assertEqual(json.loads(env["TRAMA_RESTORE"]), state)
                    self.assertEqual(env["TRAMA_RESTART_DIR"], str(self.home))
                    self.assertEqual(env["TRAMA_FONT_ACTIVE"], "1")
                    self.assertTrue(updates.managed(self.root))
            log = self.home / "start"
            pid, = log.read_text().splitlines()
            with self.assertRaises(ProcessLookupError):
                os.kill(int(pid), 0)
            log.unlink()
            self.assertTrue(prepared.lock.closed)


class UpdateUI(Isolated, unittest.IsolatedAsyncioTestCase):
    async def test_offer_during_input_and_across_tabs(self):
        app = Trama()
        self.enterContext(patch.object(app.mux, "sessions", return_value={"free-test"}))
        self.enterContext(patch.object(app.mux, "run", return_value=""))
        self.enterContext(patch("panel.releases.check", return_value=OFFER))
        prepare = self.enterContext(patch("panel.updates.prepare"))
        async with app.run_test(size=(160, 32)) as pilot:
            button = app.w("update-trama")
            self.assertFalse(button.display)
            self.assertFalse(button.region.width)
            self.assertNotIn(button, app.screen.focus_chain)
            app.store.remember("free-test", self.root, "free", "", [])
            project = self.home / "demo"
            project.mkdir()
            repository.configure(project, "Demo", "demo@example.org")
            app.open_project(project)
            app.open_free_tab(app.store.active({"free-test"})[0])
            await pilot.pause()
            self.assertTrue(app.terminal.has_focus)
            await app.check_releases()
            await pilot.pause()
            self.assertTrue(app.terminal.has_focus)
            for lang, label in (("en", "Update and restart"), ("es", "Actualizar y reiniciar")):
                app.prefs.language = lang
                app.localize()
                app.action_home()
                for index in (app.page, 0, 1):
                    app.switch_tab(index)
                    await pilot.pause()
                    self.assertTrue(button.display)
                    self.assertEqual(str(button.label), label)
                    self.assertEqual(len(app.query("#update-trama")), 1)
            await pilot.press("f10")
        prepare.assert_not_called()

    async def test_double_activation_retry_and_restart(self):
        gate = threading.Event()
        self.addCleanup(gate.set)
        app = Trama()
        prepared = Mock()

        def fail(*args):
            gate.wait(5)
            raise OSError()

        self.enterContext(patch("panel.releases.check", return_value=OFFER))
        prepare = self.enterContext(patch("panel.updates.prepare", side_effect=fail))
        notify = self.enterContext(patch.object(app, "notify"))
        async with app.run_test(size=(160, 32)) as pilot:
            app.prefs.language = "en"
            await app.check_releases()
            await pilot.pause()
            self.assertTrue(await pilot.click("#update-trama"))
            await pilot.press("alt+u")
            prepare.assert_called_once_with(app.free_root, OFFER)
            button = app.w("update-trama")
            self.assertTrue(button.disabled)
            self.assertEqual(str(button.label), "Updating…")
            gate.set()
            await app.workers.wait_for_complete()
            self.assertFalse(button.disabled)
            notify.assert_called_with("Could not update Trama. Try again.", severity="error")
            prepare.side_effect = None
            prepare.return_value = prepared
            app.connections.invitation.issue("demo.test.ts.net", 8443)
            await pilot.press("alt+u")
        self.assertEqual(prepare.call_count, 2)
        self.assertEqual(app.return_value, (prepared, ([["", "", "", False]], 0)))
        self.assertIsNone(app.connections.invitation.code)

    async def test_localized_rollback(self):
        for lang, message in (("es", "Se recuperó"), ("en", "was restored")):
            os.environ["TRAMA_ROLLBACK"] = "1"
            app = Trama()
            app.prefs.language = lang
            with patch.object(app, "notify") as notify:
                async with app.run_test() as pilot:
                    await pilot.pause()
                    notify.assert_called_once()
                    self.assertIn(message, notify.call_args.args[0])
                    self.assertNotIn("TRAMA_ROLLBACK", os.environ)
