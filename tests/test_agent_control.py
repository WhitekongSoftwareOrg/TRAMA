"""Independent inventory: effects -> Textual controls, bindings (@) and gestures."""
import ast
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from panel.app import Trama, FOOTER_ACTIONS

ROOT = Path(__file__).resolve().parents[1]
VIEWS = {
    "local": {
        "editor.confirm": "markdown-source save discard continue",
        "services.stop": "stop-confirm stop-cancel",
        "change.complete": "complete",
        "jobs.conversation": "schedule",
    },
    "dashboard": {
        "home.open": "@home home @back", "project.open": "@add add first projects path dirs hidden choose",
        "folder.browse": "path dirs hidden", "project.clone": "@clone clone repo-url repo-parent clone-go paste-url",
        "history.filter": "@recent recent history-filter", "background.show": "scenery",
    },
    "workspace": {
        "tab.open": "@new_tab new-tab", "tab.close": "@close_tab TabStrip.middle",
        "tab.select": "@cycle(-1) @cycle(1) prev-tab next-tab TabStrip.click TabStrip.wheel",
        "section.open": "@agents @files @progress @services @shell @specs @expand @connections @settings "
                        "show-history show-files progress show-services shell show-specs leave expand connections settings",
        "section.close": "hide-files hide-services hide-shell cancel close-connections dismiss-diff comparison-close",
        "layout.resize": "Divider.drag", "app.quit": "@quit quit",
    },
    "reader": {
        "catalog.filter": "all base changes pending spec-search filter-all filter-working filter-push filter-pr",
        "editor.open": "edit-doc", "jobs.open": "jobs @jobs job-search", "issue.open": "issue", "entry.select": "specs Map.click",
        "document.open": "prev next", "progress.jump": "TaskPoint.click TaskPoint.enter",
        "view.scroll": "reader.wheel right.wheel", "clipboard.copy": "copy-doc @copy_selection",
    },
    "planning": {
        "plan.draft": "description", "plan.create": "@create begin create description submit NewSpec.ctrl+s",
        "plan.edit": "@edit edit", "plan.attach": "attach attachments NewSpec.ctrl+o",
        "baseline.start": "@baseline baseline", "development.start": "@develop develop",
    },
    "sessions": {
        "session.start": "@free free free-tool free-destination",
        "history.search": "session-search session-results", "session.resume": "resume",
        "session.close": "close-dead", "alert.open": "@alert",
        "terminal.input": "Console.key", "terminal.focus": "Console.click",
        "terminal.scroll": "Console.wheel", "clipboard.copy": "copy-terminal copy-shell",
        "clipboard.paste": "@system_paste paste-terminal paste-shell paste-input",
        "field.select": "@select_field",
    },
    "git": {
        "git.configure": "settings-git git-name git-email git-url git-ssh save-git",
        "base.select": "git-base base-filter base-options", "base.update": "update-base",
        "branch.create": "@branch make-branch git-spec",
        "diff.show": "@diff diff since-base since-head reload-diff patch-files",
        "git.upload": "@upload upload publish", "pr.create": "@pull_request pull-request trail-create "
                     "pr-base pr-title pr-body pr-submit pr-cancel",
        "pr.open": "existing-pr trail-link pr-link", "conflict.check": "check-conflicts",
        "conflict.resolve": "comparison-agent",
    },
    "panels": {
        "files.root": "tree-branch tree-project", "files.list": "reload-tree", "files.expand": "tree FileTree.right FileTree.left",
        "file.open": "open-path FileTree.o", "services.filter": "dev-ports all-ports",
        "services.refresh": "reload-services", "connections.generate": "generate",
        "settings.preview": "pick-theme pick-accent", "theme.set": "pick-theme", "settings.save": "pick-accent custom-accent pick-tool pick-language "
                    "pick-font pick-size full-permissions pick-shell-layout save-settings",
    },
}


def missing_controls(bindings):
    covered = {item for view in VIEWS.values() for words in view.values() for item in words.split()}
    actual = set(FOOTER_ACTIONS)
    actual.update("@" + (b.action if hasattr(b, "action") else b[1]) for b in bindings)
    for path in (ROOT / "panel").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") in {
                    "Button", "IssueButton", "ConnectionButton", "BrowserButton", "AlertBell", "Input", "OptionList", "GlassList", "SpecList",
                    "Select", "Checkbox", "TextArea", "Link", "FileTree"}:
                actual.update(k.value.value for k in node.keywords if k.arg == "id" and isinstance(k.value, ast.Constant))
    # Read-only invitation, local-only decisions, cross-project alert history and local view controls.
    local_only = {"invitation", "@agent_links", "agent-links", "revoke-link", "renew-link", "allow-once",
                  "agent-alert", "alert-search", "alert-results", "browser", "toggle-git-tree",
                  "delete-spec", "confirm-delete"}
    return actual - covered - local_only


class Inventory(unittest.TestCase):
    def test_controls(self):
        self.assertEqual(missing_controls(Trama.BINDINGS), set())
        self.assertEqual(missing_controls([*Trama.BINDINGS, ("x", "extra", "")]), {"@extra"})


class Contract(unittest.TestCase):
    def test_strict(self):
        from panel.agent_protocol import parse, unique, Rejected
        from types import SimpleNamespace
        tabs = [SimpleNamespace(id=i, name="Lumbre") for i in ("t1", "t2")]
        self.assertIs(unique(tabs, "t2"), tabs[1])
        with self.assertRaises(Rejected):
            unique(tabs, "Lumbre")
        req = dict(version=1, command="run", action="document.open",
                   args=dict(tab="t1", entry="changes/reservar-butacas", document="design.md"))
        self.assertEqual(parse(req), "run")
        for extra in (dict(version=2), dict(version=True), dict(args={**req["args"], "extra": 1}),
                      dict(approve=True), dict(action="approve")):
            with self.assertRaises(Rejected) as caught:
                parse({**req, **extra})
            self.assertNotEqual(caught.exception.diagnostic("es"), caught.exception.diagnostic("en"))

    def test_cli(self):
        for args, code in ((["help"], 0), (["context"], 1), (["run", "unknown"], 1)):
            with patch.dict(os.environ, TRAMA_AGENT_LINK="", TRAMA_FONT_ACTIVE=""):
                p = subprocess.run([ROOT / "trama", "agent", *args], input="{}", text=True, capture_output=True)
            result = json.loads(p.stdout)
            self.assertEqual(p.returncode, code)
            self.assertEqual(len(p.stdout.splitlines()), 1)
            self.assertEqual(result["version"], 1)
            if args == ["context"]:
                self.assertEqual(result["error"]["code"], "offline")

    def test_launch_modes(self):
        import runpy
        import sys
        for args in ([], ["--desktop"], ["agent", "help"]):
            with patch.object(sys, "argv", ["panel", *args]), patch.dict(os.environ, TRAMA_FONT_ACTIVE=""), \
                    patch("panel.preferences.open_font", return_value=True) as launch, \
                    patch("panel.dot_art.detect") as graphics, patch("builtins.print"):
                with self.assertRaises(SystemExit):
                    runpy.run_module("panel.__main__")
                self.assertEqual(launch.called, args[:1] != ["agent"])
                graphics.assert_not_called()

    def test_examples(self):
        import shlex
        from panel.agent_cli import build
        for line in (ROOT / "docs/manual.md").read_text().splitlines():
            if "trama agent " in line and line.startswith(("echo ", "trama ")):
                words = shlex.split(line)
                build(words[words.index("agent")+1:], json.loads(words[1]) if words[0] == "echo" else None)


class Local(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        config = self.root / "gitconfig"
        config.write_text("[user]\n name = Test\n email = test@example.org\n")
        env = patch.dict(os.environ, XDG_RUNTIME_DIR=temp.name, HOME=temp.name, XDG_DATA_HOME=temp.name,
                         GIT_CONFIG_GLOBAL=str(config), GIT_CONFIG_NOSYSTEM="1")
        env.start()
        self.addCleanup(env.stop)

    async def test_private(self):
        from panel.agent_channel import Channel, Rejected
        import socket
        import asyncio
        a, b = Trama(self.root / "a"), Trama(self.root / "b")
        async with a.run_test() as pilot, b.run_test():
            ca, cb = a.control.channel, b.control.channel
            self.assertNotEqual(ca.address, cb.address)
            self.assertEqual([s.family for s in ca.server.sockets], [socket.AF_UNIX])
            proc = await asyncio.create_subprocess_exec("sleep", "10")
            try:
                link = ca.bind("foreign", "free", None, self.root, "", proc.pid, ca.root / "foreign")
                with patch.dict(os.environ, TRAMA_AGENT_LINK=str(link.path)):
                    import panel.agent_cli as cli
                    result = await asyncio.to_thread(cli.send, dict(version=1, command="context"))
                    self.assertEqual(result["error"]["code"], "denied")
            finally:
                proc.terminate()
                await proc.wait()
            await pilot.press("f10")
        self.assertFalse(ca.address.exists() or cb.address.exists() or link.path.exists())
        ca.root.chmod(0o755)
        with self.assertRaises(Rejected):
            await ca.open()
        ca.root.chmod(0o700)
        with patch("panel.agent_cli.os.getuid", return_value=os.getuid()+1), self.assertRaises(Rejected):
            from panel.agent_cli import private
            import stat
            private(ca.root, stat.S_ISDIR, 0o700)

    async def test_clients(self):
        from panel.history import Conversation
        from panel.preferences import TOOLS
        app = Trama(self.root / "app")
        async with app.run_test():
            self.enterContext(patch("panel.agents.shutil.which", return_value="/client"))
            run = self.enterContext(patch.object(app.mux, "run"))
            for tool in TOOLS:
                for mode in ("free", "create", "edit", "develop", "resolve", "resume", "baseline", "shell"):
                    if mode == "resume":
                        app.mux.resume(Conversation(tool, "id", self.root, "", 1))
                    else:
                        app.mux.start(self.root, mode, "changes/x", "test", tool=tool)
                    args = run.call_args.args
                    enabled = mode not in ("shell", "baseline")
                    self.assertEqual(any(a.startswith("TRAMA_AGENT_LINK=") for a in args), enabled)
                    self.assertFalse(any(k.startswith("TRAMA_AGENT_") for k in app.mux.env))

    @unittest.skipUnless(os.getenv("TRAMA_TEST_TMUX"), "tmux")
    async def test_antigravity_planning(self):
        from panel.agent_cli import guide
        from panel.agent_protocol import Rejected
        from panel.repository import Branch
        cli = self.root / "agy"
        cli.write_text('#!/bin/sh\n[ "$1" = --help ] && exit 0\nprintf "%s\\n" "$TRAMA_CLI" "$TRAMA_AGENT_GUIDE" "$@" > launch\n'
                       'while read -r line; do :; done\n')
        cli.chmod(0o700)
        self.enterContext(patch.dict(os.environ, PATH=f"{self.root}:"+os.environ["PATH"]))
        app = Trama(self.root / "data")
        self.addCleanup(app.mux.run, "kill-server", optional=True)
        async with app.run_test() as pilot:
            app.open_project(self.root)
            for lang in ("es", "en"):
                app.prefs.language = lang
                folder = self.root / ("copy " + lang)
                folder.mkdir()
                branch = Branch("spec/"+lang, folder, folder, "changes/x", ())
                app.store.save_branch(self.root, branch)
                name = app.mux.start(folder, "edit", "changes/x", tool="agy", language=lang)
                app.store.remember(name, self.root, "edit", branch.key, [], "agy")
                with self.assertRaises(Rejected):
                    app.control.renew(name)
                app.control.associate(name, "edit", folder)
                link = app.control.channel.links[name][1]
                result = await self.run_action(app, link, "development.start", tab=app.active_page.id,
                                               entry=branch.key)
                self.assertEqual(result["error"]["code"], "denied")
                await pilot.pause(.1)
                lines = (folder / "launch").read_text().splitlines()
                self.assertEqual(lines[:2], [str(ROOT / "trama"), str(guide(lang))])
                self.assertIn("--prompt-interactive", lines)
                self.assertNotIn("--dangerously-skip-permissions", lines)
                self.assertIn("TRAMA_AGENT_GUIDE", (folder / "launch").read_text())

    @unittest.skipUnless(os.getenv("TRAMA_TEST_TMUX"), "tmux")
    async def test_survivor(self):
        from panel.agent_protocol import Rejected
        fake = self.root / "pi"
        fake.write_text('#!/bin/sh\nwhile read -r name; do "$TRAMA_CLI" agent context > "$name.json"; done\n')
        fake.chmod(0o700)
        self.enterContext(patch.dict(os.environ, PATH=str(self.root)+":"+os.environ["PATH"]))
        home = self.root / "app"
        app = Trama(home)
        self.addCleanup(app.mux.run, "kill-server", optional=True)

        async def context(instance, pilot, label):
            instance.mux.send(name, label, literal=True)
            instance.mux.send(name, "Enter")
            path = self.root / (label + ".json")
            for _ in range(25):
                await pilot.pause(.05)
                if path.exists() and path.stat().st_size:
                    break
            result = json.loads(path.read_text())
            self.assertEqual(result["data"]["instance"], instance.control.channel.instance)

        async with app.run_test() as pilot:
            app.open_independent("free", self.root, "pi")
            name = app.agent.name
            link = app.control.channel.links[name][1]
            first = link.path.read_text()
            await context(app, pilot, "first")
            await pilot.press("ctrl+g")
            await pilot.click("#revoke-link")
            self.assertFalse(link.path.exists())
            await pilot.click("#renew-link")
            self.assertNotEqual(first, link.path.read_text())
            await pilot.press("escape", "f10")
        self.assertFalse(link.path.exists())
        b = Trama(home)
        async with b.run_test() as pilot:
            b.store.db.execute("UPDATE agent_origins SET phase=''")
            with self.assertRaises(Rejected):
                b.control.renew(name)
            await pilot.press("ctrl+g")
            await pilot.click("#renew-link")
            renewed = b.control.channel.links[name][1]
            self.assertEqual(link.pid, renewed.pid)
            await context(b, pilot, "second")
            self.assertNotEqual(first, renewed.path.read_text())
            self.assertFalse(app.control.channel.current(link))

    def bind(self, app, phase="free", project=None, name="agent"):
        from panel.repository import Branch
        project = project or app.free_root
        folder, key = project, ""
        if phase != "free":
            folder = self.root / "copy"
            folder.mkdir(exist_ok=True)
            branch = Branch("spec/test", folder, folder, "changes/x", ())
            app.store.save_branch(project, branch)
            key = branch.key
        app.store.remember(name, project, phase, key, [])
        with patch.object(app.mux, "pane_pid", return_value=os.getpid()):
            app.control.associate(name, phase, folder)
        return app.control.channel.links[name][1]

    async def run_action(self, app, link, name, **args):
        return await app.control.request(link, dict(version=1, command="run", action=name, args=args))

    async def test_authorization(self):
        app = Trama(self.root / "data")
        app.prefs.full_permissions = True
        async with app.run_test():
            app.open_project(self.root)
            tab = app.active_page.id
            for phase in ("edit", "develop"):
                link = self.bind(app, phase, self.root, phase)
                for name, args in [("development.start", dict(tab=tab, entry=link.key)),
                                   ("git.upload", dict(tab=tab, entry=link.key)),
                                   ("terminal.input", dict(tab=tab, session="other", text="x")),
                                   ("section.open", dict(tab=tab, section="terminal")),
                                   ("section.close", dict(tab=tab, section="settings", decision="save")),
                                   ("files.list", dict(tab=tab, root="project"))]:
                    result = await self.run_action(app, link, name, **args)
                    self.assertEqual(result["error"]["code"], "denied", name)
                app.store.db.execute("UPDATE agent_origins SET phase='free' WHERE name=?", (phase,))
                result = await app.control.request(link, dict(version=1, command="context"))
                self.assertEqual(result["error"]["code"], "denied")

    async def test_review(self):
        app = Trama(self.root / "data")
        async with app.run_test() as pilot:
            self.enterContext(patch.object(app.mux, "sessions", return_value={"agent"}))
            link = self.bind(app)
            effect = self.enterContext(patch.object(app.control, "perform", return_value={"ok": True}))
            for outcome in ("cancelled", "failed", "succeeded"):
                args = dict(full_permissions=True)
                result = await app.control.request(link, dict(version=1, command="run", action="settings.save", args=args))
                self.assertEqual(result["status"], "awaiting_user", result)
                self.assertEqual((await self.run_action(app, link, "approve"))["status"], "failed")
                await pilot.pause()
                if outcome == "failed":
                    args["full_permissions"] = False
                await pilot.click("#cancel" if outcome == "cancelled" else "#allow-once")
                await pilot.pause()
                final = await app.control.request(link, dict(version=1, command="status", id=result["id"]))
                self.assertEqual(final["status"], outcome, final)
            effect.assert_awaited_once()

    async def test_private_data(self):
        import logging
        app = Trama(self.root / "app")
        async with app.run_test():
            with self.assertLogs(level="INFO") as logs:
                logging.info("test")
                link = self.bind(app)
                secret = link.path.read_text().splitlines()[1]
                result = await self.run_action(app, link, "terminal.input", tab="bad", session="other", text=secret)
            for value in (result, app.control.results, logs.output, app.control.environment(link.session),
                          app.mux.env, app.saved, app.recent, list(app.store.db.iterdump())):
                self.assertNotIn(secret, repr(value))

    async def test_targets(self):
        app = Trama(self.root / "app")
        async with app.run_test() as pilot:
            self.enterContext(patch.object(app.mux, "sessions", return_value={"agent"}))
            link = self.bind(app)
            context = await app.control.request(link, dict(version=1, command="context"))
            self.assertIsNone(context["data"]["project"])
            for side in ("a", "b"):
                path = self.root / side / "Lumbre"
                path.mkdir(parents=True)
                app.open_project(path)
            async def accept(result):
                self.assertEqual(result["status"], "awaiting_user", result)
                await pilot.pause()
                await pilot.click("#allow-once")
                await pilot.pause()
                return await app.control.request(link, dict(version=1, command="status", id=result["id"]))
            data = (await accept(await self.run_action(app, link, "targets.list")))["data"]
            first, second = data["tabs"]
            self.assertNotEqual(first["project"], second["project"])
            self.assertNotEqual(first["id"], second["id"])
            result = await accept(await self.run_action(app, link, "tab.select", tab=first["id"]))
            self.assertEqual(result["data"]["tab"], app.active_page.id)
            self.assertEqual(app.project, self.root / "a/Lumbre")

    async def test_theme(self):
        from dataclasses import asdict
        app = Trama(self.root / "app")
        async with app.run_test() as pilot:
            self.enterContext(patch.object(app.mux, "sessions", return_value={"agent"}))
            link = self.bind(app)
            app.prefs.accent = "#123456"
            app.prefs.save(app.store.home)
            before = asdict(app.prefs)
            theme = (await self.run_action(app, link, "theme.list"))["data"]["themes"][0]
            self.assertNotEqual(theme, app.prefs.theme)
            async def expect_error(value, error):
                result = await self.run_action(app, link, "theme.set", theme=value)
                self.assertEqual(result["error"]["code"], error)
                self.assertEqual(asdict(app.prefs), before)
            await expect_error("unknown", "theme")
            await pilot.press("f9")
            await expect_error(theme, "dialog")
            await pilot.press("escape")
            with patch("panel.preferences.os.replace", side_effect=OSError):
                await expect_error(theme, "failed")
            self.assertEqual(json.loads((app.store.home / "settings.json").read_text()), before)
            result = await self.run_action(app, link, "theme.set", theme=theme)
            self.assertEqual(result["data"]["theme"], theme)
        new = Trama(self.root / "app")
        self.addCleanup(new.store.db.close)
        self.assertEqual(asdict(new.prefs), {**before, "theme": theme})

    async def test_manual(self):
        for lang in ("en", "es"):
            app = Trama(self.root / lang)
            app.prefs.language = lang
            project = self.root / lang / "Lumbre"
            folder = project / "openspec/changes/reservar-butacas"
            folder.mkdir(parents=True)
            (folder / "design.md").write_text("Butacas")
            async with app.run_test(size=(140, 32)):
                self.enterContext(patch.object(app.mux, "sessions", return_value={"agent"}))
                app.open_project(project)
                link = self.bind(app, project=project)
                async def run(name, **args):
                    result = await self.run_action(app, link, name, **args)
                    self.assertEqual(result["status"], "succeeded", result)
                    return result["data"]
                tab = (await run("targets.list"))["tabs"][0]["id"]
                entry = (await run("documents.list", tab=tab))[0]
                await run("document.open", tab=tab, entry=entry["entry"], document=entry["documents"][0])
                self.assertEqual(app.w("body").source, "Butacas")
                await run("section.open", tab=tab, section="files")
                await run("section.close", tab=tab, section="files")
                self.assertFalse((await run("sections.list", tab=tab))["sections"]["files"])
                self.assertFalse(app.w("files").display)
                theme = (await run("theme.list"))["themes"][0]
                await run("theme.set", theme=theme)
                self.assertEqual(app.prefs.theme, theme)

    async def accept(self, app, pilot, link, result):
        self.assertEqual(result["status"], "awaiting_user", result)
        await pilot.pause()
        await pilot.click("#allow-once")
        await pilot.pause()
        return await app.control.request(link, dict(version=1, command="status", id=result["id"]))

    async def test_clone(self):
        import asyncio
        app = Trama(self.root / "app")
        async with app.run_test() as pilot:
            self.enterContext(patch.object(app.mux, "sessions", return_value={"agent"}))
            link = self.bind(app)
            for success in (False, True):
                ready = asyncio.Event()
                async def clone(url, parent):
                    await ready.wait()
                    if not success:
                        raise OSError
                    (parent / "Lumbre").mkdir()
                    return parent / "Lumbre"
                with patch("panel.clone.clone_repo", side_effect=clone) as mocked:
                    result = await self.run_action(app, link, "project.clone", url="https://example.org/Lumbre",
                                                   parent=str(self.root))
                    pending = await self.accept(app, pilot, link, result)
                    self.assertEqual(pending["status"], "pending")
                    ready.set()
                    await pilot.pause()
                    final = await app.control.request(link, dict(version=1, command="status", id=result["id"]))
                    self.assertEqual(final["status"], "succeeded" if success else "failed")
                    self.assertEqual(self.root / "Lumbre" in app.store.projects(), success)
                    mocked.assert_awaited_once()
            await self.run_action(app, link, "tab.open")
            self.assertTrue(app.at_home)
            self.assertEqual((await self.run_action(app, link, "background.show", index=0))["data"]["index"], 0)

    async def test_develop(self):
        app = Trama(self.root / "app")
        project = self.root / "Lumbre"
        folder = project / "openspec/changes/idea"
        folder.mkdir(parents=True)
        tasks = folder / "tasks.md"
        tasks.write_text("- [ ] First")
        async with app.run_test(size=(140, 32)) as pilot:
            self.enterContext(patch.object(app.mux, "sessions", return_value={"agent", "dev"}))
            self.enterContext(patch.object(app.mux, "frame", return_value="0 0 0 0 0\n"))
            app.open_project(project)
            link = self.bind(app, project=project)
            app.store.remember("dev", project, "develop", "changes/idea", [])
            app.poll()
            await pilot.pause()
            args = dict(tab=app.active_page.id, entry="changes/idea")
            with patch.object(app.mux, "start") as start:
                result = await self.run_action(app, link, "development.start", **args)
                final = await self.accept(app, pilot, link, result)
                self.assertEqual(final["data"]["session"], "dev")
                start.assert_not_called()
            result = await self.run_action(app, link, "progress.jump", index=0, **args)
            self.assertEqual(result["status"], "succeeded", result)
            self.assertEqual(app.agent.name, "dev")
            self.assertEqual(tasks.read_text(), "- [ ] First")

    async def test_terminal(self):
        app = Trama(self.root / "app")
        async with app.run_test() as pilot:
            active = {"agent", "a", "b"}
            self.enterContext(patch.object(app.mux, "sessions", return_value=active))
            self.enterContext(patch.object(app.mux, "frame", return_value="0 0 0 0 0\n"))
            self.enterContext(patch.object(app, "update_activity"))
            link = self.bind(app)
            for name in ("a", "b"):
                app.store.remember(name, self.root, "free", "", [])
            app.poll()
            app.unread.update(a="x", b="y")
            app.waiting.add("b")
            async def accept(name, **args):
                final = await self.accept(app, pilot, link, await self.run_action(app, link, name, **args))
                self.assertEqual(final["status"], "succeeded", final)
            await accept("alert.open")
            self.assertEqual(app.agent.name, "b")
            with patch.object(app.mux, "paste") as paste:
                await accept("terminal.input", tab=app.active_page.id, session="b", text="test")
                paste.assert_called_once_with("b", "test")
            with patch.object(app.mux, "close", side_effect=active.remove) as close:
                await accept("session.close", session="b")
                close.assert_called_once_with("b")
                self.assertIn("a", active)
            await accept("history.search", query="a")

    async def test_git_review(self):
        from panel import repository as git
        from panel.git_ui import ReviewPush
        project = self.root / "project"
        change = project / "openspec/changes/idea"
        change.mkdir(parents=True)
        (change / "proposal.md").write_text("Idea")
        remote = self.root / "remote.git"
        git.git(self.root, "init", "--bare", remote)
        git.configure(project, "Test", "test@example.org", str(remote))
        app = Trama(self.root / "app")
        async with app.run_test(size=(140, 38)) as pilot:
            self.enterContext(patch.object(app.mux, "sessions", return_value={"agent"}))
            link = self.bind(app, project=project)
            app.open_project(project)
            tab = app.active_page.id
            await pilot.pause()
            result = await self.run_action(app, link, "branch.create", tab=tab, entry=app.key)
            await self.accept(app, pilot, link, result)
            await pilot.pause(.3)
            branch = app.branches[app.current.branch]
            head = git.git(branch.tree, "rev-parse", "HEAD")
            file = branch.tree / "example.txt"
            file.write_text("test")
            diff = await self.run_action(app, link, "diff.show", tab=tab, entry=app.key, scope="pending", file=file.name)
            self.assertIn(file.name, diff["data"]["files"])
            self.assertIn("test", str(app.screen.query_one("#patch").content))
            await pilot.press("escape")
            for cancel in (True, False):
                result = await self.run_action(app, link, "git.upload", tab=tab, entry=app.key)
                await self.accept(app, pilot, link, result)
                await pilot.pause(.25)
                self.assertIsInstance(app.screen, ReviewPush)
                self.assertIn(file.name, app.screen.plan.files)
                if cancel:
                    await pilot.press("escape")
                else:
                    file.write_text("changed")
                    await pilot.click("#publish")
                await pilot.pause(.3)
                final = await app.control.request(link, dict(version=1, command="status", id=result["id"]))
                self.assertEqual(final["status"], "cancelled" if cancel else "failed", final)
                self.assertEqual(git.git(branch.tree, "rev-parse", "HEAD"), head)
                self.assertFalse(git.git(remote, "branch"))

    async def test_panels(self):
        app = Trama(self.root / "app")
        async with app.run_test(size=(140, 38)) as pilot:
            self.enterContext(patch.object(app.mux, "sessions", return_value={"agent"}))
            from panel.services import Container, Endpoint, Listener
            self.enterContext(patch("panel.services.containers", return_value=[Container("a"*64, "db", "test", "up", "")]))
            self.enterContext(patch("panel.services.listening_ports", return_value=[Listener(Endpoint(22, "TCP", "*"))]))
            project = self.root / "Lumbre"
            project.mkdir()
            (project / "file").touch()
            app.open_project(project)
            link = self.bind(app, project=project)
            tab = app.active_page.id
            await self.run_action(app, link, "services.filter", tab=tab, ports="all")
            await pilot.pause()
            result = await self.run_action(app, link, "layout.resize", tab=tab, panel="services", width=33)
            self.assertEqual(result["data"]["width"], 33)
            state = (await self.run_action(app, link, "sections.list", tab=tab))["data"]
            self.assertEqual(state["ports"], "all")
            self.assertIn("db", str(app.w("docker-rows").query_one("ServiceRow").content))
            with patch("panel.workspace.FileTree.open_external") as opener:
                from unittest.mock import AsyncMock
                opener.return_value.wait = AsyncMock(return_value=True)
                result = await self.run_action(app, link, "file.open", tab=tab, root="project", path="file")
                opener.assert_not_called()
                final = await self.accept(app, pilot, link, result)
                self.assertEqual(final["status"], "succeeded", final)
                opener.assert_called_once_with(project / "file")
            with patch.object(app.connections, "generate", side_effect=lambda: app.connections.invitation.issue("100.64.0.1", 9999)):
                result = await self.run_action(app, link, "connections.generate")
                final = await self.accept(app, pilot, link, result)
                self.assertEqual(final["status"], "succeeded", final)
                self.assertNotIn(app.connections.invitation.code, str(app.control.results))

    async def test_catalog_and_reviewed_forms(self):
        app = Trama(self.root / "app")
        project = self.root / "sample"
        folder = project / "openspec/changes/example"
        folder.mkdir(parents=True)
        (folder / "proposal.md").write_text("# Example")
        with patch.object(app.mux, "sessions", return_value={"agent"}):
            async with app.run_test(size=(140, 38)) as pilot:
                app.open_project(project)
                link = self.bind(app, project=project)
                tab = app.active_page.id
                result = await self.run_action(app, link, "catalog.filter", tab=tab, filter="changes",
                                               status="working", query="missing")
                self.assertEqual(result["status"], "succeeded", result)
                self.assertEqual(app.listed, [])
                self.assertEqual(app.change_filter, "working")
                result = await self.run_action(app, link, "editor.open", tab=tab,
                                               entry="changes/example", document="proposal.md")
                final = await self.accept(app, pilot, link, result)
                self.assertEqual(final["status"], "succeeded", final)
                self.assertEqual(app.screen.query_one("#markdown-source").text, "# Example")
                await pilot.press("escape")
                result = await self.run_action(app, link, "issue.open", tab=tab)
                final = await self.accept(app, pilot, link, result)
                self.assertEqual(final["status"], "succeeded", final)
                self.assertEqual(app.screen.issue_project, project)
                await pilot.press("escape")
                result = await self.run_action(app, link, "jobs.open", query="sample")
                final = await self.accept(app, pilot, link, result)
                self.assertEqual(final["status"], "succeeded", final)
                self.assertTrue(app.active_page.jobs)
                self.assertEqual(app.w("job-search").value, "sample")

    async def test_complete_inventory(self):
        app = Trama(self.root / "app")
        async with app.run_test():
            self.enterContext(patch.object(app.mux, "sessions", return_value={"agent"}))
            link = self.bind(app, project=self.root)
            previous = {}
            for at_home in (True, False):
                if not at_home:
                    app.open_project(self.root)
                for lang in ("es", "en"):
                    app.prefs.language = lang
                    catalog = await app.control.request(link, dict(version=1, command="actions"))
                    records = {r["id"]: r for r in catalog["data"]}
                    self.assertEqual(len(records), len(catalog["data"]))
                    for view, controls in VIEWS.items():
                        self.assertFalse(controls.keys() - records.keys(), view)
                    self.assertEqual(records["documents.list"]["available"], not at_home)
                    for name in VIEWS["local"]:
                        self.assertFalse(records[name]["available"])
                        self.assertFalse(records[name]["schedulable"])
                        result = await self.run_action(app, link, name)
                        self.assertEqual(result["error"]["code"], "local")
                    if previous:
                        self.assertEqual(records.keys(), previous.keys())
                        for key, row in records.items():
                            self.assertEqual(row["schema"], previous[key]["schema"])
                            self.assertNotEqual(row["description"], previous[key]["description"])
                    previous = records
            self.assertIn("@pull_request", VIEWS["git"]["pr.create"])
            self.assertIn("trail-create", VIEWS["git"]["pr.create"])

    def test_existing_database(self):
        from panel.agents import Store
        from panel.repository import Branch
        store = Store(self.root)
        store.add(self.root)
        branch = Branch("spec/test", self.root, self.root, "changes/idea", ())
        store.save_branch(self.root, branch)
        store.remember("agent", self.root, "edit", branch.key, [])
        store.db.execute("DROP TABLE scheduled_actions")
        store.db.close()
        for _ in range(2):
            store = Store(self.root)
            self.assertEqual(store.projects(), [self.root])
            self.assertEqual(store.active({"agent"})[0].key, branch.key)
            self.assertEqual(store.branches(self.root)[branch.name], branch)
            self.assertFalse(store.db.execute("SELECT * FROM scheduled_actions").fetchall())
            store.db.close()

    def clock(self, app):
        from datetime import datetime, timezone
        from unittest.mock import Mock
        now = datetime(2030, 5, 4, 14, 59, 59, tzinfo=timezone.utc)
        app.control.schedule.clock = Mock(return_value=now)
        return app.control.schedule.clock

    async def schedule(self, app, link, verb="create", **args):
        return await app.control.request(link, dict(version=1, command="schedule."+verb, **args))

    async def test_schedule(self):
        app = Trama(self.root / "app")
        self.clock(app)
        async with app.run_test():
            self.enterContext(patch.object(app.mux, "sessions", return_value={"agent", "second"}))
            link = self.bind(app)
            other = self.bind(app, name="second")
            task = dict(key="test", at="2030-05-04T17:00:00+02:00", action="theme.set", args={"theme": app.prefs.theme})
            for invalid in [dict(at="2030-05-04T17:00"), dict(at="2025-01-01T10:00Z"),
                            dict(at="bad"), dict(key="secret"), dict(action="schedule.create"),
                            dict(args={"theme": "secret"}), dict(args={"token": "private"})]:
                self.assertEqual((await self.schedule(app, link, **{**task, **invalid}))["status"], "failed")
            self.assertFalse((await self.schedule(app, link, "list"))["data"])
            first = (await self.schedule(app, link, **task))["data"]
            self.assertEqual(first["at"], "2030-05-04T15:00:00.000000+00:00")
            self.assertEqual(first, (await self.schedule(app, link, **task))["data"])
            task["at"] = "2030-05-04T19:00Z"
            self.assertEqual((await self.schedule(app, link, **task))["error"]["code"], "conflict")
            for verb in ("show", "cancel"):
                self.assertEqual((await self.schedule(app, other, verb, id=first["id"]))["status"], "failed")
            self.assertFalse((await self.schedule(app, other, "list"))["data"])
            self.assertEqual((await self.schedule(app, link, "cancel", id=first["id"]))["data"]["status"], "cancelled")

    async def test_dispatch_once(self):
        import asyncio
        from datetime import timedelta
        project = self.root / "Lumbre"
        change = project / "openspec/changes/reservar-butacas"
        change.mkdir(parents=True)
        tasks = change / "tasks.md"
        tasks.write_text("- [ ] First")
        app, other = (Trama(self.root / "db") for _ in range(2))
        clock = self.clock(app)
        other.control.schedule.clock = clock
        async with other.run_test(), app.run_test(size=(60, 30)) as pilot:
            self.enterContext(patch.object(app.mux, "sessions", return_value={"agent"}))
            link = self.bind(app, project=project)
            app.open_project(project)
            args = dict(tab=app.active_page.id, entry="changes/reservar-butacas")
            def task(key, action="section.open"):
                return dict(key=key, at="2030-05-04T17:00:00+02:00", action=action,
                            args={**args, "section":"progress"} if action == "section.open" else args)
            async def create(key, action="section.open"):
                return (await self.schedule(app, link, **task(key, action)))["data"]["id"]
            async def show(ref):
                return (await self.schedule(app, link, "show", id=ref))["data"]
            first = await create("progress")
            cancelled = await create("cancel")
            race = await create("race")
            dev = await create("dev", "development.start")
            await self.schedule(app, link, "cancel", id=cancelled)
            tick = app.control.schedule.tick
            await tick()
            self.assertFalse(app.w("right").display)
            clock.return_value += timedelta(seconds=1)
            await other.control.schedule.tick()
            self.assertEqual((await show(first))["status"], "pending")
            with patch.object(app, "set_section", wraps=app.set_section) as visible, \
                    patch.object(app, "launch", return_value="development") as launch:
                await asyncio.gather(self.schedule(app, link, "cancel", id=race), tick(), tick())
                await tick()
                self.assertEqual((await show(first))["status"], "succeeded")
                self.assertEqual((await show(cancelled))["status"], "cancelled")
                self.assertEqual((await show(race))["status"], "cancelled")
                self.assertEqual((await show(dev))["status"], "awaiting_user")
                visible.assert_awaited_once()
                self.assertTrue(app.w("right").display)
                launch.assert_not_awaited()
                await pilot.pause()
                await pilot.click("#allow-once")
                await pilot.pause()
                await tick()
                self.assertEqual((await show(dev))["result"]["session"], "development")
                launch.assert_awaited_once()
            self.assertEqual(tasks.read_text(), "- [ ] First")
            clock.return_value -= timedelta(seconds=1)
            removed = await create("removed")
            app.close_tab(app.page)
            clock.return_value += timedelta(seconds=1)
            await tick()
            self.assertEqual((await show(removed))["status"], "failed")

    async def test_schedule_recovery(self):
        from panel.agents import Store
        app = Trama(self.root / "db")
        self.clock(app)
        async with app.run_test() as pilot:
            self.enterContext(patch.object(app.mux, "sessions", return_value={"agent"}))
            self.enterContext(patch.object(app.mux, "pane_pid", return_value=os.getpid()))
            link = self.bind(app)
            async def create(key):
                result = await self.schedule(app, link, key=key, at="2030-05-04T17:00:00+02:00",
                                             action="theme.set", args={"theme": app.prefs.theme})
                return result["data"]["id"]
            revoked = await create("revoke")
            app.control.channel.revoke("agent")
            link = app.control.renew("agent")
            closed = await create("close")
            interrupted = await create("interrupted")
            orphan = await create("orphan")
            db = app.store.db
            db.execute("UPDATE scheduled_actions SET pid=2147483647, instance='dead' WHERE id IN (?,?)",
                       (interrupted, orphan))
            db.execute("UPDATE scheduled_actions SET state='running' WHERE id=?", (interrupted,))
            other = Trama(self.root / "db")
            async with other.run_test():
                self.assertEqual(db.execute("SELECT state FROM scheduled_actions WHERE id=?", (closed,)).fetchone()[0],
                                 "pending")
        new = Trama(self.root / "db")
        async with new.run_test():
            with patch.object(new.mux, "pane_pid", return_value=os.getpid()), \
                    patch.object(new.mux, "sessions", return_value={"agent"}):
                renewed = new.control.renew("agent")
                await new.control.schedule.tick()
                rows = {r["id"]:r for r in (await self.schedule(new, renewed, "list"))["data"]}
                for ref, reason in [(closed,"closed"), (revoked,"revoked"), (orphan,"interrupted")]:
                    self.assertEqual(rows[ref]["status"], "cancelled")
                    self.assertEqual(rows[ref]["result"]["reason"], reason)
                self.assertEqual(rows[interrupted]["status"], "unknown")

    def test_guides(self):
        import shlex
        from panel.agent_cli import build, guide
        for lang in ("es", "en"):
            with patch.dict(os.environ, TRAMA_AGENT_LANGUAGE=lang):
                manual = json.loads(subprocess.check_output([ROOT / "trama", "agent", "help"]))["data"]["help"]
            self.assertEqual(manual, guide(lang).read_text())
            for expected in ("succeeded", "awaiting_user", "pending", "Ctrl+G", "15:00 UTC", "F10", "unknown"):
                self.assertIn(expected, manual)
            for line in manual.splitlines():
                if line.startswith(("echo ", '"$TRAMA_CLI"')):
                    words = shlex.split(line)
                    build(words[words.index("agent")+1:], json.loads(words[1]) if words[0] == "echo" else None)

    async def test_paths(self):
        from panel.history import Conversation
        app = Trama(self.root / "app")
        directory = self.root / "con espacios"
        custom = directory / ".agents/skills/trama/SKILL.md"
        custom.parent.mkdir(parents=True)
        custom.write_text("custom")
        async with app.run_test():
            with patch.object(app.mux, "run") as run, patch("panel.agents.shutil.which", return_value="/test"):
                for lang, tool in (("en", "codex"), ("es", "pi")):
                    app.prefs.language = lang
                    for phase in ("free", "create", "resume"):
                        if phase == "resume":
                            app.mux.resume(Conversation(tool, "saved", directory, "", 1))
                        else:
                            app.mux.start(directory, phase, "", "goal", tool, lang, images=[directory / "image.png"])
                        args = run.call_args.args
                        env = dict(s.split("=", 1) for s in args if s.startswith("TRAMA_"))
                        env["PATH"] = "/usr/bin:/bin"
                        manual = Path(env["TRAMA_AGENT_GUIDE"]).read_text()
                        command = [env["TRAMA_CLI"], "agent", "help"]
                        self.assertEqual(json.loads(subprocess.check_output(command, cwd=directory, env=env))["data"]["help"], manual)
                        if phase == "create":
                            self.assertIn("openspec-propose", args[args.index(";")-1])
                            self.assertIn("goal", args[args.index(";")-1])
                            if tool == "codex":
                                self.assertIn("--image="+str(directory / "image.png"), args)
                        else:
                            self.assertNotIn("agent help", repr(args))
            self.assertEqual(custom.read_text(), "custom")

    async def test_cli_round_trip(self):
        import asyncio
        from datetime import timedelta
        app = Trama(self.root / "app")
        clock = self.clock(app)
        async with app.run_test(size=(140, 38)) as pilot:
            self.enterContext(patch.object(app.mux, "sessions", return_value={"agent"}))
            for side in ("a", "b"):
                project = self.root / side / "Lumbre"
                folder = project / "openspec/changes/reservar-butacas"
                folder.mkdir(parents=True)
                (folder / "proposal.md").write_text("Proposal")
                (folder / "design.md").write_text(side)
                app.open_project(project)
            link = self.bind(app, project=project)
            env = dict(os.environ, TRAMA_AGENT_LINK=str(link.path))
            async def cli(*args, body=None):
                proc = await asyncio.create_subprocess_exec(ROOT / "trama", "agent", *args, cwd=project, env=env,
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                out, err = await proc.communicate(json.dumps(body).encode())
                self.assertEqual(len(out.splitlines()), 1)
                result = json.loads(out)
                self.assertEqual(proc.returncode, 0, (result, err))
                return result
            context = (await cli("context"))["data"]
            self.assertEqual(context["project"], str(project))
            tab = context["tab"]
            self.assertIn("document.open", [r["id"] for r in (await cli("actions"))["data"]])
            entry = (await cli("run", "documents.list", body=dict(tab=tab)))["data"][0]
            args = dict(tab=tab, entry=entry["entry"])
            app.switch_tab(0)
            await cli("run", "document.open", body=dict(**args, document="design.md", origin=entry["origin"]))
            self.assertEqual(app.project, project)
            self.assertEqual(app.w("body").source, "b")
            app.action_files()
            await cli("run", "section.close", body=dict(tab=tab, section="files"))
            self.assertFalse(app.w("files").display)
            theme = (await cli("run", "theme.list", body={}))["data"]["themes"][0]
            await cli("run", "theme.set", body=dict(theme=theme))
            self.assertEqual(app.prefs.theme, theme)
            await app.set_section("progress", False)
            task = dict(key="progreso-17", at="2030-05-04T17:00:00+02:00", action="section.open",
                        args=dict(**args, section="progress"))
            ref = (await cli("schedule", "create", body=task))["data"]["id"]
            self.assertFalse(app.w("right").display)
            clock.return_value += timedelta(seconds=1)
            await pilot.pause(.65)
            self.assertEqual((await cli("schedule", "show", ref))["data"]["status"], "succeeded")
            self.assertTrue(app.w("right").display)
