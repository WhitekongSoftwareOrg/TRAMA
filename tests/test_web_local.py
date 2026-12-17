import asyncio
import errno
import json
import logging
import os
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus

from panel.app import Trama
from panel import repository, web_local
from test_connections import Clients, until


def channel(web, **options):
    options.setdefault("origin", web.url[:-1])
    return connect("ws" + web.url[4:] + "view", proxy=None, **options)


class Local(Clients, unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, HOME=str(self.root)))
        self.app = Trama(self.root / "a")
        self.web = self.app.web

    async def test_instances(self):
        other = Trama(self.root / "b")
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen()
            async with other.run_test():
                async with self.app.run_test() as pilot:
                    ports = {busy.getsockname()[1]}
                    for web in (self.web, other.web):
                        await web.startup
                        port = int(web.url.split(":")[-1][:-1])
                        self.assertNotIn(port, ports)
                        ports.add(port)
                        for server in web.servers:
                            address = server.sockets[0].getsockname()
                            self.assertIn(address[0], ("127.0.0.1", "::1"))
                            self.assertEqual(address[1], port)
                    async with channel(self.web):
                        pass
                    client = await channel(self.web)
                    address = self.web.servers[0].sockets[0].getsockname()
                    await pilot.press("f10")
                await asyncio.wait_for(client.wait_closed(), 2)
                with socket.socket() as again:
                    again.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    again.bind(address)
                async with channel(other.web):
                    pass
                self.assertEqual(busy.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN), 1)

    async def test_partial(self):
        original = socket.socket.bind
        failed = []

        def collide(sock, address):
            if address[0] == "::1" and not failed:
                failed.append(sock)
                raise OSError(errno.EADDRINUSE, "busy")
            return original(sock, address)

        with patch.object(socket.socket, "bind", collide), patch("socket.has_ipv6", True):
            sockets = web_local.reserve()
            for sock in sockets:
                sock.close()
            self.assertEqual(failed[0].fileno(), -1)
        with patch.object(web_local, "reserve", side_effect=PermissionError):
            async with self.app.run_test() as pilot:
                await self.web.startup
                self.assertIsNone(self.web.url)
                await pilot.press("alt+c")
                self.assertEqual(len(self.app.screen_stack), 2)

    async def test_cancel_startup(self):
        reserved = socket.socket()
        reserved.bind(("127.0.0.1", 0))
        with patch.object(web_local, "reserve", return_value=[reserved]), \
                patch.object(web_local, "serve", return_value=asyncio.Event().wait()):
            async with self.app.run_test() as pilot:
                await pilot.press("f10")
        self.assertEqual(reserved.fileno(), -1)
        self.assertIsNone(self.web.url)

    async def test_boundary(self):
        async with self.app.run_test():
            for origin in (None, "null", "https://example.org", "http://localhost:1"):
                with self.assertRaises(InvalidStatus):
                    async with channel(self.web, origin=origin):
                        self.fail()
            with self.assertRaises(InvalidStatus):
                async with channel(self.web, additional_headers={"Host": "other"}):
                    self.fail()
            for data in ({"key": "f10"}, {"resume": "old"}, {"ticket": "T1/test"}):
                async with channel(self.web) as client:
                    await client.send(json.dumps(data))
                    with self.assertRaises(ConnectionClosed):
                        await client.recv()

    async def test_tokens(self):
        web = self.web
        web.clock = lambda: now
        now = 0
        async with self.app.run_test():
            old = web.issue()
            now += 30
            self.assertFalse(web.redeem(old))
            ticket = web.issue()
            self.assertFalse(web_local.LocalWeb(self.app).redeem(ticket))
            with self.assertNoLogs("websockets.server", logging.DEBUG):
                async with channel(web) as client:
                    await client.send(json.dumps({"ticket": ticket}))
                    token = json.loads(await client.recv())["resume"]
                    self.assertFalse(web.redeem(ticket))
                async with channel(web) as client:
                    await client.send(json.dumps({"resume": token}))
                    renewal = json.loads(await client.recv())["resume"]
                    self.assertNotEqual(renewal, token)
                    self.assertNotIn(token, web.sessions)
            pending = web.issue()
        self.assertNotIn(renewal, web.sessions)
        self.assertFalse(web.redeem(pending))

    async def test_manual(self):
        web = self.web
        async with self.app.run_test() as pilot:
            async with channel(web) as a, channel(web) as b:
                await a.send('{"request":true}')
                first = json.loads(await a.recv())["request"]
                await b.send('{"request":true}')
                second = json.loads(await b.recv())["request"]
                self.assertNotEqual(first, second)
                await pilot.pause()
                self.assertEqual(self.app.screen.ref, first)

                await pilot.press("ctrl+y")
                self.assertIn("resume", json.loads(await a.recv()))
                self.assertEqual(self.app.screen.ref, second)
                await a.send('{"key":"y","ctrl":true}')
                await pilot.pause()
                self.assertEqual(self.app.screen.ref, second)
                await pilot.press("escape")
                with self.assertRaises(ConnectionClosed):
                    await b.recv()
                self.assertFalse(web.pending)

    async def test_remote_independent(self):
        async with self.app.run_test():
            await self.start(self.app.connections)
            invitation = self.service.invitation.code
            async with channel(self.web) as client:
                await client.send(json.dumps({"ticket": self.web.issue()}))
                self.assertIn("resume", json.loads(await client.recv()))
                self.assertEqual(self.service.invitation.code, invitation)
                self.assertFalse(self.service.clients)
                self.route.state = None
                await until(lambda: self.route.closed)
                await asyncio.wait_for(await client.ping(), 1)

    async def authorize(self, client):
        await client.send(json.dumps({"ticket": self.web.issue()}))
        return json.loads(await client.recv())["resume"]

    async def screen_text(self, client, expected):
        async with asyncio.timeout(4):
            while True:
                frame = json.loads(await client.recv())
                text = "\n".join("".join(cell[0] for cell in line) for line in frame["rows"].values())
                if expected in text:
                    return frame

    async def test_documents(self):
        app = self.app
        project = self.root / "example"
        change = project / "openspec/changes/hello"
        change.mkdir(parents=True)
        repository.git(project, "init", "-q")
        repository.configure(project, "Test", "test@example.org")
        (change / "proposal.md").write_text("# UnoUno")
        (change / "design.md").write_text("# DosDos")
        async with app.run_test(size=(130, 36)) as pilot:
            app.open_project(project)
            await pilot.pause()
            selected = app.page, app.key, app.doc
            async with channel(self.web) as client:
                await self.authorize(client)
                await self.screen_text(client, "UnoUno")
                self.assertEqual(selected, (app.page, app.key, app.doc))
                x, y = app.w("next").region.offset
                for size in ([18, 30], list(app.size)):
                    for mouse in ("down", "up"):
                        await client.send(json.dumps(dict(mouse=mouse, size=size, x=x, y=y)))
                    if size[0] == 18:
                        await pilot.pause()
                        self.assertEqual(app.doc, 0)
                await self.screen_text(client, "DosDos")
                self.assertEqual(app.doc, 1)
                await pilot.click("#prev")
                await self.screen_text(client, "UnoUno")
                app.prefs.language = "en"
                app.localize()
                app.layout_panels()
                await self.screen_text(client, "Settings")
                await pilot.resize_terminal(110, 30)
                frame = await self.screen_text(client, "UnoUno")
                self.assertEqual(frame["size"], [110, 30])

    async def test_agent(self):
        app = self.app
        app.free_root = self.root
        self.enterContext(patch("panel.preferences.installed", return_value={"codex": True}))
        mux = self.enterContext(patch.object(app, "mux"))
        mux.start.return_value = "test-agent"
        mux.sessions.return_value = {"test-agent"}
        mux.frame.return_value = "0 0 0 0 0\nReady"
        mux.run.return_value = "0\nReady"
        async with app.run_test() as pilot:
            await pilot.press("ctrl+n", "enter")
            async with channel(self.web) as client:
                token = await self.authorize(client)
                await self.screen_text(client, "Ready")
                await client.send('{"key":"ñ"}')
                await until(lambda: mux.send.called)
                mux.frame.return_value = "0 0 0 0 0\nAnswered"
                await self.screen_text(client, "Answered")
                self.assertIn("Answered", str(app.terminal.content))
            async with channel(self.web) as client:
                await client.send(json.dumps({"resume": token}))
                await client.recv()
                await self.screen_text(client, "Answered")
            mux.send.assert_called_once_with("test-agent", "ñ", True)
            self.assertEqual(mux.start.call_count, 1)

    async def test_slow(self):
        app = self.app
        gate = asyncio.Event()
        frames = []

        class Reader:
            async def send(self, message):
                frames.append(json.loads(message))
                await gate.wait()

        async with app.run_test() as pilot:
            dirty = asyncio.Event()
            self.web.views.add(dirty)
            dirty.set()
            task = asyncio.create_task(web_local.paint(app, Reader(), dirty))
            try:
                await until(lambda: frames)
                for width in (92, 96, 100):
                    await pilot.resize_terminal(width, 32)
                await pilot.press("alt+c")
                self.assertEqual(len(app.screen_stack), 2)
                self.assertEqual(len(frames), 1)
                gate.set()
                await until(lambda: len(frames) > 1)
                self.assertEqual(frames[1]["size"], [100, 32])
                self.assertEqual(len(frames[1]["rows"]), 32)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def test_http(self):
        from urllib.request import urlopen
        from urllib.error import HTTPError

        async with self.app.run_test():
            for path in ("", "local.js"):
                with await asyncio.to_thread(urlopen, self.web.url + path) as response:
                    self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
                    self.assertNotIn(b"https://", response.read())
            with self.assertRaises(HTTPError):
                await asyncio.to_thread(urlopen, self.web.url + "panel/app.py")

    async def test_browser(self):
        app = self.app
        with patch("panel.web_local.launch", return_value=True) as launch:
            async with app.run_test() as pilot:
                launch.assert_not_called()
                url = self.web.url
                self.web.url = None
                app.localize()
                await pilot.click("#browser")
                launch.assert_not_called()
                self.web.url = url
                app.localize()
                await pilot.pause(.3)
                await pilot.click("#browser")
                await until(lambda: launch.call_count == 1)
                app.w("browser").focus()
                await pilot.pause(.3)
                await pilot.press("enter")
                await until(lambda: launch.call_count == 2)
                links = [call.args[0] for call in launch.call_args_list]
                self.assertNotEqual(*links)
                for link in links:
                    self.assertEqual(link.split("#")[0], url)
                    self.assertTrue(self.web.redeem(link.split("#")[1]))

    async def test_failure(self):
        app = self.app
        async with app.run_test() as pilot:
            app.open_project(self.root)
            await pilot.pause()
            before = app.page, app.project, app.key
            for lang, text in (("es", "No se pudo"), ("en", "Could not")):
                app.prefs.language = lang
                with patch("panel.web_local.subprocess.Popen") as popen, patch.object(app, "notify") as notice:
                    if lang == "es":
                        popen.side_effect = FileNotFoundError
                    else:
                        popen.return_value.wait.return_value = 1
                    await self.web.open_browser()
                    message = notice.call_args.args[0]
                    self.assertIn(text, message)
                    self.assertIn(self.web.url, message)
                    self.assertNotIn("#", message)
                    self.assertFalse(self.web.tickets)
                    self.assertEqual(before, (app.page, app.project, app.key))
