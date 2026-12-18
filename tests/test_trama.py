import asyncio
from dataclasses import replace
import os
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import patch

from rich.cells import cell_len
from textual import events

from panel import completion, repository as git, specs
from panel.repository import Branch
from panel.agents import Agent, Store
from panel.app import Trama
from panel.attachments import Attachment
from panel.conflicts import Comparison
from panel.preferences import Preferences, TOOLS
from panel.pulls import Forge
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

    def test_delete_target(self):
        folder, current = imported_change(self.root)
        change, base = specs.scan(self.root)
        self.assertEqual(change.deletion_target(self.root), folder)
        self.assertEqual(base.deletion_target(self.root), current)
        for item in (replace(change, kind="archive"), replace(change, kind="draft"),
                     replace(change, source=specs.Snapshot("HEAD", {})),
                     replace(change, name="archive", path=folder.parent / "archive"),
                     replace(change, name="../changes/exportar")):
            self.assertIsNone(item.deletion_target(self.root))
        current.chmod(0o444)
        self.assertIsNone(base.deletion_target(self.root))
        (folder / ".linked").symlink_to(current)
        self.assertIsNone(change.deletion_target(self.root))
        current.unlink()
        current.symlink_to(folder / "tasks.md")
        self.assertIsNone(base.deletion_target(self.root))

    def test_delete_stale(self):
        folder, current = imported_change(self.root)
        change, base = specs.scan(self.root)
        delta = folder / "specs/informes/spec.md"
        for alter in (lambda: delta.write_text("changed"),
                      lambda: (folder / ".new").touch(),
                      lambda: delta.chmod(0o444)):
            request = specs.Deletion.prepare(change, self.root)
            alter()
            with self.assertRaises(specs.DocumentConflict), request.verified_parent():
                self.fail("stale confirmation")
            self.assertTrue((folder / "proposal.md").exists())
        request = specs.Deletion.prepare(base, self.root)
        original = current.rename(current.with_suffix(".old"))
        current.write_bytes(original.read_bytes())
        with self.assertRaises(specs.DocumentConflict), request.verified_parent():
            self.fail("replaced file")
        request = specs.Deletion.prepare(base, self.root)
        moved = current.parent.rename(current.parent.with_name("moved"))
        current.parent.symlink_to(moved)
        with self.assertRaises(specs.DocumentConflict), request.verified_parent():
            self.fail("replaced directory")
        self.assertTrue(current.is_file())

    def test_delete_scope(self):
        folder, current = imported_change(self.root)
        other, copy = imported_change(self.root / "other")
        archived = write_change(self.root, "archive/exportar")
        child = current.parent / "pagos/spec.md"
        child.parent.mkdir()
        note = current.parent / "notas.md"
        child.write_text("child")
        note.write_text("note")
        base = specs.locate(specs.scan(self.root), "specs/informes")
        specs.Deletion.prepare(base, self.root).delete()
        self.assertFalse(current.exists())
        self.assertEqual(child.read_text(), "child")
        self.assertEqual(note.read_text(), "note")
        self.assertTrue((folder / "specs/informes/spec.md").exists())
        current.write_text("restored")
        (folder / ".openspec.yaml").touch()
        (folder / "untracked").touch()
        (folder / "tasks.md").write_text("- [x] A\n- [ ] B\n- [ ] C")
        specs.Deletion.prepare(specs.scan(self.root)[0], self.root).delete()
        self.assertFalse(folder.exists())
        self.assertEqual(current.read_text(), "restored")
        for path in (other / "proposal.md", copy, archived / "tasks.md"):
            self.assertTrue(path.is_file())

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

    def test_editable_documents(self):
        active = write_change(self.root)
        current = self.root / "openspec/specs/user/login"
        current.mkdir(parents=True)
        (current / "spec.md").write_text("# Acceso")
        archived = write_change(self.root, "archive/2026-02-20-anterior")
        (active.parent / "empty").mkdir()
        items = {s.name: s for s in specs.scan(self.root)}
        change = items["exportar"]
        self.assertTrue(change.editable(self.root, active / "proposal.md"))
        self.assertTrue(items["user/login"].editable(self.root, current / "spec.md"))
        self.assertFalse(change.editable(self.root, current / "spec.md"))
        self.assertFalse(items["empty"].editable(self.root, None))
        self.assertFalse(items["empty"].editable(self.root, active / "proposal.md"))
        self.assertFalse(items[archived.name].editable(self.root, archived / "proposal.md"))
        (active / "tasks.md").chmod(0o444)
        self.assertFalse(change.editable(self.root, active / "tasks.md"))

    def test_complete_markdown_source(self):
        path = write_change(self.root) / "proposal.md"
        item, = specs.scan(self.root)
        path.write_text("")
        empty = specs.MarkdownFile.load(item, self.root, path)
        self.assertEqual(empty.source, "")
        self.assertEqual((empty.key, empty.root, empty.path), (item.key, self.root, path))
        path.write_bytes(b"\xff")
        with self.assertRaises(UnicodeDecodeError):
            specs.MarkdownFile.load(item, self.root, path)
        path.write_text("a" * 500_001 + "\nÚltima línea")
        self.assertTrue(specs.MarkdownFile.load(item, self.root, path).source.endswith("Última línea"))
        path.unlink()
        with self.assertRaises(OSError):
            specs.MarkdownFile.load(item, self.root, path)

    def test_save_full_markdown_in_selected_copy(self):
        original = write_change(self.root) / "proposal.md"
        branch = self.root / "worktree"
        path = write_change(branch) / "proposal.md"
        item, = specs.scan(branch)
        for newline in (b"\r\n", b"\n"):
            source = newline.join([b"# Reservas", b"", b"    literal" * 51_000, b"fin"])
            original.write_bytes(source)
            path.write_bytes(source)
            path.chmod(0o640)
            document = specs.MarkdownFile.load(item, branch, path)
            document.save(item, branch, document.text.replace("Reservas", "Butacas"))
            self.assertEqual(path.read_bytes(), source.replace(b"Reservas", b"Butacas"))
            self.assertEqual(path.stat().st_mode & 0o777, 0o640)
            self.assertEqual(original.read_bytes(), source)
        path.write_bytes(b"# Reservas\r\nuno\ndos\r\n")
        document = specs.MarkdownFile.load(item, branch, path)
        document.save(item, branch, "# Butacas\nuno\ndos\n")
        self.assertEqual(path.read_bytes(), b"# Butacas\r\nuno\ndos\r\n")

    def test_markdown_save_guards(self):
        folder = write_change(self.root)
        path = folder / "proposal.md"
        item, = specs.scan(self.root)
        document = specs.MarkdownFile.load(item, self.root, path)
        files = set(folder.iterdir())
        for operation in ("fchmod", "replace"):
            with patch("panel.specs.os." + operation, side_effect=OSError("full")), self.assertRaises(OSError):
                document.save(item, self.root, "borrador")
            self.assertEqual(set(folder.iterdir()), files)
            self.assertEqual(path.read_text(), document.source)
        with self.assertRaises(specs.DocumentConflict):
            document.save(item, self.root / "otra", "borrador")
        path.chmod(0o444)
        with self.assertRaises(PermissionError):
            document.save(item, self.root, "borrador")
        path.chmod(0o644)
        path.write_text("agente")
        with self.assertRaises(specs.DocumentConflict):
            document.save(item, self.root, "borrador")
        self.assertEqual(path.read_text(), "agente")
        self.assertEqual(set(folder.iterdir()), files)
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            document.save(item, self.root, "borrador")
        self.assertFalse(path.exists())
        outside = self.root / "outside.md"
        outside.write_text("externo")
        path.symlink_to(outside)
        with self.assertRaises(PermissionError):
            document.save(item, self.root, "borrador")
        self.assertTrue(path.is_symlink())
        self.assertEqual(outside.read_text(), "externo")
        self.assertEqual(set(folder.iterdir()), files)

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
    def test_search_priority(self):
        for name in ("cobros", "pago-movil", "pedidos", "validar-pago"):
            folder = write_change(self.root, name)
            if name != "validar-pago":
                (folder / "proposal.md").write_text("Pago")
            if name in ("cobros", "pago-movil"):
                (folder / "design.md").write_text("pago pago")
        items = specs.scan(self.root)
        with patch.object(specs.Spec, "documents", side_effect=AssertionError):
            self.assertEqual(specs.search(items, "   "), items)
        self.assertEqual([s.title for s in specs.search(items, "  PAGO  ")],
                         ["pago-movil", "validar-pago", "cobros", "pedidos"])

    def test_search_documents(self):
        for path in ("specs/ventas/pagos/spec.md", "changes/uno/proposal.md",
                     "changes/dos/design.md", "changes/tres/tasks.md",
                     "changes/archive/2026-03-01-cuatro/specs/a/b/spec.md"):
            file = self.root / "openspec" / path
            file.parent.mkdir(parents=True)
            file.write_text("Reserva previa")
        write_change(self.root, "envios")
        items = specs.scan(self.root) + [specs.Spec("draft", "borrador", self.root)]
        self.assertEqual([s.title for s in specs.search(items, "reserva previa")],
                         ["dos", "tres", "uno", "cuatro", "ventas/pagos"])
        self.assertEqual(specs.search(items, "borrador"), [items[-1]])
        self.assertEqual([s.title for s in specs.search(items, "  PAGO  ")], ["ventas/pagos"])
        self.assertEqual([s.title for s in specs.search(items, "[ ]")], ["envios"])
        for query in ("reserva  previa", "resérva", "2026-03-01"):
            self.assertEqual(specs.search(items, query), [])

    def test_search_refresh(self):
        folder = write_change(self.root)
        cache = {}
        with patch.object(specs, "read", wraps=specs.read) as read:
            items = specs.scan(self.root, include_tasks=False)
            self.assertEqual(specs.search(items, "salida", cache), items)
            self.assertEqual(specs.search(specs.scan(self.root, include_tasks=False), "archivo", cache), items)
            read.assert_called_once_with(folder / "proposal.md")
            (folder / "proposal.md").write_text("Nuevo contrato")
            self.assertFalse(specs.search(items, "salida", cache))
            self.assertEqual(specs.search(items, "contrato", cache), items)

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

    async def test_delete_cancel(self):
        folder, current = imported_change(self.project)
        (folder / "design.md").write_text("Diseño")
        app = self.app()
        async with app.run_test(size=(120, 38)) as pilot:
            app.open_project(self.project)
            app.select("changes/exportar")
            await pilot.pause()
            await pilot.click("#next")
            app.w("specs").focus()
            await pilot.press("down")
            self.assertNotEqual(app.w("specs").highlighted_option.id, app.key)
            self.assertTrue(await pilot.click("#delete-spec"))
            self.assertEqual(app.focused.id, "cancel")
            message = str(app.screen.query_one("#delete-message").content)
            self.assertIn(str(folder), message)
            self.assertIn("sin seguimiento", message)
            await pilot.click("#cancel")
            self.assertEqual(app.w("body").source, "Diseño")
            self.assertTrue(folder.exists())
            app.prefs.language = "en"
            app.localize()
            await pilot.click("#base")
            app.w("delete-spec").focus()
            await pilot.press("enter")
            self.assertEqual(str(app.focused.label), "Cancel")
            message = str(app.screen.query_one("#delete-message").content)
            self.assertIn(str(current), message)
            self.assertIn("Only this spec.md", message)
            await pilot.press("escape")
            self.assertEqual(app.current.name, "informes")
            self.assertEqual(app.w("body").source, current.read_text())

    async def test_delete_blockers(self):
        folder = write_change(self.project)
        app = self.app()
        async with app.run_test(size=(120, 38)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            item = app.current
            await pilot.click("#edit-doc")
            await pilot.press("x")
            self.assertIn("sin guardar", app.delete_blocker(item, self.project))
            self.assertFalse(app.delete_blocker(item, self.other))
            await pilot.press("escape")
            await pilot.click("#discard")
            await pilot.pause()
            for reason in ("agente", "cierre"):
                app.delete_spec()
                await pilot.pause()
                request = app.pending_delete
                if reason == "agente":
                    app.agents = [Agent("busy", self.project, "develop", item.key, "[]")]
                    app.working.add("busy")
                else:
                    app.closing_roots.add(self.project)
                with patch.object(app, "notify") as notify:
                    app.confirm_delete(request)
                    self.assertIn(reason, notify.call_args.args[0])
                self.assertTrue(folder.exists())
                app.working.clear()
                app.agents = []
                app.closing_roots.clear()
                await pilot.press("escape")
            app.delete_spec()
            await pilot.pause()
            request = app.pending_delete
            with patch.object(specs.Deletion, "delete") as delete:
                await pilot.click("#confirm-delete")
                app.confirm_delete(request)
                delete.assert_called_once()

    async def test_delete_search(self):
        app = self.catalog_app(1, current=1)
        async with app.run_test(size=(120, 38)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            self.assertTrue(await pilot.click("#base"))
            app.w("spec-search").value = "base-001"
            await pilot.pause()
            await pilot.click("#delete-spec")
            await pilot.click("#confirm-delete")
            self.assertEqual(app.category, "base")
            self.assertEqual(app.active_page.query, "base-001")
            self.assertEqual(app.last["empty-list"], "Sin coincidencias.")
            self.assertEqual(app.w("map").keys, [])
            self.assertFalse(app.w("body").source)
            self.assertIsNone(app.current)
            app.w("spec-search").value = ""
            await pilot.pause()
            self.assertFalse(app.listed)
        again = self.app()
        async with again.run_test(size=(120, 38)):
            again.open_project(self.project)
            self.assertEqual([s.kind for s in again.items], ["changes"])

    async def test_delete_page(self):
        app = self.catalog_app(101)
        async with app.run_test(size=(120, 38)) as pilot:
            app.open_project(self.project)
            await pilot.click("#changes")
            await pilot.press("end", "enter")
            self.assertEqual(app.key, "changes/cambio-101")
            await pilot.click("#delete-spec")
            await pilot.click("#confirm-delete")
            self.assertEqual(app.w("specs").option_count, 100)
            self.assertEqual(len(app.w("map").keys), 100)
            self.assertEqual(app.key, "changes/cambio-001")
            self.assertEqual(app.last["markdown"][1], app.current.path / "proposal.md")

    async def test_delete_failure(self):
        folder = write_change(self.project)
        app = self.app()
        app.prefs.language = "en"
        async with app.run_test(size=(120, 38)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            await pilot.click("#delete-spec")
            with patch("panel.specs.os.unlink", side_effect=OSError(5, "disk error")), patch.object(app, "notify") as notify:
                await pilot.click("#confirm-delete")
                message = notify.call_args.args[0]
                self.assertIn(str(folder / "proposal.md"), message)
                self.assertIn("Input/output error", message)
                self.assertNotIn("Deletion complete", str(notify.call_args_list))
            self.assertEqual(app.current.path, folder)
            self.assertEqual(app.w("body").source, (folder / "proposal.md").read_text())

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
            self.assertEqual(len(app.w("map").states), 1)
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

    async def test_archives_excluded_from_all_change_filters(self):
        write_change(self.project, "sala")
        write_change(self.project, "archive/2026-12-18-sala")
        items = specs.scan(self.project) + [specs.Spec("draft", "borrador", self.project)]
        app = self.app()
        with patch.object(app.store, "catalog", return_value=items), \
                patch.object(app, "matches_change", return_value=True):
            async with app.run_test(size=(120, 34)):
                app.open_project(self.project)
                for status in app.change_filters:
                    app.filter_catalog("changes", status)
                    self.assertEqual([s.key for s in app.listed], ["changes/sala", "draft/borrador"])
                    self.assertEqual(len(app.w("map").states), 2)
                app.filter_catalog("all", query="sala")
                self.assertEqual({s.kind for s in app.listed}, {"changes", "archive"})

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
            self.assertEqual(app.w("map").states, [])
            self.assertTrue(app.w("empty-list").display)
            self.assertFalse(app.w("complete").display)
            app.select("archive/" + archived.name)
            self.assertEqual(app.category, "all")
            self.assertEqual(app.current.state(), "Hecha")
            await pilot.click("#base")
            self.assertEqual(app.current.name, "catalogo-openspec")
            await pilot.click("#changes")
            self.assertEqual(app.listed, [])

    async def test_complete_plan_opens_detail_with_developer_attached(self):
        imported_change(self.project)
        app = self.app()
        key = "changes/exportar"
        dev = Agent("demo", self.project, "develop", key, "[]")
        async with app.run_test(size=(120, 38)):
            app.open_project(self.project)
            with patch.object(app, "preferred_agent", return_value=dev), patch.object(app, "connect") as connect:
                app.select(key)
                connect.assert_not_called()
                self.assertTrue(app.w("complete").display)
                self.assertTrue(app.w("resume").display)

    async def test_inactive_draft_available_in_changes(self):
        app = self.app()
        project = self.project
        git.configure(project, "Demo", "demo@example.org")
        write_change(project, "heredada")
        git.git(project, "add", "openspec")
        git.git(project, "commit", "-qm", "Base")
        branch = git.create_branch(project, app.store.home)
        app.store.save_branch(project, branch)
        app.store.remember("draft-session", project, "create", branch.key, [], "pi")
        sessions = {"draft-session"}
        with patch.object(app.mux, "sessions", return_value=sessions), patch.object(app, "update_git"), \
                patch("panel.activity.inspect_panes", return_value={}):
            async with app.run_test(size=(120, 38)):
                app.open_project(project)
                app.filter_catalog("changes")
                app.select(branch.key, resume=False)
                self.assertEqual(app.current.kind, "draft")
                with patch.object(app, "notify") as notify:
                    app.delete_spec()
                    self.assertIn("Cierra la sesión", notify.call_args.args[0])
                    self.assertIsNone(app.pending_delete)
                sessions.clear()
                app.poll()
                self.assertEqual(app.current.kind, "draft")
                self.assertEqual(app.listed[-1].key, branch.key)
                for category in ("all", "pending"):
                    app.filter_catalog(category)
                    self.assertNotIn(branch.key, [s.key for s in app.listed])
                self.assertIn(branch.name, app.store.branches(project))
                write_change(branch.folder, "recuperada")
                app.filter_catalog("all")
                self.assertEqual(specs.locate(app.listed, branch.key).name, "recuperada")

    async def test_delete_inactive_draft(self):
        app = self.app()
        project = self.project
        git.configure(project, "Demo", "demo@example.org")
        branch = git.create_branch(project, app.store.home)
        app.store.save_branch(project, branch)
        note = branch.folder / "nota.txt"
        note.write_text("conservar")
        with patch.object(app, "update_git"), patch.object(app.mux, "sessions", return_value=set()):
            async with app.run_test(size=(120, 38)) as pilot:
                app.open_project(project)
                await pilot.pause()
                self.assertTrue(await pilot.click("#changes"))
                self.assertEqual(app.current.key, branch.key)
                self.assertTrue(await pilot.click("#delete-spec"))
                self.assertEqual(app.focused.id, "cancel")
                message = str(app.screen.query_one("#delete-message").content)
                self.assertIn("Se conservarán", message)
                self.assertIn(branch.name, message)
                await pilot.press("escape")
                self.assertIn(branch.name, app.store.branches(project))
                app.prefs.language = "en"
                app.localize()
                await pilot.pause()
                self.assertTrue(await pilot.click("#delete-spec"))
                self.assertIn("Git branch", str(app.screen.query_one("#delete-message").content))
                self.assertTrue(await pilot.click("#confirm-delete"))
                self.assertIsNone(app.current)
                self.assertFalse(app.listed)
                self.assertEqual(note.read_text(), "conservar")
                self.assertEqual(git.git(branch.tree, "branch", "--show-current"), branch.name)
                reopened = Store(app.store.home)
                self.addCleanup(reopened.db.close)
                self.assertNotIn(branch.name, reopened.branches(project))
                self.assertIsNone(reopened.db.execute("SELECT 1 FROM branch_origins WHERE name=?",
                                                       (branch.name,)).fetchone())

    async def test_delete_draft_rechecks_new_proposal(self):
        app = self.app()
        git.configure(self.project, "Demo", "demo@example.org")
        branch = git.create_branch(self.project, app.store.home)
        app.store.save_branch(self.project, branch)
        with patch.object(app, "update_git"), patch.object(app.mux, "sessions", return_value=set()):
            async with app.run_test(size=(120, 38)) as pilot:
                app.open_project(self.project)
                app.filter_catalog("changes")
                app.delete_spec()
                await pilot.pause()
                proposal = write_change(branch.folder)
                self.assertTrue(await pilot.click("#confirm-delete"))
                self.assertIn(branch.name, app.store.branches(self.project))
                self.assertEqual(app.current.path, proposal)
                self.assertTrue((proposal / "proposal.md").is_file())

    async def test_close_reused_branch_after_merge(self):
        app = self.app()
        project = self.project
        git.configure(project, "Demo", "demo@example.org")
        branch = git.create_branch(project, app.store.home)
        app.store.save_branch(project, branch)
        work = branch.folder
        write_change(work, "archive/2026-01-01-anterior")
        git.git(work, "add", "openspec")
        git.git(work, "commit", "-qm", "Anterior")
        imported_change(work)

        def entry():
            return specs.locate(app.store.catalog(project, {branch.name: branch}), branch.key)

        self.assertEqual(entry().name, "exportar")
        git.git(work, "add", "openspec")
        self.assertEqual(entry().name, "exportar")
        git.git(work, "commit", "-qm", "Segundo cambio")
        self.assertTrue(entry().plan_complete)
        git.git(project, "merge", "--ff-only", branch.name)
        empty = git.create_branch(project, app.store.home)
        app.store.save_branch(project, empty)
        with patch.object(app, "update_git"):
            async with app.run_test(size=(140, 40)) as pilot:
                app.open_project(project)
                self.assertEqual(app.current.name, "exportar")
                app.filter_catalog("changes")
                await pilot.pause()
                self.assertEqual(app.current.path, project / "openspec/changes/exportar")
                self.assertTrue(await pilot.click("#complete"))
                await app.workers.wait_for_complete()
                self.assertFalse(any(s.title == "exportar" for s in app.listed))
                app.filter_catalog("all")
                entries = [s for s in app.listed if s.title == "exportar"]
                self.assertEqual([s.state() for s in entries], ["Hecha"])
                app.filter_catalog("base")
                self.assertEqual({s.name for s in app.listed}, {"datos/lista", "informes"})
                self.assertIn("JSON", (project / "openspec/specs/informes/spec.md").read_text())
                self.assertTrue((work / "openspec/changes/exportar").is_dir())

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

    async def test_markdown_preview(self):
        app = self.footer_app()
        folder = self.project / "openspec/changes/exportar"
        source = "# Reservas\n\n- **Fecha**\n\n```\n    # literal\n      **texto**\n```\n"
        (folder / "proposal.md").write_text(source)
        (folder / "design.md").write_text("# Diseño")

        def check_preview():
            body = app.w("body")
            self.assertEqual(body.source, source)
            text = body.content
            self.assertNotIn("# Reservas", text.plain)
            self.assertIn("• Fecha", text.plain)
            for word in ("Reservas", "Fecha"):
                self.assertTrue(text.get_style_at_offset(app.console, text.plain.index(word)).bold)
            self.assertRegex(text.plain, r"    # literal *\n       \*\*texto\*\*")

        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            check_preview()
            await pilot.click("#next")
            self.assertIn("Diseño", app.w("body").content.plain)
            self.assertNotIn("# Diseño", app.w("body").content.plain)
            await pilot.click("#prev")
            check_preview()
            app.connect(app.agents[0])
            await pilot.press("f2")
            check_preview()
            self.assertEqual((folder / "proposal.md").read_text(), source)

    async def test_markdown_controls(self):
        folder = write_change(self.project)
        app = self.app()
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            for language, labels in (("es", ("Editar", "Cancelar", "Guardar")), ("en", ("Edit", "Cancel", "Save"))):
                app.save_settings(replace(app.prefs, language=language))
                for size in ((120, 34), (80, 24)):
                    await pilot.resize_terminal(*size)
                    await pilot.pause()
                    bar = app.w("docs").region
                    for name in ("prev", "next", "copy-doc", "edit-doc"):
                        button = app.w(name)
                        self.assertTrue(bar.contains_region(button.region))
                        self.assertGreaterEqual(button.region.width, cell_len(button.label.plain))
                    self.assertEqual(button.label.plain, labels[0])
                    self.assertTrue(await pilot.click("#edit-doc"))
                    self.assertEqual(app.focused.id, "markdown-source")
                    self.assertEqual(app.focused.text, (folder / "proposal.md").read_text())
                    self.assertEqual(str(app.screen.query_one("#markdown-path").content),
                                     "openspec/changes/exportar/proposal.md")
                    for name, label in zip(("cancel", "save"), labels[1:]):
                        await pilot.press("tab")
                        self.assertEqual(app.focused.id, name)
                        self.assertEqual(app.focused.label.plain, label)
                    await pilot.press("enter")
                    await pilot.pause()
                    self.assertEqual(len(app.screen_stack), 1)
                    button.focus()
                    await pilot.press("enter")
                    self.assertTrue(await pilot.click("#cancel"))
                    self.assertEqual(len(app.screen_stack), 1)

    async def test_markdown_read_only_and_invalid_source(self):
        folder = write_change(self.project)
        path = folder / "proposal.md"
        path.chmod(0o444)
        app = self.app()
        async with app.run_test(size=(80, 24)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            self.assertIn("Exportar", app.w("body").source)
            self.assertFalse(app.w("edit-doc").display)
            path.chmod(0o644)
            path.write_bytes(b"\xff")
            app.poll()
            await pilot.pause()
            with patch.object(app, "notify") as notify:
                await pilot.click("#edit-doc")
                self.assertIn("UTF-8", notify.call_args.args[0])
            self.assertEqual(len(app.screen_stack), 1)
            self.assertEqual(path.read_bytes(), b"\xff")
            path.unlink()
            (folder / "tasks.md").unlink()
            app.poll()
            self.assertFalse(app.w("edit-doc").display)
            path.write_text("# Histórico")
            archive = folder.parent / "archive"
            archive.mkdir()
            folder.rename(archive / "2026-02-20-exportar")
            app.poll()
            self.assertEqual(app.w("body").source, "# Histórico")
            self.assertFalse(app.w("edit-doc").display)

    async def test_markdown_save_and_discard_follow_path(self):
        original = write_change(self.project) / "proposal.md"
        folder = write_change(self.other)
        path = folder / "proposal.md"
        for file in (original, path):
            file.write_text("# Reservas\n\n- Fecha\n")
        app = self.app()
        branch = Branch("spec/exportar", self.other, self.other, "changes/exportar", ())
        app.store.save_branch(self.project, branch)
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            await pilot.click("#edit-doc")
            app.focused.load_text("# Butacas\n\n- Fecha\n")
            await pilot.click("#save")
            self.assertEqual(app.key, branch.key)
            self.assertIs(app.focused, app.w("reader"))
            self.assertIn("Butacas", app.w("body").content.plain)
            self.assertEqual(original.read_text(), "# Reservas\n\n- Fecha\n")
            await pilot.click("#edit-doc")
            self.assertEqual(app.focused.text, "# Butacas\n\n- Fecha\n")
            app.focused.load_text("# Butacas\n\n- Hora\n")
            await pilot.click("#cancel")
            await pilot.click("#discard")
            self.assertEqual(app.w("body").source, "# Butacas\n\n- Fecha\n")
            self.assertEqual(path.read_text(), app.w("body").source)
            await pilot.click("#next")
            await pilot.click("#edit-doc")
            app.focused.load_text("- [x] Una\n- [x] Dos\n")
            (folder / "design.md").write_text("# Diseño")
            app.poll()
            await pilot.press("ctrl+s")
            self.assertEqual(app.doc, 2)
            self.assertEqual(app.current.done, 2)
            self.assertEqual(app.w("body").source, "- [x] Una\n- [x] Dos\n")
            await pilot.click("#edit-doc")
            await pilot.press("x")
            (folder / "design.md").unlink()
            app.poll()
            await pilot.press("escape")
            await pilot.click("#discard")
            self.assertEqual(app.doc, 1)
            self.assertEqual(app.w("body").source, (folder / "tasks.md").read_text())
            self.assertIs(app.focused, app.w("reader"))

    async def test_markdown_draft_survives_refresh_and_exit(self):
        path = write_change(self.project) / "proposal.md"
        app = self.app()
        async with app.run_test(size=(80, 24)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            await pilot.click("#edit-doc")
            editor = app.focused
            editor.load_text("# Borrador")
            await pilot.press("f2", "ctrl+pagedown")
            for key in ("ctrl+w", "f10", "ctrl+q", "escape"):
                await pilot.press(key)
                self.assertEqual(app.focused.id, "continue")
                await pilot.press("enter" if key == "ctrl+w" else "escape")
                self.assertIs(app.focused, editor)
                self.assertEqual(editor.text, "# Borrador")
            self.assertEqual(path.read_text(), "# Exportar\n\nArchivo de salida.")
            path.write_text("# Agente")
            app.poll()
            await pilot.press("ctrl+s")
            self.assertIn("ha cambiado", str(app.screen.query_one("#markdown-status").content))
            await pilot.press("ctrl+a", "ctrl+c")
            self.assertEqual(app.clipboard, "# Borrador")
            self.assertEqual(path.read_text(), "# Agente")
            await pilot.press("escape")
            self.assertEqual(app.focused.id, "continue")
            await pilot.press("tab")
            self.assertEqual(app.focused.id, "discard")
            await pilot.press("enter")
            self.assertEqual(app.w("body").source, "# Agente")
            self.assertIs(app.focused, app.w("reader"))

    async def test_current_markdown_errors_and_retry(self):
        path = self.project / "openspec/specs/user/login/spec.md"
        path.parent.mkdir(parents=True)
        path.write_text("# Acceso")
        app = self.app()
        app.prefs.language = "en"
        async with app.run_test(size=(80, 24)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            await pilot.click("#edit-doc")
            self.assertIn("current specification", str(app.screen.query_one(".heading").content))
            editor = app.focused
            editor.load_text("# Entrada")
            status = app.screen.query_one("#markdown-status")
            with patch("panel.specs.os.replace", side_effect=OSError("full")):
                await pilot.press("ctrl+s")
            self.assertIn("Could not write", str(status.content))
            self.assertEqual(editor.text, "# Entrada")
            self.assertEqual(path.read_text(), "# Acceso")
            await pilot.press("ctrl+s")
            self.assertEqual(path.read_text(), "# Entrada")
            await pilot.click("#edit-doc")
            await pilot.press("m")
            path.chmod(0o444)
            await pilot.press("ctrl+s")
            self.assertIn("permissions", str(app.screen.query_one("#markdown-status").content))
            self.assertEqual(app.focused.text, "m# Entrada")
            path.unlink()
            await pilot.press("ctrl+s")
            self.assertIn("no longer exists", str(app.screen.query_one("#markdown-status").content))
            self.assertEqual(app.focused.text, "m# Entrada")
            await pilot.press("escape")
            await pilot.click("#discard")
            self.assertFalse(path.exists())
            self.assertFalse(app.items)

    async def test_footer_labels(self):
        app = self.footer_app()
        async with app.run_test(size=(120, 34)) as pilot:
            await pilot.pause()
            bell = app.w("agent-alert")
            self.assertTrue(bell.is_on_screen)
            self.assertEqual(bell.label.plain, "🔔 0")
            buttons = [b for b in app.query("#footer Button") if b is not bell]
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
                        bell = app.w("agent-alert")
                        buttons = [b for b in footer.query("Button") if b.display and b is not bell]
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
                        self.assertLessEqual(keys.region.right, bell.region.x)
                        self.assertLessEqual(bell.region.right, width)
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

    async def test_search_across_change_pages(self):
        app = self.catalog_app(102)
        async with app.run_test(size=(120, 38)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            await pilot.click("#changes")
            self.assertEqual(app.category, "changes")
            await pilot.press("end", "enter")
            self.assertEqual(app.key, "changes/cambio-101")
            await pilot.click("#spec-search")
            await pilot.press("1", "0", "2")
            self.assertEqual(app.key, "changes/cambio-102")
            self.assertEqual(app.w("map").keys, [app.key])
            self.assertEqual(app.w("specs").option_count, 1)
            app.w("spec-search").value = ""
            await pilot.pause()
            self.assertEqual(app.w("map").selected, 101)
            self.assertEqual(app.w("specs").highlighted_option.id, app.key)
            await pilot.click("#filter-working")
            self.assertEqual(app.change_filter, "working")
            self.assertFalse(app.listed)
            await pilot.press("f2")
            self.assertIs(app.focused, app.w("spec-search"))
            self.assertEqual(app.key, "changes/cambio-102")

    async def test_catalog_order(self):
        app = self.catalog_app(101, archived=2, current=101)
        active = [f"changes/cambio-{i:03}" for i in range(1, 102)]
        archived = ["archive/2026-01-01-hecho-002", "archive/2026-01-01-hecho-001"]
        current = [f"specs/base-{i:03}" for i in range(1, 102)]
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            for category, expected in (("changes", active), ("base", current),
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
            self.assertEqual((document[0], app.doc), ("changes/cambio-100", 1))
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
                self.assertFalse(app.w("specs").spinners)
                await pilot.press("end", "enter")
                widget = app.w("specs")
                self.assertIsNone(app.agent)
                self.assertEqual(widget.highlighted, 1)
                app.animate_work()
                self.assertIn("Anterior", widget.options[0].prompt.plain)
                self.assertIn(1, widget.spinners)
                self.assertTrue(any(app.frames[app.spin_index] in widget.render_line(y).text
                                    for y in range(widget.size.height)))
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
                    self.assertEqual((document[0], app.doc), ("changes/cambio-200", 1))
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

    def fake_clients(self):
        flags = {"pi": "1.10.0", "claude": "--dangerously-skip-permissions",
                 "codex": "--dangerously-bypass-approvals-and-sandbox", "opencode": "--auto"}
        for tool, flag in flags.items():
            path = self.home / tool
            path.write_text(f'#!/bin/sh\necho "{flag}"\n')
            path.chmod(0o700)
        self.enterContext(patch.dict(os.environ, PATH=str(self.home) + ":" + os.environ["PATH"],
                                     GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1"))

    async def test_agents_across_projects_and_phases(self):
        self.fake_clients()
        for project in (self.project, self.other):
            git.configure(project, "Test", "test@example.org")
        first = self.app()
        choices = {"tool": "pi", "planning-tool": "claude", "development-tool": "codex",
                   "conflict-tool": "opencode"}
        with patch.object(first.mux, "sessions", return_value=set()):
            async with first.run_test(size=(128, 40)) as pilot:
                first.open_project(self.project)
                await pilot.press("f9")
                for key, tool in choices.items():
                    first.screen.query_one("#pick-" + key).value = tool
                first.screen.query_one("#full-permissions").value = True
                await pilot.click("#save-settings")

        app = self.app()
        active = set()

        def spawn(folder, args, openspec=False):
            name = f"session-{len(active)}"
            active.add(name)
            return name

        def check_launch(mode, tool, folder):
            path, args = launch.call_args.args
            self.assertEqual((path, args[0]), (folder, str(self.home / tool)))
            agent, = app.store.active({app.agent.name})
            self.assertEqual((agent.mode, agent.tool), (mode, tool))
            return args

        with patch.object(app.mux, "sessions", return_value=active), \
                patch.object(app.mux, "frame", return_value="0 0 0 0 0\n"), \
                patch.object(app.mux, "spawn", side_effect=spawn) as launch, \
                patch.object(app, "ensure_watcher"), patch.object(app, "update_git"), \
                patch.object(specs, "prepare", wraps=specs.prepare) as prepare:
            async with app.run_test(size=(128, 40)) as pilot:
                app.open_project(self.other)
                await pilot.press("f9")
                for key, tool in choices.items():
                    self.assertEqual(app.screen.query_one("#pick-" + key).value, tool)
                await pilot.press("escape", "ctrl+n", "enter")
                check_launch("free", "pi", self.other)
                await pilot.press("ctrl+pageup", "n")
                self.assertEqual(str(app.screen.query_one("#submit").label), "Enviar a Claude Code")
                app.screen.attachments.append(Attachment("nota.txt", b"Referencia"))
                app.screen.query_one("#description").text = "Exportar los datos"
                await pilot.press("ctrl+s")
                branch = app.branches[app.current.branch]
                work = branch.folder
                self.assertNotEqual(work, self.other)
                args = check_launch("create", "claude", work)
                self.assertIn("--dangerously-skip-permissions", args)
                for part in ("openspec-propose/SKILL.md", "Exportar los datos", "nota.txt", "No implementes código"):
                    self.assertIn(part, args[-1])
                write_change(work)
                config = work / "openspec/config.yaml"
                config.write_text("schema: spec-driven\n# Personalizado")
                await pilot.press("f2", "m")
                args = check_launch("edit", "claude", work)
                self.assertIn("--dangerously-skip-permissions", args)
                self.assertIn("openspec-update-change/SKILL.md", args[-1])
                self.assertIn("No implementes código", args[-1])
                skill = work / ".agents/skills/openspec-apply-change/SKILL.md"
                skill.unlink()
                await pilot.press("f2", "d")
                args = check_launch("develop", "codex", work)
                self.assertIn("--dangerously-bypass-approvals-and-sandbox", args)
                self.assertIn("$openspec-apply-change", args[-1])
                self.assertIn("exportar", args[-1])
                self.assertTrue(skill.exists())
                self.assertIn("# Personalizado", config.read_text())
                self.assertEqual([c.args for c in prepare.call_args_list],
                                 [(work, tool, "es") for tool in ("claude", "claude", "codex")])

                await pilot.press("f2")
                app.forge = Forge.parse("git@github.com:org/demo.git")
                app.access = git.Access("origin")
                url = "https://github.com/org/demo/pull/8"
                app.store.remember_review(app.forge, branch.name, url)
                result = Comparison(url, branch.name, "main", "abc", "def", ("app.py",), True)
                with patch("panel.conflicts.check", return_value=result):
                    app.action_check_conflicts()
                    await pilot.pause(.2)
                    self.assertEqual(launch.call_count, 4)
                    await pilot.click("#comparison-agent")
                    await pilot.pause()
                args = check_launch("resolve", "opencode", work)
                self.assertIn("--auto", args)
                self.assertIn(result.context("origin"), args[-1])
                self.assertEqual(launch.call_count, 5)
                self.assertEqual(prepare.call_count, 3)

    async def test_missing_client_after_loading_settings(self):
        self.fake_clients()
        git.configure(self.project, "Test", "test@example.org")
        write_change(self.project)
        home = self.home / "db"
        home.mkdir()
        Preferences(tool="pi", planning_tool="claude", development_tool="codex",
                    conflict_tool="opencode").save(home)
        app = self.app()
        with patch.object(app.mux, "sessions", return_value=set()), \
                patch.object(app.mux, "spawn") as spawn, patch.object(app.store, "remember") as remember, \
                patch.object(app, "checkable_review", return_value="example"), \
                patch.object(app, "workspace") as workspace, patch.object(app, "notify") as notify:
            async with app.run_test(size=(128, 36)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                for mode in ("free", "edit", "develop", "resolve", "create"):
                    tool = app.prefs.tool_for(mode)
                    cli = self.home / tool
                    notify.reset_mock()
                    cli.chmod(0o600)
                    with patch.dict(os.environ, PATH=str(self.home)):
                        if mode == "free":
                            app.open_independent(mode, self.project, tool)
                        else:
                            await app.launch(mode, "Ejemplo")
                    cli.chmod(0o700)
                    self.assertIn(TOOLS[tool], notify.call_args.args[0])
                    self.assertEqual(notify.call_args.kwargs["severity"], "error")
                    workspace.assert_not_called()
                    spawn.assert_not_called()
                    remember.assert_not_called()
                await pilot.pause()
                self.assertEqual(app.screen.query_one("#description").text, "Ejemplo")

    async def test_permission_launch_and_reconnect(self):
        write_change(self.project)
        git.configure(self.project, "Test", "test@example.org")
        app = self.app()
        app.prefs.full_permissions = True
        app.prefs.planning_tool = app.prefs.development_tool = "opencode"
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
                with patch("panel.preferences.installed", return_value=dict.fromkeys(TOOLS, True)):
                    await pilot.press("f9")
                    app.screen.query_one("#pick-development-tool").value = "codex"
                    app.screen.query_one("#full-permissions").value = False
                    await pilot.click("#save-settings")
                self.assertEqual(app.prefs.development_tool, "codex")
                await pilot.press("d")
                self.assertEqual(app.agent.name, name)
                self.assertEqual(app.agent.tool, "opencode")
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

    async def test_search_keyboard_and_language(self):
        write_change(self.project)
        app = self.app()
        async with app.run_test(size=(80, 24)) as pilot:
            app.open_project(self.project)
            await pilot.press("shift+tab")
            field = app.w("spec-search")
            self.assertIs(app.focused, field)
            self.assertEqual(field.placeholder, "Buscar nombre o texto…")
            with patch.object(app, "launch") as launch:
                await pilot.press("n", "d", "m", "r", "b", "p", "u")
                launch.assert_not_called()
            self.assertIs(app.focused, field)
            self.assertEqual(field.value, "ndmrbpu")
            self.assertTrue(app.w("empty-list").display)
            self.assertEqual(app.last["empty-list"], "Sin coincidencias.")
            app.prefs.language = "en"
            app.save_settings(app.prefs)
            await pilot.pause()
            self.assertEqual(field.placeholder, "Search name or text…")
            self.assertEqual(app.last["empty-list"], "No matches.")
            self.assertEqual(field.value, "ndmrbpu")

    async def test_git_tree_read_only(self):
        app = self.app()
        root = self.project
        git.configure(root, "A", "a@test")
        path = write_change(root) / "proposal.md"
        git.git(root, "add", ".")
        git.git(root, "commit", "-qm", "root")
        for i in range(12):
            git.git(root, "branch", f"topic-{i}")
        path.write_text("staged")
        git.git(root, "add", ".")
        path.write_text("unstaged")
        (root / "untracked").write_text("local")

        def snapshot():
            return (git.git(root, "symbolic-ref", "HEAD"), git.git(root, "show-ref"),
                    (root / ".git/index").read_bytes(), git.git(root, "worktree", "list", "--porcelain"),
                    {p: p.read_bytes() for p in root.rglob("*")
                     if ".git" not in p.relative_to(root).parts and p.is_file()})

        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(root)
            await pilot.pause()
            before = snapshot()
            await pilot.click("#toggle-git-tree")
            await pilot.pause(.2)
            viewport = app.w("git-scroll")
            viewport.focus()
            await pilot.press("end")
            await pilot.pause(.3)
            self.assertGreater(viewport.scroll_y, 0)
            await pilot.click("#toggle-git-tree")
            self.assertTrue(app.w("catalog").display)
            self.assertEqual(snapshot(), before)

    async def test_git_tree_expansion(self):
        app = self.app()
        git.configure(self.project, "Cuenta Prueba", "a@test")
        write_change(self.project)
        git.git(self.project, "add", ".")
        git.git(self.project, "commit", "-qm", "Origen")
        subject = "Cambios en la documentación " * 4
        git.git(self.project, "commit", "--allow-empty", "-qm", subject)
        head = git.git(self.project, "rev-parse", "HEAD")
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            app.resize_columns("left", 22)
            await pilot.pause()
            document = app.last["markdown"]
            await pilot.click("#toggle-git-tree")
            await pilot.pause(.3)
            history = app.w("git-history")

            def rows():
                return [history.render_line(y).text for y in range(history.size.height)]

            self.assertLessEqual(history.size.width, 22)
            self.assertIn(subject.replace(" ", ""), "".join(rows()).replace("│", "").replace(" ", ""))
            await pilot.click("#expand-git-tree")
            await pilot.pause()
            self.assertFalse(app.w("center").display)
            for width in (120, 95, 120):
                await pilot.resize_terminal(width, 34)
                await pilot.pause()
                lines = rows()
                header = next(line for line in lines if "Hash" in line)
                commits = [line for line in lines if "●" in line]
                self.assertEqual(len(commits), 2)
                for line in commits:
                    self.assertEqual(line.index("Cuenta Prueba"), header.index("Autor"))
                    self.assertRegex(line[header.index("Fecha"):], r"^\d{4}-\d{2}-\d{2}  [a-f0-9]{7}")
                self.assertEqual(commits[0].index(head[:7]), header.index("Hash"))
            await pilot.click("#expand-git-tree")
            await pilot.pause()
            self.assertTrue(app.w("center").display)
            self.assertEqual(app.last["markdown"], document)
            self.assertLessEqual(history.size.width, 22)
            self.assertEqual(git.git(self.project, "rev-parse", "HEAD"), head)

    async def test_git_tree_compact_and_errors(self):
        app = self.app()
        long_name = "topic-" + "abcdefghij" * 6
        write_change(self.project, long_name)
        with patch.object(git, "identity", return_value=("A", "a@test")):
            async with app.run_test(size=(120, 34)) as pilot:
                app.open_project(self.project)
                app.resize_columns("left", 22)
                await pilot.pause()

                async def check(message):
                    await pilot.click("#toggle-git-tree")
                    await pilot.pause(.2)
                    self.assertEqual(app.last["git-history"], message)
                    await pilot.press("enter")
                    self.assertTrue(app.w("catalog").display)
                    await pilot.pause(.2)

                await check("Esta carpeta no es un repositorio Git.")
                git.configure(self.project, "A", "a@test")
                await check("Repositorio sin commits.")
                with patch.object(git, "git_tree", side_effect=git.GitError("error")):
                    await check("No se pudo leer el historial.")
                git.git(self.project, "commit", "--allow-empty", "-qm", "root")
                git.git(self.project, "branch", long_name)
                app.w("spec-search").value = "imposible"
                await pilot.pause()
                self.assertFalse(app.listed)
                for lang, show, back, status in (("es", "Árbol Git", "Especificaciones", "Integrada"),
                                                 ("en", "Git tree", "Specifications", "Integrated")):
                    app.prefs.language = lang
                    app.poll()
                    await pilot.pause(.2)
                    button = app.w("toggle-git-tree")
                    self.assertEqual(str(button.label), show)
                    await pilot.click("#toggle-git-tree")
                    await pilot.pause(.2)
                    self.assertEqual(str(button.label), back)
                    self.assertGreaterEqual(button.content_size.width, cell_len(back))
                    history = app.w("git-history")
                    self.assertLessEqual(history.size.width, 22)
                    lines = [history.render_line(y).text for y in range(history.size.height)]
                    self.assertIn(status, "".join(lines))
                    self.assertEqual("".join(lines).replace(" ", "").count(long_name), 2)
                    self.assertEqual(app.w("git-scroll").max_scroll_x, 0)
                    await pilot.press("enter")
                    self.assertTrue(app.w("catalog").display)

    async def test_git_tree_tab_and_page(self):
        import shutil
        app = self.catalog_app(102)
        write_change(self.other, "otro")
        folder = self.project / "openspec/changes"
        (folder / "cambio-101/design.md").write_text("# Diseño original")
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            await pilot.click("#changes")
            app.w("spec-search").value = "cambio"
            await pilot.pause()
            app.select("changes/cambio-101")
            await pilot.press("down")
            await pilot.click("#next")
            table = app.w("specs")
            self.assertEqual(table.highlighted_option.id, "changes/cambio-102")
            before = table.scroll_y, app.last["map"], app.last["markdown"]
            self.assertEqual(before[2][1].name, "design.md")
            await pilot.click("#toggle-git-tree")
            app.open_project(self.other)
            await pilot.pause()
            self.assertTrue(app.w("catalog").display)
            self.assertEqual(app.current.title, "otro")
            await pilot.press("ctrl+pageup")
            self.assertTrue(app.w("git-scroll").display)
            self.assertEqual(app.last["markdown"], before[2])
            await pilot.press("enter")
            self.assertEqual((app.category, app.active_page.query), ("changes", "cambio"))
            self.assertEqual(table.highlighted_option.id, "changes/cambio-102")
            self.assertEqual((table.scroll_y, app.last["map"], app.last["markdown"]), before)
            await pilot.pause(.2)
            await pilot.click("#toggle-git-tree")
            for n in (101, 102):
                shutil.rmtree(folder / f"cambio-{n}")
            app.poll()
            await pilot.pause(.2)
            await pilot.press("enter")
            self.assertTrue(app.w("catalog").display)
            self.assertEqual(table.option_count, 100)
            self.assertEqual(app.w("map").selected, 0)
            self.assertEqual(table.highlighted_option.id, app.key)
            self.assertEqual(app.key, "changes/cambio-001")

    async def test_git_tree_toggle_while_loading(self):
        import threading
        write_change(self.project)
        app = self.app()
        gate = threading.Event()
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            with patch.object(git, "git_tree", side_effect=lambda *a, **kw: gate.wait(4) and None):
                try:
                    await pilot.click("#toggle-git-tree")
                    self.assertTrue(app.w("git-scroll").display)
                    self.assertFalse(app.w("catalog").display)
                    self.assertFalse(app.w("map-scroll").display)
                    for name in ("specs", "spec-search", "changes", "map-scroll"):
                        self.assertNotIn(app.w(name), app.screen.focus_chain)
                    self.assertIsNotNone(app.tree_request)
                    await pilot.pause(.2)
                    await pilot.press("enter")
                    self.assertTrue(app.w("catalog").display)
                    self.assertTrue(app.w("map-scroll").display)
                    self.assertIsNone(app.tree_request)
                finally:
                    gate.set()

    async def test_search_categories_and_tabs(self):
        write_change(self.project, "entrega-rapida")
        archived = write_change(self.project, "archive/2026-03-01-pedidos")
        (archived / "design.md").write_text("Fecha de entrega")
        base = self.project / "openspec/specs/envios"
        base.mkdir(parents=True)
        (base / "spec.md").write_text("Entrega a domicilio")
        write_change(self.project)
        write_change(self.other, "otro")
        app = self.app()
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            await pilot.click("#spec-search")
            await pilot.press(*"entrega")
            self.assertEqual([s.title for s in app.listed], ["entrega-rapida", "envios", "pedidos"])
            self.assertEqual(len(app.items), 4)
            await pilot.click("#changes")
            self.assertEqual([s.title for s in app.listed], ["entrega-rapida"])
            await pilot.click("#base")
            self.assertEqual([s.title for s in app.listed], ["envios"])
            app.open_project(self.other)
            await pilot.pause()
            self.assertEqual(app.w("spec-search").value, "")
            self.assertEqual([s.title for s in app.listed], ["otro"])
            app.w("spec-search").value = "otro"
            await pilot.pause()
            await pilot.press("ctrl+pageup")
            self.assertEqual(app.w("spec-search").value, "entrega")
            self.assertEqual(app.category, "base")
            self.assertEqual([s.title for s in app.listed], ["envios"])
            await pilot.press("ctrl+pagedown")
            self.assertEqual(app.w("spec-search").value, "otro")
            self.assertEqual(app.current.title, "otro")

    async def test_search_selection_and_map(self):
        write_change(self.project, "albaranes")
        folder = write_change(self.project, "cobros")
        (folder / "proposal.md").write_text("Pago en efectivo")
        folder = write_change(self.project, "pago-movil")
        (folder / "proposal.md").write_text("Desde el teléfono")
        app = self.app()
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            await pilot.click("#next")
            await pilot.click("#spec-search")
            field = app.w("spec-search")
            field.value = "albar"
            await pilot.pause()
            self.assertEqual((app.key, app.doc), ("changes/albaranes", 1))
            self.assertIn("Escribir", app.w("body").source)
            with patch.object(app, "connect") as connect:
                field.value = "pago"
                await pilot.pause()
                connect.assert_not_called()
            self.assertIs(app.focused, field)
            self.assertEqual([s.title for s in app.listed], ["pago-movil", "cobros"])
            self.assertEqual((app.key, app.doc), ("changes/pago-movil", 0))
            self.assertEqual(app.w("body").source, "Desde el teléfono")
            await pilot.click("#map", offset=(2, 0))
            self.assertEqual(app.key, "changes/cobros")
            self.assertEqual(app.w("specs").highlighted, 1)
            self.assertEqual(app.w("map").selected, 1)
            self.assertEqual(app.w("body").source, "Pago en efectivo")
            await pilot.click("#next")
            field.value = "pago en"
            await pilot.pause()
            self.assertEqual((app.key, app.doc), ("changes/cobros", 1))
            self.assertEqual(app.w("specs").highlighted, 0)
            self.assertEqual(app.w("map").selected, 0)

    async def test_search_empty_and_reset(self):
        write_change(self.project, "envios")
        write_change(self.project, "pagos")
        base = self.project / "openspec/specs/ventas"
        base.mkdir(parents=True)
        (base / "spec.md").write_text("Ventas")
        app = self.app()
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(self.project)
            await pilot.pause()
            await pilot.click("#changes")
            await pilot.click("#spec-search")
            field = app.w("spec-search")
            for reset in (("backspace",), ("space", "space", "space")):
                await pilot.press("x", "y", "z")
                self.assertEqual(app.last["welcome-title"], "Sin coincidencias.")
                self.assertEqual(app.w("specs").option_count, 0)
                self.assertFalse(app.w("map").display)
                self.assertEqual((app.w("map").states, app.w("map").selected), ([], None))
                self.assertIsNone(app.current)
                self.assertEqual(app.key, "")
                self.assertFalse(app.w("body").source)
                self.assertNotIn("markdown", app.last)
                self.assertFalse(app.w("detail").display)
                self.assertFalse(app.w("tasks").children)
                await pilot.press("n")
                self.assertEqual(field.value, "xyzn")
                await pilot.press("ctrl+a", *reset)
                self.assertEqual([s.title for s in app.listed], ["envios", "pagos"])
                self.assertTrue(app.w("map").display)
                self.assertEqual(len(app.w("map").states), 2)
                self.assertEqual(app.current.title, "envios")
                self.assertIn("Archivo de salida", app.w("body").source)
            app.open_project(self.other)
            field.value = "xyz"
            await pilot.pause()
            self.assertEqual(app.last["empty-list"], "Aún no hay cambios.")

            self.assertTrue(app.w("welcome-action").display)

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

    async def test_last_turn_leaves_design_open(self):
        (write_change(self.project) / "design.md").write_text("# Diseño")
        app = self.app()
        app.store.remember("first", self.project, "edit", "changes/exportar", [], "claude")
        with patch.object(app.mux, "sessions", return_value={"first"}), \
                patch("panel.activity.inspect_panes", return_value={}), \
                patch.object(app, "action_upload") as upload, patch.object(app, "action_pull_request") as pr:
            async with app.run_test(size=(140, 42)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                await pilot.click("#changes")
                await pilot.click("#next")
                agent = app.agents[0]
                app.observe(agent, "working")
                await pilot.click("#filter-working")
                table = app.w("specs")
                self.assertEqual(table.option_count, 1)
                app.observe(agent, "idle")
                app.observe(agent, "idle")
                app.poll()
                await pilot.pause()
                self.assertEqual(app.change_filter, "working")
                self.assertEqual(table.option_count, 0)
                self.assertIsNone(table.highlighted)
                self.assertEqual((app.w("map").states, app.w("map").selected), ([], None))
                self.assertEqual(app.last["empty-list"], "Sin coincidencias.")
                self.assertEqual(app.last["markdown"][2], "# Diseño")
                await pilot.click("#filter-all")
                self.assertTrue(table.render_line(0).text.startswith("▌"))
                self.assertEqual(app.last["markdown"][2], "# Diseño")
                upload.assert_not_called()
                pr.assert_not_called()

    async def test_filtered_cursor_and_map(self):
        for name in ("a", "b", "c"):
            write_change(self.project, name)
        app = self.app()
        visible = {"a", "b", "c"}
        with patch.object(app, "matches_change", side_effect=lambda item, status: item.name in visible):
            async with app.run_test(size=(140, 42)) as pilot:
                app.open_project(self.project)
                await pilot.pause()
                await pilot.click("#changes")
                await pilot.click("#filter-working")
                await pilot.click("#map", offset=(2, 0))
                table = app.w("specs")
                self.assertEqual(app.current.name, "b")
                visible.remove("b")
                app.poll()
                await pilot.pause()
                self.assertEqual(app.current.name, "b")
                self.assertEqual([o.id for o in table.options], ["changes/a", "changes/c"])
                self.assertEqual(table.highlighted_option.id, "changes/a")
                self.assertIsNone(app.w("map").selected)
                await pilot.click("#map", offset=(2, 0))
                self.assertEqual(app.current.name, "c")
                visible.add("b")
                app.poll()
                self.assertEqual(table.highlighted_option.id, "changes/c")
                self.assertEqual(app.w("map").selected, 2)

    async def test_change_filter_controls(self):
        write_change(self.project)
        app = self.app()
        async with app.run_test(size=(170, 45)) as pilot:
            app.open_project(self.project)
            strip = app.w("change-filters")
            self.assertFalse(strip.display)
            for width in (22, 76):
                app.resize_columns("left", width)
                await pilot.pause()
                await pilot.click("#changes")
                self.assertEqual(app.change_filter, "all")
                for lang, labels in (("es", ("Todos", "Trabajando", "Pendientes de subir", "Por crear PR")),
                                     ("en", ("All", "Working", "Pending push", "Needs PR"))):
                    selected = app.change_filter
                    app.prefs.language = lang
                    app.localize()
                    app.poll()
                    await pilot.pause()
                    self.assertEqual(app.change_filter, selected)
                    for keyboard in (False, True):
                        for status, label in zip(app.change_filters, labels):
                            button = app.w("filter-" + status)
                            if keyboard:
                                button.focus()
                                await pilot.press("enter")
                            else:
                                await pilot.click(button)
                            self.assertEqual(app.change_filter, status)
                            self.assertIn("✓" + label, button.render_line(0).text)
                            self.assertEqual(len(strip.query(".selected")), 1)
                            self.assertEqual(strip.max_scroll_x, 0)
                for category in ("base", "all"):
                    await pilot.click("#" + category)
                    self.assertFalse(strip.display)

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
                self.assertEqual(len(app.w("map").states), count)
                for entry in app.listed:
                    self.assertEqual(table.highlighted_option.id, entry.key)
                    await pilot.press("down")
                await pilot.press("up")
                self.assertEqual(table.highlighted_option.id, app.listed[-1].key)

    async def test_all_prioritizes_pending_then_unmerged_local_work(self):
        app = self.app()
        p = self.project
        git.configure(p, "Demo", "demo@example.org")
        # The store returns managed archives before current specs. The previous
        # All order was A B C D E F G, while Changes keeps the store order.
        items = [
            specs.Spec("changes", "A", p, ((True, "one"), (False, "two"))),
            specs.Spec("changes", "B", p, ((False, "one"),)),
            specs.Spec("changes", "C", p, ((True, "one"),)),
            specs.Spec("changes", "D", p),
            specs.Spec("archive", "F", p, branch="spec/f"),
            specs.Spec("archive", "G", p, branch="spec/g"),
            specs.Spec("specs", "E", p),
        ]
        branches = {s.branch: git.Branch(s.branch, p, p, "", ()) for s in items if s.branch}

        def order():
            return "".join(s.title for s in app.listed)

        with patch.object(app.store, "catalog", return_value=items), \
                patch.object(app.store, "branches", return_value=branches), patch.object(app, "update_git"):
            async with app.run_test(size=(120, 34)) as pilot:
                app.open_project(p)
                self.assertEqual(order(), "BDACEFG")
                self.assertEqual(app.current.title, "B")
                app.git_states = {
                    "spec/f": git.CatalogState("Sin publicar", "En main", True, True),
                    "spec/g": git.CatalogState("Sin publicar", "En main", False, True),
                }
                app.poll()
                self.assertEqual(order(), "BDGACEF")
                self.assertEqual(len({s.key for s in app.listed}), len(items))
                self.assertIn("En main", app.last["specs"][2].plain)
                await pilot.pause()
                await pilot.click("#changes")
                self.assertEqual(order(), "ABCD")
                await pilot.click("#base")
                self.assertEqual(order(), "E")
                await pilot.click("#all")
                self.assertEqual(order(), "BDGACEF")
                for integrated, pending in ((False, False), (None, True), (False, None)):
                    app.git_states["spec/g"] = git.CatalogState("Rama local", "En main", integrated, pending)
                    app.poll()
                    self.assertEqual(order(), "BDACEFG")

    async def test_focused_selection_follows_confirmed_push(self):
        app = self.app()
        p = self.project
        git.configure(p, "Demo", "demo@example.org", "https://github.com/org/demo.git")
        write_change(p, "active")
        git.git(p, "add", ".")
        git.git(p, "commit", "-qm", "Initial")
        branch = git.create_branch(p, app.store.home)
        app.store.save_branch(p, branch)
        folder = write_change(branch.folder, "finished")
        (folder / "tasks.md").write_text("- [x] Finished work")
        (folder.parent / "archive").mkdir()
        folder.rename(folder.parent / "archive/2026-01-01-finished")
        git.git(branch.tree, "add", ".")
        git.git(branch.tree, "commit", "-qm", "Archived")
        plan = git.preview(branch, "origin")

        async def wait_for_status():
            async with asyncio.timeout(5):
                while app.checking or app.reading_status:
                    await asyncio.sleep(.02)

        with patch.object(app, "poll_bases"), patch.object(Forge, "reviews", return_value={}), \
                patch.object(Forge, "find", return_value=""), patch.object(git, "publish", return_value=plan.head), \
                patch.object(git, "probe", return_value=git.Access("origin", heads={})) as probe:
            async with app.run_test(size=(120, 34)) as pilot:
                app.open_project(p)
                await wait_for_status()
                app.select(branch.key)
                await pilot.pause()
                self.assertEqual(app.listed[0].key, branch.key)
                await pilot.click("#next")
                widget = app.w("specs")
                widget.focus()
                self.assertEqual(widget.highlighted, 0)
                document = app.last["markdown"]
                self.assertEqual((document[0], app.doc, document[2]), (branch.key, 1, "- [x] Finished work"))
                probe.return_value = git.Access("origin", heads={branch.name: plan.head})
                await app.send_branch(plan).wait()
                await wait_for_status()
                app.poll()
                await pilot.pause()
                self.assertEqual(app.focused, widget)
                self.assertEqual(widget.highlighted, 1)
                self.assertEqual(app.listed[1].key, branch.key)
                self.assertEqual(app.current.key, branch.key)
                self.assertEqual(app.last["markdown"], document)
                self.assertEqual(app.w("map").selected, 1)
                self.assertIn("Sincronizada", app.last["specs"][1].plain)
                await pilot.click("#map", offset=(0, 0))
                self.assertEqual(app.current.title, "active")
                await pilot.click("#map", offset=(2, 0))
                self.assertEqual(app.current.key, branch.key)

    async def test_pending_activity_and_map(self):
        plan = "- [ ] Paso\n" * 3
        for name in ("alfa", "beta"):
            (write_change(self.project, name) / "tasks.md").write_text(plan)
        app = self.app()
        sessions = set()
        self.enterContext(patch.object(app.mux, "sessions", return_value=sessions))
        self.enterContext(patch.object(app.mux, "frame", return_value="0 0 0 0 0\n"))
        close = self.enterContext(patch.object(app.mux, "close"))
        self.enterContext(patch.object(app, "update_activity"))
        async with app.run_test(size=(170, 42)) as pilot:
            app.open_project(self.project)
            app.resize_columns("left", 79)
            await pilot.pause()
            await pilot.click("#pending")
            self.assertEqual(app.last["spec-keys"], ["changes/alfa", "changes/beta"])
            app.store.remember("dev", self.project, "develop", app.key, [])
            sessions.add("dev")
            app.connect(app.store.active(sessions)[0])
            app.working.add("dev")
            app.poll()
            await pilot.pause()
            self.assertEqual(app.agent.name, "dev")
            self.assertEqual(app.current.done, 0)
            self.assertEqual(app.category, "pending")
            self.assertEqual(app.last["spec-keys"], ["changes/beta"])
            self.assertEqual(app.w("specs").highlighted_option.id, "changes/beta")
            self.assertEqual(app.w("map").content.plain.strip(), "■")
            await pilot.click("#map", offset=(0, 0))
            self.assertEqual(app.key, "changes/beta")
            self.assertEqual(app.w("map").content.plain.strip(), "▣")
            self.assertIn("dev", app.working)
            close.assert_not_called()

            tasks = app.current.path / "tasks.md"
            tasks.write_text(plan.replace("[ ]", "[x]", 1))
            for lang, message in (("es", "Sin cambios pendientes."), ("en", "No pending changes.")):
                app.prefs.language = lang
                app.localize()
                app.poll()
                await pilot.pause()
                self.assertEqual(app.category, "pending")
                self.assertTrue(app.w("pending").has_class("selected"))
                self.assertEqual(app.listed, [])
                self.assertEqual(app.w("specs").option_count, 0)
                self.assertFalse(app.w("specs").display)
                self.assertFalse(app.w("spec-header").display)
                self.assertTrue(app.w("empty-list").is_on_screen)
                self.assertEqual(str(app.w("empty-list").content), message)
                self.assertEqual((app.w("map").states, app.w("map").selected), ([], None))
                with patch.object(app, "select") as select:
                    await pilot.click("#map", offset=(0, 0))
                    select.assert_not_called()
            tasks.write_text(plan)
            app.poll()
            await pilot.pause()
            self.assertEqual(app.last["spec-keys"], ["changes/beta"])
            self.assertEqual(app.w("map").content.plain.strip(), "▣")
            self.assertTrue(app.w("spec-header").display)
            self.assertFalse(app.w("empty-list").display)

    async def test_pending_controls(self):
        for i in range(10):
            (write_change(self.project, str(i)) / "tasks.md").unlink()
        app = self.app()
        async with app.run_test(size=(170, 38)) as pilot:
            app.open_project(self.project)
            buttons = list(app.query("#filters Button"))
            for width in (22, 28, 79):
                app.resize_columns("left", width)
                await pilot.pause()
                await pilot.click("#pending")
                for lang, labels in (("es", ["Todas", "Cambios", "Vigentes", "Pendientes"]),
                                     ("en", ["All", "Changes", "Current", "Pending"])):
                    app.prefs.language = lang
                    app.localize()
                    await pilot.pause()
                    self.assertEqual(app.category, "pending")
                    self.assertTrue(app.w("pending").has_class("selected"))
                    self.assertEqual(app.w("filters").size.height, 6 if width < 40 else 3)
                    for i, button in enumerate(buttons):
                        self.assertIn(labels[i], button.render_lines(button.outer_size.region)[1].text)
                        self.assertTrue(app.w("filters").region.contains_region(button.region))
                        self.assertFalse(any(button.region.overlaps(b.region) for b in buttons[:i]))
                    await pilot.click("#changes")
                    self.assertEqual(app.category, "changes")
                    app.w("base").focus()
                    await pilot.press("tab", "enter")
                    self.assertEqual(app.category, "pending")
                    self.assertTrue(app.w("specs").has_focus)
                    await pilot.press("end")
                    self.assertEqual(app.w("specs").highlighted, 9)
                    await pilot.click("#all")
                    await pilot.click("#pending")
                    self.assertEqual(app.category, "pending")

    async def test_pending_mixed_catalog(self):
        (write_change(self.project, "alfa") / "tasks.md").unlink()
        for name in ("beta", "espera", "trabajo"):
            (write_change(self.project, name) / "tasks.md").write_text("- [ ] Paso\n" * 3)
        write_change(self.project, "curso")
        (write_change(self.project, "revision") / "tasks.md").write_text("- [x] Lista")
        write_change(self.project, "archive/hecha")
        base = self.project / "openspec/specs/ventas"
        base.mkdir(parents=True)
        (base / "spec.md").write_text("# Ventas")
        app = self.app()
        for name in ("espera", "trabajo"):
            app.store.remember(name, self.project, "develop", "changes/" + name, [])
        app.waiting.add("espera")
        app.working.add("trabajo")
        self.enterContext(patch.object(app.mux, "sessions", return_value={"espera", "trabajo"}))
        self.enterContext(patch.object(app, "update_activity"))
        async with app.run_test(size=(170, 42)) as pilot:
            app.open_project(self.project)
            app.resize_columns("left", 79)
            await pilot.pause()
            active = ["changes/" + n for n in ("alfa", "beta", "curso", "espera", "revision", "trabajo")]
            all_keys = [active[i] for i in (0, 1, 3, 5, 2, 4)] + ["specs/ventas", "archive/hecha"]
            self.assertEqual(app.category, "all")
            self.assertEqual(app.last["spec-keys"], all_keys)
            for category, keys in (("pending", active[:2]), ("changes", active),
                                   ("base", ["specs/ventas"]), ("all", all_keys)):
                await pilot.click("#" + category)
                self.assertEqual(app.last["spec-keys"], keys)
                self.assertEqual([s.key for s in app.listed], keys)

    async def test_mixed_project(self):
        write_change(self.project)
        write_change(self.project, "archive/2026-01-01-importar")
        base = self.project / "openspec/specs/user/login"
        base.mkdir(parents=True)
        (base / "spec.md").write_text("# Acceso")
        app = self.app()
        async with app.run_test(size=(120, 34)) as pilot:
            app.open_project(base)
            await pilot.pause()
            self.assertEqual(app.project, self.project)
            active, current, archived = "changes/exportar", "specs/user/login", "archive/2026-01-01-importar"
            for width in (28, 22):
                app.resize_columns("left", width)
                await pilot.pause()
                self.assertEqual(app.w("left").region.width, width)
                self.assertEqual(tuple(str(app.w(k).label) for k in ("all", "changes", "base")),
                                 ("Todas", "Cambios", "Vigentes"))
                for name, keys in (("changes", [active]), ("base", [current]),
                                   ("all", [active, current, archived])):
                    await pilot.click("#" + name)
                    self.assertEqual([s.key for s in app.listed], keys)
                    self.assertEqual(app.current.key, keys[0])
                    self.assertEqual(app.w("specs").option_count, len(keys))
                    self.assertEqual(app.w("map").states, [app.state(s) for s in app.listed])
                    self.assertEqual(app.w("map").content.plain.strip(), "▣" + " ■" * (len(keys) - 1))
                    self.assertTrue(app.w(name).has_class("selected"))
                    if name == "base":
                        self.assertIn("Acceso", app.last["markdown"][2])
            await pilot.click("#changes")
            app.resize_columns("left", 28)
            await pilot.pause()
            self.assertTrue(app.w("changes").has_class("selected"))
            self.assertEqual([s.key for s in app.listed], [active])

    async def test_no_checkout(self):
        def git(*args):
            subprocess.run(["git", "-C", self.project, *args], check=True, capture_output=True)

        change = write_change(self.project)
        delta = change / "specs/exportacion"
        delta.mkdir(parents=True)
        (delta / "spec.md").write_text("# Requisitos del cambio")
        (change / "design.md").write_text("x" * 500_001)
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
            self.assertIn("no está disponible", app.current.content(app.current.path / "design.md"))
            field = app.w("spec-search")
            field.value = "no está disponible"
            await pilot.pause()
            self.assertEqual(app.listed, [])
            field.value = "requisitos del cambio"
            await pilot.pause()
            self.assertEqual([s.key for s in app.listed], ["changes/exportar"])
            await pilot.click("#prev")
            self.assertIn("Requisitos del cambio", app.w("body").source)
            self.assertTrue(app.w("source").display)
            self.assertFalse(app.current.editable(target, app.current.documents()[0][1]))
            self.assertFalse(app.w("edit-doc").display)
            self.assertFalse(app.w("controls").display)
            self.assertFalse(app.w("create").display)
            with patch.object(app.mux, "start") as start:
                await pilot.press("n", "d", "m")
                start.assert_not_called()
            self.assertEqual([p.name for p in target.iterdir()], [".git"])
            self.assertFalse((target / ".git/index").exists())
            field.value = ""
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


class DirectDocument(unittest.IsolatedAsyncioTestCase):
    @patch("panel.repository.identity", return_value=("Test", "test@example.org"))
    async def test_exact_document(self, identity):
        from panel.agent_protocol import Rejected
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root / "Lumbre"
            folder = write_change(project, "sala")
            design = folder / "design.md"
            design.write_text("Diseño")
            nested = folder / "specs/sala/butacas/spec.md"
            nested.parent.mkdir(parents=True)
            nested.write_text("Butacas")
            for path in ("specs/sala", "changes/archive/2026-01-02-sala"):
                (project / "openspec" / path).mkdir(parents=True)
                (project / "openspec" / path / "spec.md").write_text("Otro")
            app = Trama(root / "data")
            with patch.object(app.mux, "sessions", return_value={"agent"}), \
                    patch.object(app.mux, "frame", return_value="0 0 0 0 0\n"):
                async with app.run_test():
                    app.open_project(project)
                    app.store.remember("agent", project, "develop", "changes/sala", [])
                    app.connect(app.store.active({"agent"})[0])
                    item = app.current
                    app.category = "base"
                    app.open_document(item, project, "specs/sala/butacas/spec.md")
                    self.assertEqual(app.w("body").source, "Butacas")
                    self.assertEqual(app.category, "changes")
                    self.assertEqual(app.agents[0].name, "agent")
                    app.open_document(item, project, "design.md")
                    self.assertEqual(app.w("body").source, "Diseño")
                    nested.unlink()
                    for linked in (False, True):
                        if linked:
                            outside = root / "private"
                            outside.write_text("private")
                            nested.symlink_to(outside)
                        with self.assertRaises(Rejected):
                            app.open_document(item, project, "specs/sala/butacas/spec.md")
                        self.assertEqual(app.w("body").source, "Diseño")
            from panel.git_specs import Snapshot
            project = root / "head"
            project.mkdir()
            snap = Snapshot("abc", {project / "openspec/changes/sala/design.md": "Desde HEAD"})
            with patch("panel.specs.snapshot", return_value=snap):
                app = Trama(root / "other")
                async with app.run_test():
                    app.open_project(project)
                    app.open_document(app.current, project, "design.md", "HEAD@abc")
                    self.assertEqual(app.w("body").source, "Desde HEAD")
                    self.assertFalse((project / "openspec").exists())
                    self.assertFalse(app.w("edit").display)
