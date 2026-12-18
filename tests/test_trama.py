import asyncio
from dataclasses import replace
import os
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import patch

from rich.cells import cell_len

from panel import completion, specs
from panel.agents import Agent, Store
from panel.app import Trama
from panel.widgets import Folder, NewSpec
from panel.recent import SessionHistory


def write_change(root, name="exportar"):
    folder = root / "openspec/changes" / name
    folder.mkdir(parents=True)
    (folder / "proposal.md").write_text("# Exportar\n\nArchivo de salida.")
    (folder / "tasks.md").write_text("## 1. Pruebas\n- [x] Leer\n  - [ ] Escribir\n")
    return folder


def imported_change(root):
    folder = write_change(root)
    (folder / "tasks.md").write_text("- [x] A\n- [x] B\n- [x] C")
    original = """### Requirement: Exportar

El sistema SHALL exportar en CSV.

#### Scenario: Archivo
- **WHEN** se exporta
- **THEN** se obtiene CSV.
"""
    purpose = "## Purpose\n\nPermitir la descarga de informes desde el catálogo.\n\n"
    current = root / "openspec/specs/informes/spec.md"
    current.parent.mkdir(parents=True)
    current.write_text("# Informes\n\n" + purpose + "## Requirements\n\n" + original + "\n"
                       + original.replace("Exportar", "Conservar").replace("Archivo", "Histórico"))
    for capability, delta in (
        ("informes", "## MODIFIED Requirements\n\n" + original.replace("CSV", "JSON")),
        ("datos/lista", purpose + "## ADDED Requirements\n\n" + original),
    ):
        path = folder / "specs" / capability / "spec.md"
        path.parent.mkdir(parents=True)
        path.write_text(delta)
    return folder, current


class ProjectTests(unittest.TestCase):
    def setUp(self):
        dirs = tempfile.TemporaryDirectory()
        self.addCleanup(dirs.cleanup)
        self.root = Path(dirs.name)

    def test_complete_guards(self):
        folder, current = imported_change(self.root)
        prior = current.read_text()
        delta = folder / "specs/informes/spec.md"
        valid = delta.read_text()
        delta.write_text(valid.replace("Exportar", "Ausente"))
        with patch.object(completion, "_merge", wraps=completion._merge) as merge:
            with self.assertRaisesRegex(RuntimeError, "Ausente"):
                completion.complete(self.root, folder.name)
            self.assertEqual(merge.call_count, 1)
            self.assertFalse(merge.call_args.args[0].exists())
        self.assertEqual(current.read_text(), prior)
        self.assertFalse((current.parents[1] / "datos").exists())
        delta.write_text(valid)
        original = completion._merge

        def edit(root, name):
            self.assertNotEqual(root, self.root)
            original(root, name)
            current.write_text(prior + "Edición externa")

        with patch.object(completion, "_merge", side_effect=edit) as merge:
            with self.assertRaisesRegex(ValueError, "cambiaron"):
                completion.complete(self.root, folder.name)
            self.assertFalse(merge.call_args.args[0].exists())
        self.assertEqual(current.read_text(), prior + "Edición externa")
        (folder / "specs").rename(folder / "sin-deltas")
        with self.assertRaisesRegex(ValueError, "Faltan"):
            completion.complete(self.root, folder.name)
        self.assertTrue(folder.exists())

    def test_complete_plan(self):
        path = write_change(self.root) / "tasks.md"
        path.unlink()
        self.assertFalse(specs.scan(self.root)[0].plan_complete)
        for plan, expected in [
            (b"", False), (b"- [x] invalid\xff", False),
            (b"```md\n- [x] example\n```", False),
            (b"- [X] done\n~~~\n- [ ] example\n~~~", True),
            (b"- [x] done\n- [ ] pending", False),
            (b"- [x] done\n" + b" " * 500000 + b"\n- [ ] pending", False),
        ]:
            with self.subTest(plan=plan[:25]):
                path.write_bytes(plan)
                self.assertEqual(specs.scan(self.root)[0].plan_complete, expected)
        with patch.object(Path, "read_text", side_effect=PermissionError):
            self.assertFalse(specs.scan(self.root)[0].plan_complete)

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

    def test_development_milestone(self):
        app = Trama(self.root / "state")
        self.addCleanup(app.store.db.close)
        app.project = self.root
        folder = write_change(self.root)
        def plan(text):
            (folder / "tasks.md").write_text(text)
            app.items = specs.scan(self.root)
            return app.items[0]

        item = plan("- [ ] Una")
        app.agents = [Agent("plan", self.root, "edit", item.key, "")]
        app.working.add("plan")
        self.assertEqual(app.development_state(item), "Pendiente")
        app.agents.append(Agent("run", self.root, "develop", item.key, ""))
        app.working.add("run")
        self.assertEqual(app.development_state(item), "En curso")
        app.working.clear()
        app.completed.add("run")
        self.assertEqual(app.development_state(item), "Pendiente")
        item = plan("- [x] Una\n~~~\n- [x] Ejemplo\n~~~\n- [ ] Dos\n- [ ] Tres")
        self.assertEqual(item.tasks, ((True,"Una"), (False,"Dos"), (False,"Tres")))
        self.assertEqual(app.development_state(item), "En curso")
        self.assertEqual(app.development_state(plan("- [x] Una")), "En revisión")
        self.assertEqual(app.development_state(specs.Spec("archive", "fin", folder)), "Hecha")
        self.assertEqual(plan("").empty_plan, "Sin tareas definidas.")
        source = specs.Snapshot("abc", {folder / "tasks.md": None})
        missing = specs.Spec("changes", "exportar", folder, source=source)
        self.assertIn("no disponibles", missing.empty_plan)
        self.assertEqual(app.development_state(missing), "Pendiente")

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

    async def test_complete_imported_change(self):
        folder, current = imported_change(self.project)
        other = write_change(self.project, "otro")
        untouched = (other / "tasks.md").read_bytes()
        preserved = current.read_text().split("### Requirement: Conservar")[1]

        def check_catalog(app):
            self.assertEqual(app.current.state(), "Hecha")
            self.assertEqual(app.current.done, 3)
            self.assertFalse(app.w("complete").display)
            self.assertEqual([s.name for s in app.items if s.kind == "changes"], ["otro"])
            self.assertEqual([s.name for s in app.items if s.kind == "specs"], ["datos/lista", "informes"])
            self.assertEqual((other / "tasks.md").read_bytes(), untouched)
            self.assertIn("### Requirement: Conservar" + preserved, current.read_text())
            self.assertEqual(current.read_text().count("### Requirement: Exportar"), 1)
            self.assertIn("en JSON", current.read_text())
            self.assertIn("en CSV", (current.parents[1] / "datos/lista/spec.md").read_text())
            self.assertFalse(folder.exists())
            self.assertFalse(app.branches)
            self.assertFalse(app.local_agents)
            self.assertFalse((self.project / ".git").exists())

        app = self.app()
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            self.assertTrue(await pilot.click("#changes"))
            self.assertEqual(app.category, "changes")
            app.select("changes/exportar")
            self.assertEqual(app.current.state(), "En revisión")
            with patch.object(app, "notify") as notify:
                self.assertTrue(await pilot.click("#complete"))
                await app.workers.wait_for_complete()
                self.assertIn("Cambio archivado.", notify.call_args.args[0])
            self.assertEqual(app.category, "changes")
            self.assertEqual([s.key for s in app.listed], ["changes/otro"])
            self.assertEqual(app.current.key, "changes/otro")
            self.assertEqual(len(app.last["map"][0]), 1)
            await pilot.click("#all")
            app.select(next(s.key for s in app.listed if s.kind == "archive"))
            check_catalog(app)
            key = app.current.key
            await pilot.click("#base")
            self.assertEqual([s.name for s in app.listed], ["datos/lista", "informes"])

        again = self.app()
        async with again.run_test(size=(120, 34)):
            again.open_project(self.project)
            again.select(key)
            check_catalog(again)

    async def test_last_change_archived(self):
        folder = write_change(self.project, "filtrar-cambios-por-estado")
        (folder / "tasks.md").write_text("- [x] Filtrar")
        current = self.project / "openspec/specs/catalogo-openspec"
        current.mkdir(parents=True)
        (current / "spec.md").write_text("# Catálogo")
        app = self.app()
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            self.assertTrue(await pilot.click("#changes"))
            self.assertEqual(app.category, "changes")
            self.assertEqual(app.current.state(), "En revisión")
            archived = folder.parent / "archive" / ("2026-12-18-" + folder.name)
            archived.parent.mkdir()
            folder.rename(archived)
            app.poll()
            self.assertEqual(app.category, "changes")
            self.assertIsNone(app.current)
            self.assertEqual(app.listed, [])
            self.assertEqual(app.last["map"][0], [])
            self.assertTrue(app.w("empty-list").display)
            self.assertFalse(app.w("complete").display)
            app.select("archive/" + archived.name)
            self.assertEqual(app.category, "all")
            self.assertEqual(app.current.state(), "Hecha")
            await pilot.click("#base")
            self.assertEqual(app.current.name, "catalogo-openspec")
            await pilot.click("#changes")
            self.assertEqual(app.listed, [])

    async def test_complete_failure(self):
        folder, current = imported_change(self.project)
        app = self.app()
        original = completion._merge

        def fail(root, name):
            if root == self.project:
                (folder / "tasks.md").write_text("- [ ] Revisar")
                raise RuntimeError("Fallo al archivar")
            return original(root, name)

        async with app.run_test(size=(120, 34)):
            app.open_project(self.project)
            app.prefs.language = "en"
            with patch.object(specs, "BIN", self.home / "missing"), patch.object(app, "notify") as notify:
                app.complete_change()
                await app.workers.wait_for_complete()
                notify.assert_called_once()
                self.assertIn("OpenSpec CLI not found", notify.call_args.args[0])
                self.assertEqual(notify.call_args.kwargs["severity"], "error")
                self.assertFalse(app.w("complete").disabled)
            app.prefs.language = "es"
            with patch.object(completion, "_merge", side_effect=fail), patch.object(app, "notify") as notify:
                app.complete_change()
                await app.workers.wait_for_complete()
                notify.assert_called_once()
                self.assertIn("Fallo al archivar", notify.call_args.args[0])
                self.assertEqual(notify.call_args.kwargs["severity"], "error")
                self.assertFalse(app.w("complete").display)
                self.assertEqual(app.current.done, 0)
                self.assertNotIn("JSON", current.read_text())

    async def test_complete_target(self):
        plan = write_change(self.project) / "tasks.md"
        write_change(self.project, "otro")
        plan.write_text("- [x] A")
        app = self.app()
        async with app.run_test(size=(120, 34)):
            archive = self.enterContext(patch("panel.completion._archive"))
            app.open_project(self.project)
            plan.write_text("- [ ] A")
            app.complete_change()
            await app.workers.wait_for_complete()
            archive.assert_not_called()
            self.assertFalse(app.w("complete").display)
            self.assertEqual(app.current.done, 0)
            plan.write_text("- [x] A")
            app.poll()
            app.complete_change()
            app.complete_change()
            app.select("changes/otro")
            await app.workers.wait_for_complete()
            archive.assert_called_once_with(self.project, "exportar")
            self.assertEqual(app.current.name, "otro")

    async def test_complete_button(self):
        plan = write_change(self.project) / "tasks.md"
        app = self.app()
        async with app.run_test(size=(120, 34)):
            app.open_project(self.project)
            button = app.w("complete")
            for language, label in (("es", "Marcar como completada"), ("en", "Mark as completed")):
                app.prefs.language = language
                app.localize()
                self.assertEqual(str(button.label), label)
                for checked in (False, True, False):
                    plan.write_text("- [x] A\n- [x] B\n- [%s] C" % ("x" if checked else " "))
                    app.poll()
                    self.assertEqual(button.display, checked)
                    if checked:
                        item = app.current
                        for kind in ("archive", "draft", "specs"):
                            app.items = app.listed = [replace(item, kind=kind)]
                            app.render_specs(app.items[0])
                            self.assertFalse(button.display)
                            app.poll()
                            self.assertTrue(button.display)
                        with patch.object(specs, "read_only", return_value=True):
                            app.render_specs(item)
                            self.assertFalse(button.display)

    async def test_trail_selection_language_and_narrow_view(self):
        write_change(self.project, "a")
        folder = write_change(self.project, "reservar-butacas")
        (folder / "tasks.md").write_text("- [x] 1.1 Elegir [red]butaca\n- [ ] 1.2 Confirmar reserva")
        current = self.project / "openspec/specs/ventas"
        current.mkdir(parents=True)
        (current / "spec.md").write_text("# Ventas")
        app = self.app()
        with patch.object(app.mux, "sessions", return_value=set()), \
                patch("panel.repository.identity", return_value=("A","a@test")):
            async with app.run_test(size=(120,34)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                await pilot.click("#map", offset=(2,0))
                self.assertEqual(app.current.title, "reservar-butacas")
                self.assertEqual(str(app.w("trail-heading").content), "Sigue la trama")
                self.assertIn("✓ Especificación creada\n│ reservar-butacas", app.last["trail-start"].plain)
                ids = ["legend", "trail-heading", "trail-start", "trail-tasks", "trail-push",
                       "trail-pr", "trail-base", "progress-head", "summary", "tasks"]
                positions = [app.w(i).region.y for i in ids]
                self.assertEqual(positions, sorted(set(positions)))
                self.assertIn("50%", app.last["summary"].plain)
                app.w("specs").focus()
                await pilot.press("up", "enter")
                self.assertIn("│ a", app.last["trail-start"].plain)
                app.select("specs/ventas")
                self.assertFalse(app.w("trail").display)
                app.select("changes/reservar-butacas")
                app.prefs.language = "en"
                app.localize()
                await pilot.resize_terminal(70,24)
                await pilot.press("f4")
                self.assertTrue(app.w("right").display)
                self.assertEqual(str(app.w("trail-heading").content), "Follow the trama")
                self.assertIn("Development · In progress", app.last["trail-start"].plain)
                self.assertIn("No branch yet", app.last["trail-push"].plain)
                self.assertIn("1.1 Elegir [red]butaca", str(app.query_one(".task-point").content))
                self.assertEqual(app.w("right").max_scroll_x, 0)
                self.assertGreater(app.w("right").max_scroll_y, 0)
                app.w("right").scroll_end(animate=False)
                await pilot.pause()
                self.assertTrue(app.w("right").region.overlaps(app.w("tasks").region))
                archive = folder.parent / "archive"
                archive.mkdir()
                folder.rename(archive / "2026-01-01-reservar-butacas")
                app.poll()
                self.assertIn("Development · Done", app.last["trail-start"].plain)
                for item in (None, specs.Spec("draft","d",folder)):
                    app.render_trail(item)
                    self.assertFalse(app.w("trail").display)

    async def test_task_jump_follows_row_after_resize_and_insert(self):
        folder = write_change(self.project)
        plan = folder / "tasks.md"
        long = "1.1 Literal [red] " + "butaca " * 22 + "fin"
        body = f"- [x] {long}\n- [ ] Igual\n- [ ] Igual\n" + "- [ ] Otra\n" * 10
        plan.write_text(body)
        app = self.app()
        app.store.remember("dev", self.project, "develop", "changes/exportar", [])
        with patch.object(app.mux, "sessions", return_value={"dev"}), \
                patch.object(app.mux, "frame", return_value="0 0 0 0 0\n"), \
                patch("panel.repository.identity", return_value=("A","a@test")):
            async with app.run_test(size=(125,38)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                await pilot.click("#next")
                context = app.key, app.doc, app.w("body").source
                await pilot.resize_terminal(95,32)
                await pilot.pause()
                points, rows = list(app.query(".task-point")), list(app.query(".task-detail"))
                self.assertEqual(len(points), 13)
                self.assertEqual(points[0].region.height, 1)
                self.assertGreater(rows[0].region.height, 1)
                self.assertEqual(str(rows[0].content), "✓ " + long)
                await pilot.click(points[2])
                self.assertIs(app.focused, rows[2])
                self.assertTrue(app.w("right").region.contains_region(rows[2].region))
                self.assertEqual((app.key, app.doc, app.w("body").source), context)
                self.assertEqual(plan.read_text(), body)
                app.connect(app.agents[0])
                plan.write_text("- [ ] Nueva\n" + body)
                app.poll()
                await pilot.pause()
                updated = list(app.query(".task-point"))
                self.assertEqual(len(updated), 14)
                updated[3].focus()
                await pilot.press("enter")
                target = list(app.query(".task-detail"))[3]
                self.assertIs(app.focused, target)
                self.assertTrue(app.w("right").region.contains_region(target.region))
                y = app.w("right").scroll_y
                app.poll()
                await pilot.pause()
                self.assertEqual(app.w("right").scroll_y, y)
                self.assertIs(app.focused, target)
                self.assertEqual(app.agent.name, "dev")
                self.assertEqual(app.terminal.name_id, "dev")
                self.assertEqual(plan.read_text(), "- [ ] Nueva\n" + body)

    async def test_late_activity_tick_after_progress_unmount(self):
        write_change(self.project)
        app = self.app()
        with patch("panel.repository.identity", return_value=("A","a@test")):
            async with app.run_test() as pilot:
                app.open_project(self.project)
                await pilot.press("f4")
                app.working.add("running")
            app.animate_work()

    def footer_app(self):
        write_change(self.project)
        app = self.app()
        app.store.remember("tx", self.project, "develop", "changes/exportar", [])
        self.enterContext(patch.object(app.mux, "sessions", return_value={"tx"}))
        self.enterContext(patch.object(app.mux, "frame", return_value="0 0 0 0 0\n"))
        return app

    async def test_footer_labels(self):
        app = self.footer_app()
        async with app.run_test(size=(120, 34)) as pilot:
            await pilot.pause()
            buttons = list(app.query("#footer Button"))
            self.assertEqual([b.id for b in buttons if b.display], ["show-history"])
            self.assertEqual(app.w("show-history").label.plain, "↩ F3 Sesiones")
            self.assertIn("A Carpeta  C Clonar  S Recientes", app.w("keys").render_line(0).text)
            self.assertIn("github.com/bas3line/ascii", app.w("credit").render_line(0).text)

            app.open_project(self.project, app.agents[0])
            await pilot.pause()
            self.assertEqual([b.id for b in buttons if b.display],
                             ["show-specs", "show-history", "progress", "show-files", "show-services"])
            self.assertEqual([b.label.plain for b in buttons], [
                "≡ F2 Leer especificación", "↩ F3 Sesiones", "◔ F4 Progreso", "◫ F7 Archivos", "↔ F12 Servicios"])
            icons = {b.label.plain[0] for b in buttons}
            self.assertEqual(len(icons), 5)
            self.assertTrue(all(cell_len(icon) == 1 for icon in icons))
            for b in buttons:
                self.assertTrue(b.label.get_style_at_offset(2).bold)
                self.assertFalse(b.label.get_style_at_offset(-1).bold)

            await pilot.press("f2")
            self.assertEqual(buttons[0].label.plain, "≡ F2 Especificaciones")
            app.save_settings(replace(app.prefs, language="en"))
            app.layout_panels()
            await pilot.pause()
            self.assertEqual([b.label.plain for b in buttons], [
                "≡ F2 Specifications", "↩ F3 Sessions", "◔ F4 Progress", "◫ F7 Files", "↔ F12 Services"])

    async def test_footer_resize(self):
        app = self.footer_app()
        shortcuts = ["≡ F2", "↩ F3", "◔ F4", "◫ F7", "↔ F12"]
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project, app.agents[0])
            for language, hint, names in [
                ("es", "F6 Ampliar", ["Leer especificación", "Sesiones", "Progreso", "Archivos", "Servicios"]),
                ("en", "F6 Expand", ["Read specification", "Sessions", "Progress", "Files", "Services"]),
            ]:
                app.save_settings(replace(app.prefs, language=language))
                for width in (120, 80, 60, 120):
                    with self.subTest(language=language, width=width):
                        await pilot.resize_terminal(width, 34)
                        await pilot.pause()
                        footer = app.w("footer")
                        self.assertEqual(footer.region.height, 1)
                        buttons = [b for b in footer.query("Button") if b.display]
                        end = 0
                        for button, shortcut, name in zip(buttons, shortcuts, names, strict=True):
                            self.assertEqual(button.region.y, footer.region.y)
                            self.assertEqual(button.region.height, 1)
                            self.assertGreater(button.region.x, end)
                            end = button.region.right
                            rendered = button.render_line(0).text.strip()
                            self.assertEqual(rendered, button.label.plain)
                            self.assertTrue(rendered == shortcut or rendered.startswith(shortcut + " "))
                            if width == 120:
                                self.assertEqual(rendered, f"{shortcut} {name}")
                        keys = app.w("keys")
                        self.assertGreater(keys.region.x, end)
                        self.assertLessEqual(keys.region.right, width)
                        self.assertEqual(keys.render_line(0).text.strip(), hint)

    async def test_footer_selection(self):
        app = self.footer_app()
        self.enterContext(patch("panel.services.listening_ports", return_value=[]))
        self.enterContext(patch("panel.services.containers", return_value=[]))
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project, app.agents[0])
            await pilot.pause()
            for key, visible in [("f7", "files"), ("f12", "services"), ("f12", "files"), ("f7", None)]:
                await pilot.press(key)
                for panel in ("files", "services"):
                    button = app.w("show-" + panel)
                    self.assertEqual(app.w(panel).display, panel == visible)
                    self.assertEqual(button.has_class("selected"), panel == visible)
                    self.assertEqual(bool(button.styles.text_style.underline), panel == visible)
                if visible:
                    selected = app.w("show-" + visible)
                    selected.focus()
                    await pilot.pause()
                    self.assertTrue(selected.styles.text_style.underline)
                    self.assertEqual(selected.styles.background.hex, app.tones["soft"])
                    app.w("progress").focus()
                    await pilot.hover("#show-history")
                    await pilot.pause()
                    for button in (app.w("progress"), app.w("show-history")):
                        self.assertEqual(button.styles.background.hex, app.tones["soft"])
                        self.assertEqual(button.styles.color.hex, app.tones["accent"])
                        self.assertFalse(button.styles.text_style.underline)
                    self.assertEqual(selected.styles.background.hex, app.tones["glow"])
                    self.assertTrue(selected.styles.text_style.underline)

    async def test_footer_clicks(self):
        app = self.footer_app()
        actions = [
            ("show-specs", "f2", "specs"), ("show-history", "f3", "agents"),
            ("progress", "f4", "progress"), ("show-files", "f7", "files"),
            ("show-services", "f12", "services"),
        ]
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project, app.agents[0])
            await pilot.pause()
            calls = []
            for _, _, action in actions:
                self.enterContext(patch.object(app, "action_" + action,
                                               side_effect=lambda action=action: calls.append(action)))
            for id, key, action in actions:
                calls.clear()
                await pilot.press(key)
                self.assertEqual(calls, [action])

            for width, parts in [(120, ("icon", "key", "name")), (60, ("icon",))]:
                await pilot.resize_terminal(width, 34)
                await pilot.pause()
                for index, part in enumerate(parts):
                    for id, key, action in actions:
                        with self.subTest(width=width, part=part, key=key):
                            app.terminal.focus()
                            await pilot.pause()
                            line = app.w(id).render_line(0).text
                            tokens = line.split(maxsplit=2)
                            self.assertEqual(len(tokens), 3 if width == 120 else 2)
                            token = tokens[index]
                            calls.clear()
                            self.assertTrue(await pilot.click("#" + id, offset=(line.index(token), 0)))
                            self.assertEqual(calls, [action])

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
