import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from panel import repository as git
from panel.activity import desktop_alert, needs_input, pane_state
from panel.agents import Store
from panel.app import Trama
from panel.watch import archives, check


class ActivityTests(unittest.TestCase):
    def test_questions(self):
        for text in ("¿Qué prefieres?\n› \ngpt-5.3 · 20% left",
                     "Do you want to proceed?\n 1. Yes\n 2. No\n Enter to confirm",
                     "Select an option\n 1. One\n 2. Two\nenter to select",
                     "Proceed [y/N]", "Which one?\n❯ \n? for shortcuts"):
            self.assertTrue(needs_input(text),text)
        for text in ("Working (esc to interrupt)", "Which one?\n› first\nWorking (10s)",
                     "› Is this fine?\n? for shortcuts", "Completed.\n› \n? for shortcuts"):
            self.assertFalse(needs_input(text),text)

    def test_pane_states(self):
        for frame in (
            "• Working (1m 02s • esc to interrupt)\n› Write tests",
            "✻ Crafting… (esc to interrupt · 5s)", "Thinking...\nesc to cancel",
            "esc interrupt", "Procesando…", "Enter to confirm\nWorking (4s)"
        ):
            self.assertEqual(pane_state(frame), "working", frame)
        for frame in (
            "Working (esc to interrupt)\nWould you like to run the following command?\n› 1. Yes\n2. No",
            "╭─────────────╮\n│ ¿Qué prefieres? │\n╰─────────────╯\n❯\n? for shortcuts",
            "¿Continuamos?\n› Write tests\ngpt-5.3 · 42% left",
            "Permission required\nAllow once\nAllow always", "Pregunta 2 de 3\n↵ confirmar",
            "❯ 1. Conservar\n  2. Borrar\n  Enter to select"
        ):
            self.assertEqual(pane_state(frame), "waiting", frame)
        for frame in ("› ¿Has terminado?\n• Listo.\n› Nuevo mensaje",
                      "¿Continuamos?\n› Sí\n• Listo.\n›", "Finished.\n? for shortcuts"):
            self.assertEqual(pane_state(frame), "idle", frame)

    def test_desktop_alert(self):
        with patch("panel.activity.shutil.which", return_value="/usr/bin/notify-send"), \
                patch("panel.activity.subprocess.run") as run, patch("panel.activity.chime") as ding:
            desktop_alert("Espera respuesta", "Codex · demo / prueba", "message-new-instant")
            self.assertIn("Codex · demo / prueba", run.call_args.args[0])
            ding.assert_called_once_with("message-new-instant")

    def test_exactly_one_chime(self):
        with tempfile.TemporaryDirectory() as tmp, patch("panel.watch.chime") as ding:
            root = Path(tmp)
            store = Store(root/'data')
            self.addCleanup(store.db.close)
            changes = root / 'openspec/changes'
            archive = changes/'archive'
            (archive/'2025-01-01-one').mkdir(parents=True)
            (changes/'one').mkdir()
            (changes/'one/tasks.md').write_text('- [x] Implement')
            store.track_development('test', root, 'changes/one', archives(root))
            (archive/'2026-03-02-two').mkdir()
            self.assertTrue(check(store.db,{'test'}))
            ding.assert_not_called()
            (changes/'one').rename(archive/'2026-03-03-one')
            self.assertFalse(check(store.db,set()))
            self.assertFalse(check(store.db,set()))
            ding.assert_called_once()


class AlertNavigationTests(unittest.IsolatedAsyncioTestCase):
    async def test_working_and_local_edits_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / "sample"
            project.mkdir()
            git.configure(project, "Test", "test@example.org")
            app = Trama(root / "data")
            self.addCleanup(app.store.db.close)
            branch = git.create_branch(project, app.store.home)
            app.store.save_branch(project, branch)
            for path in (branch.folder, project):
                folder = path / "openspec/changes" / path.name
                folder.mkdir(parents=True)
                (folder / "tasks.md").write_text("- [ ] Pendiente")
            app.store.remember("first", project, "edit", branch.key, [], "claude")
            with patch.object(app.mux, "sessions", return_value={"first"}), \
                    patch("panel.activity.inspect_panes", return_value={}):
                async with app.run_test() as pilot:
                    app.open_project(project)
                    await pilot.pause()
                    app.observe(app.agents[0], "working")
                    app.poll()
                    app.status_context = app.branch_context()
                    await app.branch_states(app.status_context, app.branches).wait()
                    for status in ("working", "push"):
                        self.assertEqual([s.key for s in app.items if app.matches_change(s, status)],
                                         [branch.key])

    async def test_only_status_animates_across_resizes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = Trama(root / "data")
            project = root / "sample"
            changes = project / "openspec/changes"
            names = ("alfa-会場-gestionar-reservas-entrada", "beta", "gamma")
            for name in names:
                folder = changes / name
                folder.mkdir(parents=True)
                (folder / "tasks.md").write_text("- [x] Lista\n" * 3 + "- [ ] Pendiente\n" * 2)
            app.store.add(project)
            app.store.remember("first", project, "edit", "changes/" + names[0], [], "claude")
            with patch.object(app.mux, "sessions", return_value={"first"}), \
                    patch("panel.activity.inspect_panes", return_value={}):
                async with app.run_test(size=(170, 45)) as pilot:
                    app.open_project(project)
                    await pilot.pause()
                    await pilot.click("#changes")
                    app.observe(app.agents[0], "working")
                    app.poll()
                    await pilot.press("down")
                    table = app.w("specs")

                    def rendered():
                        return "\n".join(table.render_line(y).text for y in range(table.virtual_size.height))

                    for width in (79, 78, 28, 22, 79):
                        app.resize_columns("left", width)
                        await pilot.pause()
                        self.assertEqual(app.category, "changes")
                        self.assertEqual([s.title for s in app.listed], list(names))
                        self.assertEqual(app.current.title, names[0])
                        self.assertEqual(table.highlighted_option.id, "changes/beta")
                        before = rendered()
                        self.assertIn("entrada", before)
                        self.assertIn("3/5", before)
                        for _ in range(3):
                            old = app.frames[app.spin_index] + " Trabajando"
                            self.assertEqual(before.count(old), 1)
                            app.animate_work()
                            after = rendered()
                            self.assertEqual(after, before.replace(old, app.frames[app.spin_index] + " Trabajando"))
                            before = after
                    (changes / "antes-de-beta").mkdir()
                    app.poll()
                    self.assertEqual(table.highlighted_option.id, "changes/beta")
                    self.assertEqual(table.highlighted, 2)

    async def test_questions_before_completed_and_return_to_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = Trama(root / 'data')
            project = root / 'sample'
            folder = project / 'openspec/changes/one'
            folder.mkdir(parents=True)
            (folder/'proposal.md').write_text('# Test')
            app.store.add(project)
            app.store.remember("free1", root, "free", "", [], "pi")
            app.store.remember("first", project, "edit", "changes/one", [], "claude")
            with patch.object(app.mux, "sessions", return_value={"first","free1"}), \
                 patch.object(app.mux, "frame", return_value="0 0 0 0 0\nIdle"), \
                 patch("panel.activity.inspect_panes", return_value={}), \
                 patch("panel.history.discover", return_value=[]), \
                 patch.object(app, "notify") as notify:
                async with app.run_test(size=(140,36)) as pilot:
                    app.open_project(project)
                    first, free = app.agents
                    app.observe(first, "working")
                    app.poll()
                    self.assertIn('Trabajando', app.last['specs'][0].plain)
                    old = str(app.w('resume').label)
                    app.animate_work()
                    self.assertNotEqual(old, str(app.w('resume').label))
                    app.observe(first, "idle")
                    self.assertIn(first.name, app.working)
                    app.observe(first, "idle")
                    app.observe(first, "idle")
                    self.assertIn(first.name, app.completed)
                    app.observe(free, "waiting")
                    app.observe(free, "waiting")
                    app.poll()
                    await pilot.pause()
                    self.assertEqual([c.kwargs.get("title") for c in notify.call_args_list if c.kwargs.get("title")],
                                     ["Turno terminado", "Espera respuesta"])
                    self.assertIn("Turno listo", app.last['specs'][0].plain)
                    self.assertIn("Pi", str(app.w("agent-alert").label))
                    self.assertIn("+1", str(app.w("agent-alert").label))
                    await pilot.press("f11")
                    self.assertEqual(app.agent, free)
                    self.assertTrue(app.active_page.free)
                    app.observe(free, "working")
                    app.poll()
                    await pilot.pause()
                    await pilot.click("#agent-alert")
                    self.assertEqual(app.agent, first)
                    self.assertEqual(app.current.title, "one")
                    self.assertIn("leer la especificación", str(app.w("leave").label))
                    self.assertFalse(app.w("agent-alert").display)
                    await pilot.resize_terminal(70, 24)
                    await pilot.press("f2")
                    self.assertIsNone(app.agent)
                    self.assertTrue(app.w("reader").is_on_screen)
                    app.observe(first, "waiting")
                    app.poll()
                    self.assertIn('Responder', str(app.w("resume").label))
                    await pilot.click("#resume")
                    self.assertEqual(app.agent, first)


@unittest.skipUnless(os.getenv('TRAMA_TEST_TMUX'), 'requiere sockets de tmux')
class MultiAgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_parallel_developments(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        project = root/'demo'
        project.mkdir()
        git.configure(project, "Tester","tester@example.org")
        for name in ('one','two'):
            folder = project/'openspec/changes'/name
            folder.mkdir(parents=True)
            (folder/'tasks.md').write_text('- [ ] First')
        git.git(project,'add','.')
        git.git(project,'commit','-qm','Initial')
        fake = root/'codex'
        fake.write_text("""#!/bin/bash
case "$*" in
 *'«one»'*) change=one;;
 *) change=two;;
esac
echo "Working (esc to interrupt)"
while read -r reply; do
 case "$reply" in
  ask) printf '\\033[2J\\033[H¿Continuamos?\\n';;
  done)
    mkdir -p openspec/changes/archive
    mv openspec/changes/"$change" openspec/changes/archive/2026-01-01-"$change"
    printf '\\033[2J\\033[HFinished\\n';;
 esac
done
""")
        fake.chmod(0o700)
        app = Trama(root/'data')
        self.addCleanup(app.mux.run,'kill-server',optional=True)
        with patch.dict(os.environ,PATH=str(root)+":"+os.environ['PATH']), patch('panel.app.specs.prepare',return_value=[]):
            async with app.run_test(size=(160,38)) as pilot:
                app.open_project(project)
                await pilot.pause()
                await pilot.click("#develop")
                await pilot.pause(.3)
                first = app.agent
                self.assertEqual(app.current.title,'one')
                table = app.w("specs")
                second_row = next(y for y in range(table.size.height) if "two" in table.render_line(y).text)
                await pilot.click("#specs", offset=(2, second_row))
                self.assertEqual(app.current.title,'two')
                await pilot.click("#develop")
                await pilot.pause(.3)
                second = app.agent
                self.assertNotEqual(first.name,second.name)
                app.mux.paste(first.name,'ask')
                app.mux.send(first.name,'Enter')
                for _ in range(10):
                    await pilot.pause(.35)
                    if first.name in app.waiting:
                        break
                self.assertIn(first.name,app.waiting)
                self.assertEqual(app.state(app.listed[1]),'Espera respuesta')
                self.assertIn("Responder",str(app.w("agent-alert").label))
                await pilot.press("f1")
                self.assertTrue(app.w("agent-alert").display)
                await pilot.press("f11")
                self.assertEqual(app.agent.name,first.name)
                self.assertEqual(app.focused,app.terminal)
                await pilot.press('f2')
                self.assertFalse(app.w('develop').display)
                await pilot.click('#resume')
                self.assertEqual(app.agent.name,first.name)
                await pilot.press('f1')
                app.mux.paste(first.name,"done")
                app.mux.send(first.name,"Enter")
                for _ in range(10):
                    await pilot.pause(.4)
                    if first.name in app.finished:
                        break
                self.assertEqual(app.finished.get(first.name),'one')
                self.assertEqual(app.tab_badge(project,app.agents)[0],"✓")
                self.assertEqual(app.mux.sessions(),{first.name,second.name})
                await pilot.click("#tabstrip",offset=(2,0))
                self.assertEqual(app.state(app.current),'Hecha')
                app.select(second.key)
                self.assertEqual(app.agent.name,second.name)
                watcher = app.watcher
            app.mux.paste(second.name,'done')
            app.mux.send(second.name,'Enter')
            self.assertEqual(watcher.wait(timeout=6),0)
            store = Store(root/'data')
            self.addCleanup(store.db.close)
            self.assertEqual(dict(store.db.execute('SELECT name, finished FROM developments')),
                             {first.name:'one',second.name:'two'})
