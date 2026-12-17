import asyncio
import os
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import patch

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

    async def test_homonymous_specs_have_distinct_rows(self):
        base = self.project / "openspec/specs/plano-de-sala"
        base.mkdir(parents=True)
        (base / "spec.md").write_text("# Sala")
        archive = write_change(self.project, "archive/2026-01-01-plano-de-sala")
        (archive / "tasks.md").write_text("- [x] Lista\n" * 5)
        app = self.app()
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            table = app.w("specs")
            self.assertEqual([o.id for o in table.options],
                             ["specs/plano-de-sala", "archive/2026-01-01-plano-de-sala"])
            lines = [table.render_line(y) for y in range(table.virtual_size.height)]
            titles = [line for line in lines if "plano-de-sala" in line.text]
            self.assertEqual(len(titles), 2)
            for line in titles:
                self.assertTrue(any(seg.style.bold for seg in line if "plano-de-sala" in seg.text))
            first, second = "\n".join(line.text for line in lines).split("─" * table.scrollable_content_region.width)
            self.assertIn("Vigente", first)
            self.assertNotIn("5/5", first)
            self.assertIn("Hecha", second)
            self.assertIn("5/5", second)

    async def test_spec_table_width_and_progress(self):
        for suffix, done in (("entrada", 3), ("salida", 5)):
            folder = write_change(self.project, "gestionar-reservas-" + suffix)
            (folder / "tasks.md").write_text("- [x] Lista\n" * done + "- [ ] Pendiente\n" * (5 - done))
        base = self.project / "openspec/specs/plano-de-sala"
        base.mkdir(parents=True)
        (base / "spec.md").write_text("# Sala")
        app = self.app()
        async with app.run_test(size=(170, 42)) as pilot:
            app.open_project(self.project)
            table, header = app.w("specs"), app.w("spec-header")
            for size in (28, 22, 78, 79):
                app.resize_columns("left", size)
                await pilot.pause()
                width = table.scrollable_content_region.width
                self.assertEqual(width, size - 3)
                lines = [table.render_line(y).text for y in range(table.virtual_size.height)]
                rows = "\n".join(lines).split("─" * width)
                self.assertEqual(len(rows), 3)
                self.assertEqual(header.display, width >= 76)
                for row, suffix in zip(rows, ("entrada", "salida")):
                    self.assertIn(suffix, row)
                if width < 76:
                    for row, count in zip(rows, ("3/5", "5/5")):
                        self.assertIn("gestionar-reservas-", "".join(row.split()))
                        status = next(line for line in row.splitlines() if "En " in line)
                        self.assertTrue(status.endswith(count))
                        self.assertLess(row.index(status), row.index("⑂"))
                    continue
                labels = header.render_line(0).text
                name, state, tasks, git = [labels.index(label) for label in
                                           ("Especificación", "Estado", "Tareas", "Git")]
                for row, bar in zip(rows, ("▰▰▰▱▱ 3/5", "▰▰▰▰▰ 5/5", "")):
                    line = row.strip("\n").splitlines()[0]
                    self.assertTrue(line[name].isalpha())
                    self.assertEqual(line.index("▪"), state)
                    self.assertEqual(line[tasks:git].rstrip(), bar)
                    self.assertEqual(line.index("⑂"), git)
                self.assertIn("En revisión", rows[1])

    async def test_spec_labels_and_empty_filter(self):
        folder = write_change(self.project, "diseñar-会場-entrada")
        (folder / "tasks.md").write_text("- [x] Lista\n" * 100)
        app = self.app()
        async with app.run_test(size=(170, 42)) as pilot:
            app.open_project(self.project)
            table, header = app.w("specs"), app.w("spec-header")
            for language, labels, state, branch, empty in (
                ("es", "Especificación Estado Tareas Git", "En revisión", "Sin rama propia", "Sin especificaciones vigentes."),
                ("en", "Specification Status Tasks Git", "In review", "No branch yet", "No current specifications."),
            ):
                app.prefs.language = language
                app.localize()
                await pilot.click("#all")
                for size in (22, 28, 79):
                    app.resize_columns("left", size)
                    await pilot.pause()
                    self.assertFalse(table.show_horizontal_scrollbar)
                    self.assertEqual(table.max_scroll_x, 0)
                    lines = [table.render_line(y).text for y in range(table.virtual_size.height)]
                    for field in ("会場", "entrada", state, "100/100", branch):
                        self.assertIn(field, "\n".join(lines))
                    if size == 22:
                        self.assertEqual(next(line.strip() for line in lines if "100/100" in line), "100/100")
                self.assertEqual(" ".join(header.render_line(0).text.split()), labels)
                await pilot.click("#base")
                self.assertFalse(header.display)
                self.assertFalse(table.display)
                self.assertEqual(table.option_count, 0)
                self.assertTrue(app.w("empty-list").is_on_screen)
                self.assertEqual(str(app.w("empty-list").content), empty)

    async def test_spec_cursor_hover_and_open_document(self):
        for name in ("alfa", "beta", "gamma"):
            (write_change(self.project, name) / "proposal.md").write_text("# " + name)
        app = self.app()
        async with app.run_test(size=(140, 38)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            table = app.w("specs")
            self.assertTrue(table.render_line(0).text.startswith("▌›"))
            await pilot.press("down")
            third = next(y for y in range(table.virtual_size.height) if "gamma" in table.render_line(y).text)
            await pilot.hover("#specs", offset=(3, third))
            self.assertEqual(app.current.title, "alfa")
            self.assertEqual(app.last["markdown"][2], "# alfa")
            self.assertEqual(table.highlighted_option.id, "changes/beta")
            lines = [table.render_line(y) for y in range(table.virtual_size.height)]
            self.assertTrue(lines[0].text.startswith("▌ "))
            second = next(y for y, line in enumerate(lines) if "beta" in line.text)
            self.assertTrue(lines[second].text.startswith("› "))
            self.assertTrue(lines[third].text.startswith("  "))
            backgrounds = [next(iter(line)).style.bgcolor for line in lines]
            self.assertEqual(len({backgrounds[0], backgrounds[second], backgrounds[third]}), 3)
            self.assertEqual(set(backgrounds[second:third-1]), {backgrounds[second]})
            await pilot.press("enter")
            self.assertEqual(app.last["markdown"][2], "# beta")
            self.assertTrue(table.render_line(second).text.startswith("▌›"))

    async def test_spec_row_clicks_map_and_filter_stops(self):
        write_change(self.project, "alfa")
        write_change(self.project, "beta-con-titulo-largo")
        for name in ("uno", "dos"):
            base = self.project / "openspec/specs" / name
            base.mkdir(parents=True)
            (base / "spec.md").write_text("# " + name)
        app = self.app()
        async with app.run_test(size=(170, 44)) as pilot:
            app.open_project(self.project)
            table = app.w("specs")
            for size in (22, 28, 79):
                app.resize_columns("left", size)
                await pilot.pause()
                lines = [table.render_line(y).text for y in range(table.virtual_size.height)]
                title = next(y for y, line in enumerate(lines) if "beta" in line)
                detail = next(y for y in range(title, len(lines)) if "⑂" in lines[y])
                for target, offset in (("#specs", (2, title)), ("#specs", (lines[detail].index("⑂"), detail)),
                                       ("#map", (2, 0))):
                    await pilot.click("#map", offset=(0, 0))
                    self.assertEqual(app.key, "changes/alfa")
                    await pilot.click(target, offset=offset)
                    self.assertEqual(app.key, "changes/beta-con-titulo-largo")
                await pilot.click("#specs", offset=(2, title - 1))
                if size == 79:
                    await pilot.click("#spec-header")
                self.assertEqual(app.key, "changes/beta-con-titulo-largo")
            for category, count in (("changes", 2), ("base", 2), ("all", 4)):
                await pilot.click("#" + category)
                self.assertEqual(table.option_count, count)
                self.assertEqual(len(app.last["map"][0]), count)
                for entry in app.listed:
                    self.assertEqual(table.highlighted_option.id, entry.key)
                    await pilot.press("down")
                await pilot.press("up")
                self.assertEqual(table.highlighted_option.id, app.listed[-1].key)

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
