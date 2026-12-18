import asyncio
from contextlib import chdir
import json
import logging
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, Mock, patch

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from panel import base, repository
from panel.app import Trama
from panel.connection_ui import ConnectionPanel
from panel.widgets import FreeSessionFolder, NewSpec
from panel import tailscale as ts
from panel.connections import Connections, Invitations

HOST = "equipo.ejemplo.ts.net"


class Codes(unittest.IsolatedAsyncioTestCase):
    def test_select_instance(self):
        a, b = Invitations(), Invitations()
        a.issue(HOST, 8443)
        b.issue(HOST, 8444)
        version, host, port, secret = b.code.split("/")
        self.assertEqual(version, "T1")
        self.assertIs({(HOST, 8443): a, (HOST, 8444): b}[host, int(port)], b)
        self.assertNotEqual(a.instance, b.instance)
        self.assertRegex(secret, "^[A-Z2-7]{26}$")
        self.assertFalse(a.consume(secret))
        self.assertTrue(b.consume(secret))
        self.assertIsNotNone(a.code)

    async def test_expiry_rotation_and_race(self):
        now = 0
        codes = Invitations(lambda: now)
        codes.issue(HOST, 8443)
        first = codes.code.split("/")[-1]
        now = 299
        self.assertEqual(codes.remaining, 1)
        self.assertTrue(codes.consume(first))
        codes.issue(HOST, 8443)
        second = codes.code.split("/")[-1]
        self.assertNotEqual(first, second)
        now += 300
        self.assertFalse(codes.consume(second))
        self.assertIsNone(codes.code)
        codes.issue(HOST, 8443)
        old = codes.code.split("/")[-1]
        codes.issue(HOST, 8443)
        new = codes.code.split("/")[-1]
        self.assertFalse(codes.consume(old))
        self.assertFalse(codes.consume(("A" if new[0] != "A" else "B") + new[1:]))

        async def redeem():
            await asyncio.sleep(0)
            return codes.consume(new)

        self.assertCountEqual(await asyncio.gather(redeem(), redeem()), [True, False])
        self.assertIsNone(codes.code)


async def until(condition, timeout=3):
    async with asyncio.timeout(timeout):
        while not condition():
            await asyncio.sleep(.01)


def status():
    return {"BackendState": "Running", "Self": {"TailscaleIPs": ["100.64.0.5"], "ID": "machine", "Online": True, "DNSName": HOST + "."},
            "CurrentTailnet": {"MagicDNSSuffix": "ejemplo.ts.net", "MagicDNSEnabled": True, "StableID": "test"},
            "CertDomains": [HOST]}


class Routes(unittest.IsolatedAsyncioTestCase):
    async def test_no_invitation_on_failure(self):
        for state, config, expected in [
            (dict(status(), BackendState="Stopped"), {}, ts.OFFLINE),
            (dict(status(), CertDomains=[]), {}, ts.HTTPS),
            (status(), {"TCP": {str(p): {} for p in ts.PORTS}}, ts.OCCUPIED),
            (status(), {"Foreground": {"user": {"AllowFunnel": {HOST + ":8443": True}}}}, ts.PUBLIC),
        ]:
            with self.subTest(error=expected), patch.object(ts, "query", side_effect=[state, config]), \
                    patch.object(ts, "launch") as launch:
                service = Connections()
                service.generate()
                await until(lambda: not service.busy)
                self.assertEqual(service.error, expected)
                self.assertIsNone(service.invitation.code)
                self.assertIsNone(service._server)
                launch.assert_not_called()
        for error, expected in [(FileNotFoundError, ts.MISSING), (PermissionError, ts.DENIED)]:
            with patch("asyncio.create_subprocess_exec", side_effect=error):
                service = Connections()
                service.generate()
                await until(lambda: not service.busy)
                self.assertEqual(service.error, expected)
                self.assertIsNone(service.invitation.code)

    async def test_leave_foreign_route_untouched(self):
        process = Mock(returncode=None, wait=AsyncMock())
        other = {"TCP": {"8443": {"HTTPS": True}}}
        config = {"Foreground": {"other": other}}

        async def launch(*args, **kwargs):
            self.assertEqual(args[:2], ("serve", "--https=8444"))
            self.assertTrue(kwargs["foreground"])
            self.assertRegex(args[2], r"^http://127\.0\.0\.1:\d+$")
            config["Foreground"]["own"] = {
                "TCP": {"8444": {"HTTPS": True}},
                "Web": {HOST + ":8444": {"Handlers": {"/": {"Proxy": args[2]}}}}}
            return process

        writer = Mock(wait_closed=AsyncMock())
        tls = self.enterContext(patch("asyncio.open_connection", return_value=(None, writer)))
        with patch.object(ts, "query", side_effect=lambda *a: status() if a == ("status",) else config), \
                patch.object(ts, "launch", side_effect=launch) as start:
            service = Connections()
            service.generate()
            await until(lambda: not service.busy)
            self.assertTrue(service.invitation.code.startswith(f"T1/{HOST}/8444/"))
            self.assertEqual(tls.call_args.args, ("100.64.0.5", 8444))
            self.assertTrue(tls.call_args.kwargs["ssl"].check_hostname)
            self.assertEqual(tls.call_args.kwargs["server_hostname"], HOST)
            writer.close.assert_called_once()
            await service.close()
            process.terminate.assert_called_once()
            start.assert_called_once()
            self.assertEqual(other, {"TCP": {"8443": {"HTTPS": True}}})
            del config["Foreground"]["own"]
            tls.side_effect = OSError("TLS unavailable")
            retry = Connections()
            retry.generate()
            await until(lambda: not retry.busy)
            self.assertEqual(retry.error, ts.UNAVAILABLE)
            self.assertIsNone(retry.invitation.code)
            self.assertIsNone(retry._server)


def network():
    state = status()
    state["Peer"] = {
        str(n): {"ID": str(n), "TailscaleIPs": [f"100.64.0.{n}"], "DNSName": f"client{n}.ejemplo.ts.net.",
                 "Online": True, "InNetworkMap": True, "ShareeNode": n == 3} for n in range(1, 4)
    }
    return state


class FakeRoute:
    host = HOST

    def __init__(self, port=8443):
        self.port = port
        self.destination = f"{self.host}:{port}"
        self.state = network()
        self.local_port = None
        self.closed = False

    async def open(self, port):
        self.local_port = port

    async def check(self):
        if not self.state:
            raise ts.AccessError(ts.LOST)
        return self.state

    async def close(self):
        self.closed = True


class Clients:
    async def start(self, service):
        self.service = service
        self.addAsyncCleanup(service.close)
        self.route = service.route = FakeRoute()
        self.proxy = self.enterContext(patch.object(ts, "trusted_proxy", return_value=True))
        await self.generate()

    async def generate(self):
        self.service.generate()
        await until(lambda: not self.service.busy)
        self.secret = self.service.invitation.code.split("/")[-1]

    async def socket(self, peer=1, origin=None, path="/trama/v1", headers=None, route=None):
        route = route or self.route
        extra = {"X-Forwarded-Host": route.destination, "X-Forwarded-Proto": "https",
                 "X-Forwarded-For": f"100.64.0.{peer}"}
        extra.update(headers or {})
        ws = await connect(f"ws://{route.destination}{path}", host="127.0.0.1",
                           port=route.local_port, proxy=None, origin=origin,
                           additional_headers=extra, logger=logging.getLogger("test.client"))
        self.addAsyncCleanup(ws.close)
        return ws

    async def join(self, client="android"):
        web = client == "web"
        ws = await self.socket(2 if web else 1, "https://app.example" if web else None)
        await ws.send(json.dumps(dict(type="pair", client=client, secret=self.secret)))
        reply = json.loads(await ws.recv())
        self.assertEqual(reply["type"], "connected")
        self.assertEqual(reply["instance"], self.service.invitation.instance)
        self.assertEqual(self.service.clients[reply["connection"]], client)
        return ws, reply["connection"]

    async def reject(self, data=None, **options):
        ws = await self.socket(**options)
        try:
            await ws.send(json.dumps(data if data is not None else
                                     dict(type="pair", client="android", secret=self.secret)))
            await ws.recv()
        except ConnectionClosed as exc:
            self.assertEqual(ws.close_code, 1008)
            self.assertNotIn(self.secret, str(exc))
        else:
            self.fail("unexpected response")
        self.assertTrue(self.service.invitation.code)
        self.assertFalse(self.service.clients)


class Channels(Clients, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        service = Connections()
        service.ping_interval = service.ping_timeout = .2
        await self.start(service)

    async def test_untrusted_or_shared_peer(self):
        self.proxy.return_value = False
        await self.reject(headers={"Tailscale-User-Login": "fake@example.org"})
        self.proxy.return_value = True
        await self.reject(peer=3)
        await self.reject(peer=4)
        await self.reject(headers={"X-Forwarded-For": "100.64.0.1, 100.64.0.3"})
        await self.reject(headers={"Tailscale-Funnel-Request": "?1"})
        await self.reject(headers={"X-Forwarded-Host": "other.example"})
        self.route.state["Peer"]["1"]["DNSName"] = "alien.other.ts.net."
        await self.reject()
        await self.join("web")

    async def test_invalid_requests_preserve_invitation(self):
        for origin in ("null", "http://example.org", "https://app.example/path", "https://a@b", "https://a:0"):
            await self.reject(origin=origin)
        await self.reject(path="/trama/v1?foo=bar")
        await self.reject(dict(type="pair", client="web", secret=self.secret))
        await self.reject(dict(type="pair", client="android"))
        await self.reject(dict(type="pair", client="android", secret=self.secret, command="read"))
        await self.join()

    async def test_per_peer_limit(self):
        for _ in range(5):
            await self.reject(dict(type="pair", client="android", secret="incorrect"))
        await self.reject()
        await self.join("web")

    async def test_two_clients(self):
        other = Connections()
        self.addAsyncCleanup(other.close)
        other.route = FakeRoute(8444)
        other.generate()
        await until(lambda: not other.busy)
        other_secret = other.invitation.code.split("/")[-1]
        await self.reject(route=other.route)
        await self.reject(peer=4)
        mobile, a = await self.join()
        self.assertIsNone(self.service.invitation.code)
        await self.generate()
        browser, b = await self.join("web")
        self.assertNotEqual(a, b)
        self.assertEqual(self.service.clients, {a: "android", b: "web"})
        self.assertFalse(other.clients)
        await mobile.close()
        await until(lambda: a not in self.service.clients)
        self.assertEqual(self.service.clients, {b: "web"})
        await browser.close()
        await until(lambda: self.route.closed)
        self.assertFalse(self.service.clients)
        self.assertFalse(other.route.closed)
        self.assertTrue(other.invitation.consume(other_secret))

    async def test_ping_timeout(self):
        ws, key = await self.join()
        ws.transport.pause_reading()
        try:
            await until(lambda: key not in self.service.clients)
        finally:
            ws.transport.resume_reading()

    async def test_no_remote_operations_or_traces(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(chdir(folder))
        marker = folder / "command"
        client_logger = logging.getLogger("test.client")
        client_logger.disabled = True
        self.addCleanup(setattr, client_logger, "disabled", False)
        with self.assertLogs(level="DEBUG") as logs:
            logging.debug("capture")
            for operation in ("files", "history", "credentials", "attachments", "sessions", "exec",
                              "context", "actions", "run", "status", "schedule.create"):
                if not self.service.invitation.code:
                    await self.generate()
                secret = self.secret
                ws, _ = await self.join()
                await self.generate()
                await ws.send(json.dumps(dict(type=operation, command=f"touch {marker}", secret=secret)))
                with self.assertRaises(ConnectionClosed) as error:
                    await ws.recv()
                self.assertEqual(ws.close_code, 1008)
                self.assertNotIn(secret, str(error.exception))
                self.assertNotIn(secret, repr(logs.output))
                self.assertFalse(self.service.clients)
                self.assertFalse(list(folder.iterdir()))

    async def test_authentication_deadline_and_size(self):
        self.service.auth_timeout = .1
        ws = await self.socket()
        await asyncio.wait_for(ws.wait_closed(), 2)
        self.assertEqual(ws.close_code, 1008)
        ws = await self.socket()
        await ws.send("a" * 1025)
        await asyncio.wait_for(ws.wait_closed(), 2)
        self.assertEqual(ws.close_code, 1009)
        self.assertTrue(self.service.invitation.code)


class Lifecycle(Clients, unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, HOME=str(self.root), GIT_CONFIG_GLOBAL="/dev/null",
                                     GIT_CONFIG_NOSYSTEM="1"))
        self.app = Trama(self.root / "data")
        self.addCleanup(self.app.store.db.close)
        self.app.free_root = self.root

    async def test_idle_and_exit_during_start(self):
        app = self.app
        service = app.connections
        service.route = FakeRoute()
        with patch.object(service.route, "open") as start:
            async def waiting(port):
                await asyncio.Event().wait()
            start.side_effect = waiting
            async with app.run_test() as pilot:
                await pilot.press("alt+c")
                self.assertIsInstance(app.screen, ConnectionPanel)
                start.assert_not_called()
                self.assertIsNone(service._server)
                await pilot.click("#generate")
                await until(lambda: start.called)
                await pilot.press("f10")
            self.assertTrue(service.route.closed)
            self.assertIsNone(service._server)
            self.assertIsNone(service.invitation.code)

    async def test_expire_without_client(self):
        now = 0
        await self.start(Connections(lambda: now))
        now += 300
        await until(lambda: self.route.closed)
        self.assertIsNone(self.service.invitation.code)
        await until(lambda: self.service._server is None)

    async def test_network_loss_retry_and_exit(self):
        app = self.app
        async with app.run_test() as pilot:
            await self.start(app.connections)
            first, _ = await self.join()
            await self.generate()
            old = self.secret
            self.route.state = None
            await until(lambda: self.route.closed)
            await asyncio.wait_for(first.wait_closed(), 2)
            self.assertFalse(self.service.clients)
            self.assertIsNone(self.service.invitation.code)
            self.assertEqual(self.service.error, ts.LOST)
            self.route.state = network()
            self.route.closed = False
            await until(lambda: not self.service.busy)
            await self.generate()
            await self.reject(dict(type="pair", client="android", secret=old))
            second, _ = await self.join()
            await self.generate()
            pending = self.secret
            port = self.route.local_port
            await pilot.press("f10")
        self.assertIsNone(self.service.invitation.code)
        self.assertTrue(self.route.closed)
        self.assertFalse(self.service.clients)
        await asyncio.wait_for(second.wait_closed(), 2)
        with self.assertRaises(ConnectionRefusedError):
            _, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.close()
            await writer.wait_closed()
        for file in app.store.home.rglob("*"):
            if file.is_file():
                for secret in (old, pending):
                    self.assertNotIn(secret.encode(), file.read_bytes())

    async def test_bar_all_contexts(self):
        app = self.app
        project = self.root / "example folder"
        project.mkdir()
        repository.git(project, "init", "-q")
        repository.configure(project, "Test", "test@example.org")
        self.enterContext(patch("panel.preferences.installed", return_value={"codex": True}))
        self.enterContext(patch.object(app.mux, "start", return_value="free-test"))
        self.enterContext(patch.object(app.mux, "sessions", return_value={"free-test"}))
        self.enterContext(patch.object(app.mux, "run", return_value=""))
        async with app.run_test(size=(110, 32)) as pilot:
            for context in ("home", "project", "free"):
                if context == "project":
                    app.open_project(project)
                    await pilot.pause(.3)
                    app.base_ref = "refs/remotes/origin/feature/long-branch-name"
                    app.w("crumb").update(" / very-long-project-name-for-the-top-bar")
                    app.active_page.base_status = base.Status(behind=132)
                if context == "free":
                    await pilot.press("ctrl+n", "enter")
                    self.assertTrue(app.active_page.free)
                for language in ("es", "en"):
                    app.prefs.language = language
                    app.localize()
                    app.layout_panels()
                    for width in (160, 135, 118, 110, 96, 80, 64, 48, 160):
                        await pilot.resize_terminal(width, 32)
                        await pilot.pause(.05)
                        bar = app.w("bar")
                        buttons = [w for w in bar.children if w.display and w.can_focus]
                        self.assertIn(app.w("connections"), buttons)
                        for left, right in zip(buttons, buttons[1:]):
                            self.assertLessEqual(left.region.right, right.region.x)
                        self.assertLessEqual(buttons[-1].region.right, width)
                        self.assertIs(buttons[-1], app.w("browser"))
                        self.assertIn(app.tr("Abrir en el navegador"), str(buttons[-1].tooltip))
                        self.assertIn(app.web.url, str(buttons[-1].tooltip))
                        self.assertGreater(buttons[-1].region.width, 0)
                        footer, bell = app.w("footer"), app.w("agent-alert")
                        self.assertTrue(bell.is_on_screen)
                        self.assertTrue(footer.region.contains_region(bell.region))
                        for button in footer.children:
                            if button is not bell and button.can_focus and button.display:
                                self.assertLessEqual(button.region.right, bell.region.x)
                        if context == "project":
                            for name in ("git-base", "update-base", "settings"):
                                self.assertIn(app.w(name), buttons)
                            self.assertIs(buttons[buttons.index(app.w("free")) + 1], app.w("issue"))
                            for name, form in (("issue", NewSpec), ("free", FreeSessionFolder),
                                               ("connections", ConnectionPanel)):
                                self.assertTrue(await pilot.click("#" + name))
                                self.assertIsInstance(app.screen, form)
                                await pilot.press("escape")
                for keyboard in (True, False):
                    previous = app.focused, app.page, app.key
                    if keyboard:
                        await pilot.press("alt+c")
                    else:
                        self.assertTrue(await pilot.click("#connections"))
                    self.assertIsInstance(app.screen, ConnectionPanel)
                    await pilot.press("escape")
                    self.assertEqual((app.focused, app.page, app.key), previous)

    async def test_translations_retry_selection_and_tabs(self):
        app = self.app
        project = self.root / "project"
        project.mkdir()
        repository.git(project, "init", "-q")
        repository.configure(project, "Test", "test@example.org")
        async with app.run_test(size=(48, 30)) as pilot:
            self.service = app.connections
            self.route = self.service.route = FakeRoute()
            self.enterContext(patch.object(ts, "trusted_proxy", return_value=True))
            now = 0
            self.service.invitation.clock = lambda: now
            for lang, empty, retry, generate in (
                ("es", "Sin conexiones activas", "Reintentar", "Generar código"),
                ("en", "No active connections", "Retry", "Generate code"),
            ):
                app.prefs.language = lang
                app.localize()
                app.layout_panels()
                await pilot.press("alt+c")
                panel = app.screen
                field = panel.query_one("#invitation")
                button = panel.query_one("#generate")
                self.assertEqual(panel.query_one("#clients").content, empty)
                self.assertEqual(str(button.label), generate)
                with patch.object(self.route, "open", side_effect=ts.AccessError(ts.MISSING)):
                    await pilot.click("#generate")
                    await pilot.pause(.3)
                self.assertEqual(str(button.label), retry)
                self.assertEqual(panel.query_one("#connection-status").content, app.tr(ts.MISSING))
                self.assertFalse(field.display)
                await pilot.click("#generate")
                await pilot.pause(.3)
                self.assertTrue(field.display)
                self.assertIn("5:00", panel.query_one("#connection-status").content)
                field.focus()
                await pilot.press("ctrl+a")
                self.assertEqual(field.selected_text, self.service.invitation.code)
                self.assertFalse(app.clipboard)
                self.secret = field.text.split("/")[-1]
                mobile, key = await self.join()
                await pilot.pause(.3)
                self.assertFalse(field.display)
                self.assertEqual(field.text, "")
                await self.generate()
                browser, other = await self.join("web")
                await pilot.press("escape")
                app.open_project(project)
                await pilot.pause()
                await pilot.press("alt+c")
                rows = app.screen.query_one("#clients")
                self.assertIn(key, rows.content)
                self.assertIn(other, rows.content)
                await mobile.close()
                await pilot.pause(.3)
                self.assertNotIn(key, rows.content)
                self.assertIn(other, rows.content)
                await self.generate()
                now += 300
                await pilot.pause(.3)
                self.assertFalse(app.screen.query_one("#invitation").display)
                await browser.close()
                await pilot.press("escape", "f1")
                await until(lambda: self.service._server is None)

    @unittest.skipUnless(os.getenv("TRAMA_TEST_TMUX"), "requiere sockets de tmux")
    async def test_local_tmux_survives_remote_shutdown(self):
        app = self.app
        fake = self.root / "codex"
        fake.write_text("#!/bin/sh\ncat\n")
        fake.chmod(0o700)
        self.enterContext(patch.dict(os.environ, PATH=str(self.root) + ":" + os.environ["PATH"]))
        self.addCleanup(app.mux.run, "kill-server", optional=True)
        async with app.run_test() as pilot:
            await pilot.press("ctrl+n", "enter")
            name = app.agent.name
            await self.start(app.connections)
            ws, _ = await self.join()
            await self.generate()
            await pilot.press("f10")
        await asyncio.wait_for(ws.wait_closed(), 2)
        again = Trama(app.store.home)
        async with again.run_test():
            self.assertIn(name, again.mux.sessions())
            self.assertIn(name, [page.session for page in again.pages])
            self.assertFalse(again.connections.clients)
            self.assertFalse(again.connections.invitation.consume(self.secret))
            self.assertIsNone(again.connections._server)
