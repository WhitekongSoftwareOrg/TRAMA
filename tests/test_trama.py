import asyncio
import os
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import patch

from textual import events

from panel import specs
from panel.agents import Store
from panel.app import Trama
from panel.widgets import Folder, NewSpec
from panel.recent import SessionHistory


def write_change(root, name="exportar"):
    folder = root / "openspec/changes" / name
    folder.mkdir(parents=True)
    (folder / "proposal.md").write_text("# Exportar\n\nArchivo de salida.")
    (folder / "tasks.md").write_text("## 1. Pruebas\n- [x] Leer\n  - [ ] Escribir\n")
    return folder


class ProjectTests(unittest.TestCase):
    def setUp(self):
        dirs = tempfile.TemporaryDirectory()
        self.addCleanup(dirs.cleanup)
        self.root = Path(dirs.name)

    def test_scan(self):
        folder = write_change(self.root)
        (folder / "tasks.md").write_text(
            "## 1. Pasos\n- [x] Uno\n  - [ ] Dos\n* [X] Tres\n```md\n- [ ] Ejemplo\n```\n")
        item, = specs.scan(self.root)
        self.assertEqual(item.done, 2)
        self.assertEqual(len(item.tasks), 3)
        self.assertEqual(item.state(), "En curso")
        (folder / "tasks.md").write_text("- [x] Uno")
        self.assertEqual(specs.scan(self.root)[0].state(), "En revisión")
        archive = folder.parent / "archive"
        archive.mkdir()
        folder.rename(archive / "2026-02-20-exportar")
        self.assertEqual(specs.locate(specs.scan(self.root), item.key).state(), "Hecha")
        nested = self.root / "openspec/specs/user/login"
        nested.mkdir(parents=True)
        (nested / "spec.md").write_text("# Acceso")
        self.assertEqual(specs.scan(self.root)[1].key, "specs/user/login")

    def test_skills(self):
        specs.prepare(self.root)
        self.assertEqual(specs.scan(self.root), [])
        skills = self.root / ".agents/skills"
        for name in ("propose", "apply-change", "archive-change", "update-change"):
            self.assertTrue((skills / f"openspec-{name}/SKILL.md").is_file())
        custom = skills / "openspec-propose/SKILL.md"
        custom.write_text("Personalizado")
        config = self.root / "openspec/config.yaml"
        config.write_text("schema: other")
        specs.prepare(self.root)
        self.assertEqual(custom.read_text(), "Personalizado")
        self.assertEqual(config.read_text(), "schema: other")

    def test_reconnect(self):
        store = Store(self.root)
        self.addCleanup(store.db.close)
        store.add(self.root)
        store.add(self.root)
        self.assertEqual(store.projects(), [self.root])
        store.remember("tx", self.root, "create", "", [])
        write_change(self.root)
        store.associate(store.active({"tx"}), specs.scan(self.root))
        self.assertEqual(store.active({"tx"})[0].key, "changes/exportar")
        self.assertFalse(store.active(set()))

    def test_prompts(self):
        with self.assertRaises(ValueError):
            specs.prompt("create", "", "  \n")
        idea = "Alertas de envío\n- Incluir fecha y hora"
        request = specs.prompt("create", "", idea)
        self.assertIn("$openspec-propose", request)
        self.assertIn("No implementes código", request)
        self.assertIn(idea, request)
        self.assertNotIn("Primero pregúntame", request)
        self.assertIn("$openspec-update-change", specs.prompt("edit", "changes/exportar"))
        text = specs.prompt("develop", "changes/exportar")
        self.assertNotIn("OK", text)
        self.assertNotIn("DETENTE", text)
        for part in ("Empieza ahora", "exportar", "openspec-archive-change", "--strict"):
            self.assertIn(part, text)


class InterfaceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        dirs = tempfile.TemporaryDirectory()
        self.addCleanup(dirs.cleanup)
        self.home = Path(dirs.name)
        self.project = self.home / "Proyecto con ñ"
        self.project.mkdir()
        self.other = self.home / "otro"
        self.other.mkdir()

    def app(self):
        app = Trama(self.home / "db")
        self.addCleanup(app.store.db.close)
        app.start = self.project
        return app

    def catalog_app(self, count, archived=0, current=0):
        for i in range(1, count + 1):
            write_change(self.project, f"cambio-{i:03}")
        for i in range(1, archived + 1):
            write_change(self.project, f"archive/2026-01-01-hecho-{i:03}")
        for i in range(1, current + 1):
            folder = self.project / f"openspec/specs/base-{i:03}"
            folder.mkdir(parents=True)
            (folder / "spec.md").write_text(f"# Base {i}")
        app = self.app()
        self.enterContext(patch.object(app.mux, "sessions", return_value=set()))
        return app

    async def test_catalog_order(self):
        app = self.catalog_app(101, archived=2, current=101)
        active = [f"changes/cambio-{i:03}" for i in range(1, 102)]
        archived = ["archive/2026-01-01-hecho-002", "archive/2026-01-01-hecho-001"]
        current = [f"specs/base-{i:03}" for i in range(1, 102)]
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            for category, expected in (("changes", active + archived), ("base", current),
                                       ("all", active + current + archived)):
                await pilot.click("#" + category)
                self.assertEqual([s.key for s in app.listed], expected)
                self.assertEqual(app.key, expected[0])

    async def test_catalog_page_sizes(self):
        app = self.catalog_app(0)
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            widget = app.w("specs")
            expected = []
            for count in (0, 1, 99, 100, 101, 200, 201):
                with self.subTest(count=count):
                    for i in range(len(expected) + 1, count + 1):
                        name = f"cambio-{i:03}"
                        write_change(self.project, name)
                        expected.append("changes/" + name)
                    app.poll()
                    self.assertEqual(widget.display, bool(count))
                    if not count:
                        self.assertEqual(widget.option_count, 0)
                    found = []
                    for start in range(0, count, 100):
                        app.select(expected[start])
                        keys = [o.id for o in widget.options if o.id.startswith("changes/")]
                        self.assertEqual(len(keys), min(100, count - start))
                        controls = int(start > 0) + int(start + 100 < count)
                        self.assertEqual(widget.option_count, len(keys) + controls)
                        found.extend(keys)
                    self.assertEqual(found, expected)

    async def test_catalog_page_controls(self):
        app = self.catalog_app(101)
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            widget = app.w("specs")

            def visible():
                return "\n".join(widget.render_line(y).text for y in range(widget.size.height))

            for language, previous, following in (("es", "Anterior", "Siguiente"),
                                                   ("en", "Previous", "Next")):
                app.prefs.language = language
                app.select("changes/cambio-099")
                await pilot.pause()
                self.assertIn("cambio-099", visible())
                self.assertNotIn(following, visible())
                await pilot.press("down")
                self.assertEqual(widget.highlighted_option.id, "changes/cambio-100")
                await pilot.press("down")
                self.assertIn(following, visible())
                self.assertEqual(app.key, "changes/cambio-099")
                for mouse in (False, True):
                    if mouse:
                        await pilot.press("end")
                        await pilot.click("#specs", offset=(2, widget.size.height - 1))
                    else:
                        await pilot.press("enter")
                    self.assertEqual(app.key, "changes/cambio-101")
                    self.assertEqual(widget.highlighted, 1)
                    self.assertIn(previous, visible())
                    self.assertNotIn(following, visible())
                    if mouse:
                        await pilot.click("#specs", offset=(2, 0))
                    else:
                        await pilot.press("up", "enter")
                    self.assertEqual(app.key, "changes/cambio-100")
                    self.assertIn("cambio-100", visible())
                    self.assertEqual(widget.highlighted, 99)
                    self.assertIs(app.focused, widget)

    async def test_catalog_page_refresh(self):
        app = self.catalog_app(100, current=101)
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            widget = app.w("specs")
            await pilot.click("#changes")
            await pilot.press("end", "enter")
            await pilot.click("#next")
            document = app.last["markdown"]
            self.assertEqual(document[:2], ("changes/cambio-100", 1))
            write_change(self.project, "cambio-000")
            app.poll()
            self.assertEqual(app.last["markdown"], document)
            self.assertEqual(widget.option_count, 2)
            self.assertEqual(widget.highlighted_option.id, "changes/cambio-100")
            folder = app.current.path
            folder.rename(self.other / folder.name)
            app.poll()
            self.assertEqual(widget.option_count, 100)
            self.assertEqual(app.key, "changes/cambio-000")
            self.assertEqual(widget.highlighted, 0)
            await pilot.click("#all")
            app.select("specs/base-050")
            self.assertEqual(widget.highlighted, 50)
            await pilot.click("#base")
            self.assertEqual(app.key, "specs/base-001")
            self.assertEqual(widget.highlighted, 0)
            self.assertEqual(widget.options[99].id, "specs/base-100")

    async def test_catalog_page_activity(self):
        app = self.catalog_app(102)
        app.store.remember("busy", self.project, "develop", "changes/cambio-101", [])
        app.mux.sessions.return_value = {"busy"}
        with patch.object(app, "update_activity"):
            async with app.run_test(size=(120, 34)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                app.working.add("busy")
                app.poll()
                self.assertFalse(app.spinning_rows)
                await pilot.press("end", "enter")
                widget = app.w("specs")
                self.assertIsNone(app.agent)
                self.assertEqual(widget.highlighted, 1)
                app.animate_work()
                self.assertIn("Anterior", widget.options[0].prompt.plain)
                self.assertIn(app.frames[app.spin_index], widget.options[1].prompt.plain)
                await pilot.press("down")
                app.working.clear()
                app.poll()
                self.assertEqual(widget.highlighted_option.id, "changes/cambio-102")
                self.assertEqual(app.key, "changes/cambio-101")

    async def test_map_height(self):
        app = self.catalog_app(40)
        app.prefs.right = 25
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            viewport = app.w("map-scroll")
            viewport.styles.width = 21
            for count, height, overflow in ((40, 4, 0), (50, 5, 0), (51, 5, 1)):
                for i in range(len(app.listed) + 1, count + 1):
                    write_change(self.project, f"cambio-{i:03}")
                app.poll()
                await pilot.pause()
                self.assertEqual(app.w("map").columns, 10)
                self.assertEqual(viewport.size.height, height)
                self.assertEqual(viewport.max_scroll_y, overflow)
                self.assertEqual(viewport.show_vertical_scrollbar, bool(overflow))

    async def test_map_scrolling(self):
        app = self.catalog_app(51)
        app.prefs.right = 24
        folder = self.project / "openspec/changes/cambio-001"
        (folder / "tasks.md").write_text("- [ ] Leer\n" * 20)
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            await pilot.press("f4")
            viewport = app.w("map-scroll")
            grid = app.w("map")
            self.assertIs(app.focused, viewport)
            self.assertEqual(grid.columns, 10)
            self.assertGreater(app.w("right").max_scroll_y, 0)
            positions = [app.w(id).region.y for id in ("legend", "summary", "tasks")]
            await pilot.press("end")
            await pilot.pause()
            self.assertEqual(viewport.scroll_y, 1)
            await pilot.press("home")
            await pilot.pause()
            self.assertEqual(viewport.scroll_y, 0)
            for _ in range(2):
                grid.post_message(events.MouseScrollDown(grid, 1, 1, 0, 1, 0, False, False, False))
                await pilot.pause()
                self.assertEqual(viewport.scroll_y, 1)
            (folder / "tasks.md").write_text("- [x] Leer\n" * 20)
            app.poll()
            await pilot.pause()
            self.assertEqual(viewport.scroll_y, 1)
            self.assertEqual([app.w(id).region.y for id in ("legend", "summary", "tasks")], positions)
            self.assertEqual(app.key, "changes/cambio-001")
            await pilot.press("shift+tab")
            self.assertIs(app.focused, app.w("right"))
            app.resize_columns("right", 25)
            await pilot.pause()
            self.assertEqual(grid.columns, 11)
            self.assertEqual(viewport.max_scroll_y, 0)
            self.assertFalse(viewport.show_vertical_scrollbar)
            self.assertEqual(viewport.scroll_y, 0)
            self.assertEqual(app.key, "changes/cambio-001")

    async def test_map_page_selection(self):
        app = self.catalog_app(201)
        tasks = self.project / "openspec/changes/cambio-137/tasks.md"
        tasks.write_text("- [x] Leer\n- [ ] Escribir\n- [ ] Revisar")
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            widget = app.w("specs")
            viewport = app.w("map-scroll")
            grid = app.w("map")
            row, col = divmod(136, grid.columns)
            viewport.scroll_to(y=row - 2, animate=False)
            await pilot.pause()
            self.assertGreater(viewport.scroll_y, 0)
            await pilot.click("#map-scroll", offset=(2 * col, 2))
            self.assertEqual(app.key, "changes/cambio-137")
            self.assertEqual(widget.highlighted, 37)  # «Anterior» ocupa la fila 0.
            self.assertEqual(widget.highlighted_option.id, app.key)
            self.assertIn("cambio-137", app.last["summary"].plain)
            self.assertIn("33%", app.last["summary"].plain)
            self.assertEqual(grid.content.plain.splitlines()[row][col * 2], "▣")
            self.assertTrue(any("cambio-137" in widget.render_line(y).text
                                for y in range(widget.size.height)))
            await pilot.press("end", "up", "enter")
            self.assertEqual(app.key, "changes/cambio-200")
            row, col = divmod(199, grid.columns)
            self.assertLessEqual(viewport.scroll_y, row)
            self.assertLess(row, viewport.scroll_y + viewport.size.height)
            self.assertEqual(grid.content.plain.splitlines()[row][col * 2], "▣")
            self.assertEqual(len(grid.keys), 201)
            await pilot.press("end", "enter")
            self.assertEqual(app.key, "changes/cambio-201")
            self.assertEqual(widget.option_count, 2)
            await pilot.press("up", "enter")
            self.assertEqual(app.key, "changes/cambio-200")
            self.assertEqual(widget.highlighted, 100)

    async def test_catalog_tabs_and_sizes(self):
        app = self.catalog_app(201)
        write_change(self.other, "otro")
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            widget = app.w("specs")
            for width, height in ((120, 34), (70, 24)):
                with self.subTest(width=width):
                    await pilot.resize_terminal(width, height)
                    await pilot.press("f2")
                    self.assertTrue(app.w("left").display)
                    await pilot.click("#changes")
                    await pilot.press("end", "enter")
                    self.assertEqual(app.key, "changes/cambio-101")
                    self.assertIs(app.focused, widget)
                    self.assertTrue(app.w("left").display)
                    await pilot.press("end", "up", "enter")
                    await pilot.click("#next")
                    document = app.last["markdown"]
                    self.assertEqual(document[:2], ("changes/cambio-200", 1))
                    await pilot.press("f4")
                    self.assertTrue(app.w("right").display)
                    viewport = app.w("map-scroll")
                    self.assertIs(app.focused, viewport)
                    self.assertGreater(viewport.scroll_y, 0)
                    await pilot.press("f2")
                    self.assertIs(app.focused, widget)
                    app.open_project(self.other)
                    await pilot.pause()
                    self.assertEqual(app.key, "changes/otro")
                    await pilot.press("ctrl+pageup")
                    self.assertEqual(app.category, "changes")
                    self.assertEqual(app.key, "changes/cambio-200")
                    self.assertEqual(app.last["markdown"], document)
                    self.assertEqual(widget.highlighted, 100)
                    self.assertEqual(widget.highlighted_option.id, app.key)
                    self.assertTrue(any("cambio-200" in widget.render_line(y).text
                                        for y in range(widget.size.height)))

    async def test_dashboard(self):
        app = self.app()
        with patch.object(app.mux, "sessions", return_value=set()):
            async with app.run_test(size=(120, 34)) as pilot:
                await pilot.click("#add")
                self.assertIsInstance(app.screen, Folder)
                await pilot.click("#choose")
                self.assertEqual(app.project, self.project)
                self.assertFalse(app.items)
                self.assertFalse((self.project / "openspec").exists())
                self.assertTrue(app.w("welcome").display)
                write_change(self.project)
                write_change(self.project, "nuevo")
                app.poll()
                await pilot.pause()
                await pilot.click("#map", offset=(2, 0))
                self.assertEqual(app.key, "changes/nuevo")
                self.assertIn("50%", app.last["summary"].plain)
                await pilot.click("#next")
                self.assertIn("Tareas", app.last["document"])
                await pilot.resize_terminal(80, 24)
                await pilot.pause()
                for id in ("left", "center", "right"):
                    self.assertTrue(app.w(id).display)
                await pilot.resize_terminal(70, 24)
                await pilot.pause()
                self.assertFalse(app.w("right").display)
                await pilot.press("f4")
                self.assertTrue(app.w("right").display)
                await pilot.press("escape", "f2")
                self.assertTrue(app.w("left").display)
                await pilot.press("f1")
                self.assertIsNone(app.project)
                await pilot.press("enter")
                self.assertEqual(app.project, self.project)

    async def test_permission_launch_and_reconnect(self):
        write_change(self.project)
        app = self.app()
        app.prefs.full_permissions = True
        app.prefs.tool = "opencode"
        active = set()

        def spawn(folder, args, openspec):
            name = "session-" + str(len(active))
            active.add(name)
            return name

        fake = self.home / "opencode"
        fake.write_text('#!/bin/sh\necho "  --auto"\n')
        fake.chmod(0o700)
        with patch.dict(os.environ, PATH=str(self.home) + ":" + os.environ["PATH"]), \
                patch.object(app.mux, "sessions", return_value=active), \
                patch.object(app.mux, "frame", return_value="0 0 0 0 0\n"), \
                patch.object(app.mux, "spawn", side_effect=spawn) as launch, \
                patch.object(app, "ensure_watcher"), patch.object(specs, "prepare", return_value=[]):
            async with app.run_test(size=(128, 36)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                for mode, skill in (("edit", "update-change"), ("develop", "apply-change")):
                    await app.launch(mode)
                    folder, args = launch.call_args.args
                    self.assertEqual(folder, app.branches[app.current.branch].folder)
                    self.assertEqual(args[:-1], [str(fake), "--auto", "--prompt"])
                    self.assertIn(f"openspec-{skill}/SKILL.md", args[-1])
                    self.assertIn("exportar", args[-1])
                    self.assertIn("No implementes código" if mode == "edit" else "Empieza ahora", args[-1])
                    name = app.agent.name
                    await pilot.press("f2")
                app.prefs.full_permissions = False
                app.prefs.tool = "codex"
                await pilot.press("d")
                self.assertEqual(app.agent.name, name)
                self.assertEqual(launch.call_count, 2)

    async def test_spec_editor(self):
        app = self.app()
        with patch.object(app.mux, "start") as start, \
                patch.object(specs, "prepare") as prepare, \
                patch("panel.app.shutil.which", return_value=None):
            async with app.run_test(size=(80, 24)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                await pilot.click("#begin")
                self.assertIsInstance(app.screen, NewSpec)
                self.assertEqual(app.focused.id, "description")
                await pilot.press("space", "enter", "ctrl+s")
                self.assertTrue(app.screen.query_one("#submit").disabled)
                await pilot.press("escape")
                self.assertEqual(len(app.screen_stack), 1)
                prepare.assert_not_called()
                start.assert_not_called()
                await pilot.click("#create")
                await pilot.press("n", "d", "m", "enter", "ñ", "ctrl+enter")
                await pilot.pause()
                start.assert_not_called()
                prepare.assert_not_called()
                self.assertIsInstance(app.screen, NewSpec)
                self.assertEqual(app.focused.text, "ndm\nñ")
                await pilot.click("#cancel")
                self.assertEqual(len(app.screen_stack), 1)

    async def test_mixed_project(self):
        write_change(self.project)
        base = self.project / "openspec/specs/user/login"
        base.mkdir(parents=True)
        (base / "spec.md").write_text("# Acceso")
        app = self.app()
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(base)
            await pilot.pause()
            self.assertEqual(app.project, self.project)
            self.assertEqual([s.key for s in app.listed], ["changes/exportar", "specs/user/login"])
            await pilot.click("#base")
            self.assertEqual(app.current.key, "specs/user/login")
            self.assertIn("Acceso", app.last["markdown"][2])
            await pilot.click("#changes")
            self.assertEqual(app.current.key, "changes/exportar")
            await pilot.click("#all")
            self.assertEqual(len(app.listed), 2)

    async def test_no_checkout(self):
        def git(*args):
            subprocess.run(["git", "-C", self.project, *args], check=True, capture_output=True)

        change = write_change(self.project)
        delta = change / "specs/exportacion"
        delta.mkdir(parents=True)
        (delta / "spec.md").write_text("# Requisitos del cambio")
        base = self.project / "openspec/specs/user/login"
        base.mkdir(parents=True)
        (base / "spec.md").write_text("# Acceso")
        git("init", "-q")
        git("add", "openspec")
        git("-c", "user.name=Test", "-c", "user.email=test@example.com",
            "-c", "commit.gpgsign=false", "commit", "-qm", "OpenSpec")
        target = self.home / "sin checkout"
        git("clone", "--no-checkout", str(self.project), str(target))
        git("-C", str(target), "remote", "remove", "origin")
        app = self.app()
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(target)
            await pilot.pause()
            self.assertEqual(len(app.listed), 2)
            self.assertEqual(app.current.done, 1)
            self.assertEqual(len(app.current.tasks), 2)
            self.assertIn("Archivo de salida", app.last["markdown"][2])
            self.assertTrue(app.w("source").display)
            self.assertFalse(app.w("controls").display)
            self.assertFalse(app.w("create").display)
            with patch.object(app.mux, "start") as start:
                await pilot.press("n", "d", "m")
                start.assert_not_called()
            self.assertEqual([p.name for p in target.iterdir()], [".git"])
            self.assertFalse((target / ".git/index").exists())
            await pilot.click("#base")
            self.assertIn("Acceso", app.last["markdown"][2])
            write_change(target, "local")
            await pilot.click("#all")
            self.assertEqual([s.name for s in app.listed], ["local"])
            self.assertTrue(app.w("create").display)

    @unittest.skipUnless(os.getenv("TRAMA_TEST_TMUX"), "requiere sockets de tmux")
    async def test_tmux(self):
        fake = self.home / "codex"
        fake.write_text("""#!/bin/bash
if [[ "$1" == "--help" ]]; then
    echo "--dangerously-bypass-approvals-and-sandbox"
    exit 0
fi
echo "$PWD" > directorio
echo "$@" > prompt
command -v openspec > cli
if [[ "$*" == *"Empieza ahora"* ]]; then
    echo "Desarrollo iniciado"
    (sleep 1
     echo "- [x] Terminada" > openspec/changes/exportar/tasks.md
     mv openspec/changes/exportar openspec/changes/archive/2026-01-01-exportar
     echo "Archivada") &
else
    mkdir -p openspec/changes/crear-csv
    echo "- [ ] CSV" > openspec/changes/crear-csv/tasks.md
fi
while read -r respuesta; do
    echo "$respuesta" >> respuestas
done
""")
        fake.chmod(0o700)
        write_change(self.project)
        env = patch.dict(os.environ, PATH=str(self.home) + ":" + os.environ["PATH"])
        env.start()
        self.addCleanup(env.stop)
        app = self.app()
        app.prefs.full_permissions = True
        self.addCleanup(app.mux.run, "kill-server", optional=True)
        async with app.run_test(size=(128, 36)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            await pilot.click("#develop")
            await pilot.pause(0.35)
            self.assertIsNotNone(app.agent)
            self.assertEqual(app.focused, app.terminal)
            self.assertIn("Desarrollo iniciado", app.terminal.previous[0])
            self.assertFalse(app.query("#ok"))
            work = app.branches[app.current.branch].folder
            self.assertNotEqual(work, self.project)
            self.assertIn("exportar", (work / "prompt").read_text())
            self.assertIn("--dangerously-bypass-approvals-and-sandbox", (work / "prompt").read_text())
            self.assertIn("$openspec-apply-change", (work / "prompt").read_text())
            self.assertIn("openspec", (work / "cli").read_text())
            self.assertEqual(str(work), (work / "directorio").read_text().strip())
            with patch.object(app.mux, "send") as forward:
                await pilot.press("left_shift", "shift+tab", "right_shift")
                forward.assert_called_once_with(app.agent.name, "BTab", False)
            await pilot.press("left_shift", "n", "d", "m", "semicolon", "ñ", "enter")
            self.assertEqual((work / "respuestas").read_text().strip(), "ndm;ñ")
            self.assertTrue((self.project / "openspec/changes/exportar").is_dir())
            await pilot.press("f1")
            self.assertIsNone(app.project)
            app.open_project(self.other)
            await pilot.press("n")
            self.assertIsInstance(app.screen, NewSpec)
            self.assertEqual(len(app.agents), 1)
            idea = 'Exportar "datos" en CSV\nConservar tildes y el separador ;'
            from PIL import Image
            from panel.attachments import Attachment
            image = self.home / "sample image.png"
            Image.new("RGB",(6,6),"blue").save(image)
            doc = self.home / "requirements.md"
            doc.write_text("Use semicolons in CSV")
            with patch("panel.widgets.read_clipboard", return_value=("", [
                    Attachment(image.name, image), Attachment(doc.name, doc)])):
                await pilot.press("ctrl+v")
            app.focused.insert(idea)
            await pilot.pause()
            await pilot.click("#submit")
            await pilot.pause(0.3)
            self.assertEqual(len(app.agents), 2)
            app.poll()
            self.assertEqual(app.current.title, "crear-csv")
            other_work = app.branches[app.current.branch].folder
            self.assertNotEqual(other_work, work)
            request = (other_work / "prompt").read_text()
            self.assertIn("--dangerously-bypass-approvals-and-sandbox --image=", request)
            self.assertIn("$openspec-propose", request)
            self.assertIn(idea, request)
            self.assertIn("--image=", request)
            self.assertIn("sample image.png", request)
            self.assertIn("requirements.md", request)
            self.assertFalse(any(other_work.rglob("*requirements.md")))
            self.assertIn("No implementes código", request)
            await pilot.press("f10")
        await asyncio.sleep(1.1)
        again = self.app()
        async with again.run_test(size=(94, 30)) as pilot:
            self.assertEqual(len(again.agents), 2)
            await pilot.press("f3")
            self.assertIsInstance(again.screen, SessionHistory)
            await pilot.press("down", "enter")
            await pilot.pause(0.3)
            self.assertEqual(again.project, self.project)
            self.assertEqual(again.current.state(), "Hecha")
            self.assertIn("Archivada", again.terminal.previous[0])
            await pilot.press("f6")
            self.assertEqual(again.view, "full")
            await pilot.press("f2")
            self.assertIsNone(again.agent)
            self.assertEqual(len(again.mux.sessions()), 2)
