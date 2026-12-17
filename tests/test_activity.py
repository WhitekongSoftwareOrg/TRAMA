import asyncio
from datetime import datetime
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock, patch
from textual.widgets import Input, OptionList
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
    def sample(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.app = app = Trama(self.root / "data")
        self.live = set()
        self.enterContext(patch.object(app.mux, "sessions", return_value=self.live))
        self.enterContext(patch.object(app.mux, "frame", return_value="0 0 0 0 0\nIdle"))
        self.enterContext(patch("panel.activity.inspect_panes", return_value={}))
        self.enterContext(patch("panel.history.discover", return_value=[]))
        self.enterContext(patch.object(app, "ensure_watcher"))
        return app

    def session(self, name, project=None, key="", mode="free"):
        self.live.add(name)
        self.app.store.remember(name, project or self.root, mode, key, [], "pi")
        return self.app.store.active({name})[0]

    @staticmethod
    def finish(app, agent):
        for state in ("working", "idle", "idle", "idle"):
            app.observe(agent, state)

    async def test_emissions_with_identical_times(self):
        app = self.sample()
        agent = self.session("first", self.root, "changes/one", "develop")
        with patch("panel.activity.datetime") as clock:
            async with app.run_test():
                clock.now.return_value = datetime(2026, 12, 17, 15, 30)
                self.finish(app, agent)
                self.finish(app, agent)
                app.observe(agent, "waiting")
                app.observe(agent, "waiting")
                app.store.track_development(agent.name, self.root, agent.key, [])
                app.store.db.execute("UPDATE developments SET finished='one'")
                for _ in range(2):
                    app.next_scan = 0
                    app.poll()
                rows = list(app.alerts.values())
                self.assertEqual([a.id for a in rows], [1, 2, 3, 4])
                self.assertEqual([a.status for a in rows], ["Turno terminado", "Turno terminado",
                                                           "Espera respuesta", "Desarrollo terminado"])
                self.assertTrue(all(a.when == clock.now.return_value and a.session == agent.name for a in rows))

    async def test_pending_independent_of_history(self):
        app = self.sample()
        question, result = self.session("question"), self.session("result")
        async with app.run_test() as pilot:
            app.observe(question, "waiting")
            self.finish(app, result)
            app.draw_alerts()
            self.assertEqual(app.pending_alerts(), [question, result])
            await pilot.press("f11")
            self.assertEqual(app.agent, question)
            self.assertEqual(app.pending_alerts(), [result])
            await pilot.press("f11")
            self.assertEqual(app.agent, result)
            self.assertEqual(app.pending_alerts(), [question])
            self.assertEqual([a.session for a in app.alerts.values()], ["question", "result"])

    async def test_archived_without_live_agent(self):
        app = self.sample()
        agent = self.session("closed", self.root, "branch/spec/abc", "develop")
        self.live.clear()
        app.store.db.execute("UPDATE agent_runs SET native='private conversation'")
        app.store.track_development(agent.name, self.root, "changes/one", [])
        app.store.db.execute("UPDATE developments SET finished='one'")
        async with app.run_test():
            row, = app.alerts.values()
            self.assertEqual((row.session, row.key, row.project, row.tool, row.spec),
                             ("closed", agent.key, self.root, "pi", "one"))
            self.assertNotIn("private conversation", repr(row))
            self.assertFalse(app.pending_alerts())
        reopened = Trama(self.root / "data")
        with patch.object(reopened.mux, "sessions", return_value=set()):
            async with reopened.run_test():
                self.assertFalse(reopened.alerts)

    async def test_footer_in_all_views(self):
        app = self.sample()
        question, result, free = self.session("question"), self.session("result"), self.session("other")
        project = self.root / "sample"
        project.mkdir()
        async with app.run_test() as pilot:
            bell = app.w("agent-alert")
            self.assertIs(bell.parent, app.w("footer"))
            for count in (0, 2):
                if count:
                    app.observe(question, "waiting")
                    self.finish(app, result)
                for width, height in ((70, 24), (140, 36)):
                    await pilot.resize_terminal(width, height)
                    for navigate in (app.action_home, lambda: app.open_project(project),
                                     lambda: app.open_free_tab(free)):
                        navigate()
                        await pilot.pause()
                        self.assertTrue(bell.is_on_screen)
                        self.assertEqual(bell.region.y, height - 1)
                        self.assertLessEqual(bell.region.right, width)
                        self.assertEqual(str(bell.label), f"🔔 {count}")
                        if count:
                            self.assertEqual(bell.styles.color.hex, app.tones["question"].upper())
                        for control in ("prev-tab", "next-tab", "new-tab", "tabstrip"):
                            self.assertTrue(app.w(control).is_on_screen)

    async def test_open_scroll_and_cancel(self):
        app = self.sample()
        agent, free = self.session("agent"), self.session("other")
        with patch.object(app.mux, "send") as send, patch.object(app, "show_alert"):
            async with app.run_test(size=(70, 24)) as pilot:
                app.open_free_tab(free)
                await pilot.pause()
                await pilot.click("#agent-alert")
                self.assertTrue(app.screen.query_one("#alert-empty").is_on_screen)
                await pilot.press("escape")
                self.assertIs(app.focused, app.terminal)
                for _ in range(16):
                    self.finish(app, agent)
                app.draw_alerts()
                app.w("agent-alert").focus()
                await pilot.press("enter")
                results = app.screen.query_one("#alert-results", OptionList)
                self.assertEqual(results.option_count, 16)
                self.assertEqual(results.get_option_at_index(0).id, "16")
                self.assertEqual(results.get_option_at_index(15).id, "1")
                await pilot.press("up")
                await pilot.pause()
                self.assertGreater(results.scroll_y, 0)
                await pilot.press("escape")
                self.assertIs(app.focused, app.w("agent-alert"))
                self.assertEqual(app.agent, free)
                self.assertEqual(app.pending_alerts(), [agent])
                send.assert_not_called()

    def project_session(self, name, project, change="sesión", mode="edit"):
        path = self.root / project
        folder = path / "openspec/changes" / change
        folder.mkdir(parents=True)
        (folder / "proposal.md").write_text("# " + project)
        return self.session(name, path, "changes/" + change, mode)

    async def test_filter_and_preserve_selection(self):
        app = self.sample()
        lumbre = self.project_session("a", "Lumbre")
        faro = self.project_session("b", "Faro")
        with patch.object(app, "show_alert"):
            async with app.run_test() as pilot:
                for agent in (lumbre, faro, lumbre):
                    self.finish(app, agent)
                await pilot.click("#agent-alert")
                results = app.screen.query_one(OptionList)
                search = app.screen.query_one(Input)
                search.value = "LUMBRE sesion"
                await pilot.pause()
                self.assertEqual(results.option_count, 2)
                await pilot.press("down")
                self.assertEqual(results.highlighted_option.id, "1")
                self.finish(app, lumbre)
                await pilot.pause()
                self.assertEqual(search.value, "LUMBRE sesion")
                self.assertEqual(results.get_option_at_index(0).id, "4")
                self.assertEqual(results.highlighted_option.id, "1")
                search.value = "ausente"
                await pilot.press("enter")
                self.assertTrue(app.at_home)
                self.assertTrue(app.screen.query_one("#alert-empty").is_on_screen)
                search.value = ""
                await pilot.pause()
                self.assertEqual(results.option_count, 4)
                await pilot.press("escape")

    async def test_alert_languages(self):
        app = self.sample()
        agent = self.session("demo1")
        async with app.run_test() as pilot:
            for language, title, query, empty in (("es", "Avisos", "respuesta libre demo1", "Sin avisos coincidentes"),
                                                   ("en", "Alerts", "input free demo1", "No matching alerts")):
                app.prefs.language = language
                app.draw_alerts()
                self.assertIn(title, app.w("agent-alert").tooltip)
                await pilot.click("#agent-alert")
                app.observe(agent, "waiting")
                search = app.screen.query_one(Input)
                search.value = query
                await pilot.pause()
                self.assertEqual(app.screen.query_one(OptionList).option_count, 1)
                search.value = "xyz"
                await pilot.pause()
                self.assertEqual(str(app.screen.query_one("#alert-empty").content), empty)
                await pilot.press("escape")

    async def test_choose_specific_result_in_existing_project(self):
        app = self.sample()
        lumbre = self.project_session("a", "Lumbre")
        faro = self.project_session("b", "Faro")
        with patch.object(app, "show_alert"):
            async with app.run_test(size=(140, 36)) as pilot:
                app.open_project(faro.project)
                app.open_project(lumbre.project)
                pages = len(app.pages)
                app.observe(lumbre, "waiting")
                self.finish(app, faro)
                app.draw_alerts()
                await pilot.click("#agent-alert")
                await pilot.click("#alert-results", offset=(3, 0))
                self.assertEqual(len(app.pages), pages)
                self.assertEqual(app.project, faro.project)
                self.assertEqual(app.agent, faro)
                self.assertIs(app.focused, app.terminal)
                self.assertEqual(app.pending_alerts(), [lumbre])
                await pilot.press("f2")
                self.assertEqual(app.w("body").source, "# Faro")
                await pilot.press("f11")
                self.assertEqual(app.agent, lumbre)

    async def test_free_and_late_association(self):
        app = self.sample()
        free = self.session("free1")
        project = self.root / "Lumbre"
        project.mkdir()
        creating = self.session("new", project, "", "create")
        with patch.object(app, "show_alert"):
            async with app.run_test() as pilot:
                self.finish(app, creating)
                folder = project / "openspec/changes/nueva"
                folder.mkdir(parents=True)
                (folder / "proposal.md").write_text("# Nueva")
                await pilot.click("#agent-alert")
                await pilot.press("enter")
                self.assertEqual(app.agent.name, creating.name)
                self.assertEqual(app.current.title, "nueva")
                self.finish(app, free)
                await pilot.click("#agent-alert")
                await pilot.press("enter")
                self.assertEqual(app.agent, free)
                self.assertTrue(app.active_page.free)
                self.assertIsNone(app.current)
                self.assertIs(app.focused, app.terminal)

    async def test_closed_archive_in_worktree_and_lost_destination(self):
        app = self.sample()
        project, tree = self.root / "Lumbre", self.root / "tree"
        project.mkdir()
        folder = tree / "openspec/changes/archive/2026-12-17-escena"
        folder.mkdir(parents=True)
        proposal = folder / "proposal.md"
        proposal.write_text("# Escena archivada")
        branch = git.Branch("spec/abc", tree, tree, "changes/escena", ())
        app.store.save_branch(project, branch)
        agent = self.session("closed", project, branch.key, "develop")
        app.store.track_development(agent.name, tree, branch.origin, [])
        self.live.clear()
        check(app.store.db, set(), audible=False)
        with patch.object(app.mux, "start") as start, patch.object(app, "notify") as notify:
            async with app.run_test() as pilot:
                await pilot.click("#agent-alert")
                await pilot.press("enter")
                self.assertIsNone(app.agent)
                self.assertEqual(app.current.key, branch.key)
                self.assertEqual(app.current.kind, "archive")
                self.assertEqual(app.w("body").source, "# Escena archivada")
                await pilot.press("f1")
                proposal.unlink()
                app.prefs.language = "en"
                await pilot.click("#agent-alert")
                await pilot.press("enter")
                notify.assert_called_with("This alert’s destination is no longer available.", severity="warning")
                self.assertTrue(app.at_home)
                self.assertEqual(app.screen.query_one(OptionList).option_count, 1)
                start.assert_not_called()
                await pilot.press("escape")

    async def test_click_each_toast_and_return_to_its_agent(self):
        app = self.sample()
        project, tree = self.root / "Lumbre", self.root / "tree"
        project.mkdir()
        tree.mkdir()
        branch = git.Branch("spec/abc", tree, tree, "", ())
        app.store.save_branch(project, branch)
        creating = self.session("new", project, branch.key, "create")
        developing = self.project_session("dev", "Faro", mode="develop")
        competitor = self.session("other", developing.project, developing.key, "edit")
        with patch.object(app.mux, "send") as send:
            async with app.run_test(size=(140, 36), notifications=True) as pilot:
                self.finish(app, creating)
                folder = tree / "openspec/changes/nueva"
                folder.mkdir(parents=True)
                (folder / "proposal.md").write_text("# Nueva")
                self.finish(app, developing)
                app.observe(competitor, "working")
                await pilot.pause()
                first, second = app.screen.query("Toast")
                await pilot.click(second, offset=(2, 1))
                self.assertEqual(app.project, developing.project)
                self.assertIsNone(app.agent)
                self.assertEqual(app.w("body").source, "# Faro")
                self.assertIn(developing, app.pending_alerts())
                await pilot.click("#resume")
                self.assertEqual(app.agent, developing)
                await pilot.click(first, offset=(2, 1))
                self.assertEqual(app.project, project)
                self.assertIsNone(app.agent)
                self.assertEqual(app.current.key, branch.key)
                self.assertEqual(app.w("body").source, "# Nueva")
                self.assertEqual(app.pending_alerts(), [creating])
                send.assert_not_called()

    async def test_native_toast_timeout_and_unrelated_notification(self):
        app = self.sample()
        agent = self.session("demo1")
        async with app.run_test(notifications=True) as pilot:
            focus = app.focused
            self.finish(app, agent)
            app.notify("Otro mensaje", timeout=12)
            await pilot.pause()
            toast, generic = app.screen.query("Toast")
            note = toast._notification
            self.assertEqual((note.title, note.message), ("Turno terminado", "Pi · Sesión libre demo1"))
            self.assertEqual(note.timeout, 6)
            self.assertFalse(note.markup)
            with patch("textual.notifications.time", return_value=note.raised_at + 6):
                app._refresh_notifications()
                await pilot.pause()
                self.assertEqual(list(app.screen.query("Toast")), [generic])
                self.assertIs(app.focused, focus)
                await pilot.click(generic, offset=(2, 1))
                self.assertTrue(app.at_home)
                self.assertFalse(list(app.screen.query("Toast")))
                await pilot.click("#agent-alert")
                self.assertEqual(app.screen.query_one(OptionList).option_count, 1)

    async def test_desktop_fallback_without_actions(self):
        unsupported = Mock(returncode=1, communicate=AsyncMock(return_value=(b"", None)))
        simple = Mock(returncode=0, communicate=AsyncMock(return_value=(b"", None)))
        with patch("panel.activity.shutil.which", return_value="/usr/bin/notify-send") as which, \
                patch("panel.activity.asyncio.create_subprocess_exec", side_effect=[unsupported, simple]) as send:
            self.assertFalse(await desktop_alert("Espera respuesta", "Codex · demo / prueba", "Abrir"))
            self.assertIn("--action=default=Abrir", send.call_args_list[0].args)
            self.assertNotIn("--action=default=Abrir", send.call_args.args)
            self.assertIn("Codex · demo / prueba", send.call_args.args)
            which.return_value = None
            self.assertFalse(await desktop_alert("Turno terminado", "Pi", "Abrir"))
            self.assertEqual(send.await_count, 2)

    async def test_desktop_actions_out_of_order_and_shutdown(self):
        app = self.sample()
        lumbre = self.project_session("a", "Lumbre")
        faro = self.project_session("b", "Faro")
        app.store.db.execute("UPDATE agent_runs SET native='private conversation'")
        replies = [asyncio.Future() for _ in range(3)]

        def process(reply):
            async def communicate():
                return await reply, None
            return Mock(communicate=communicate, wait=AsyncMock(), returncode=None)

        processes = [process(reply) for reply in replies]
        with patch("panel.activity.chime") as ding, \
                patch("panel.activity.asyncio.create_subprocess_exec", side_effect=processes) as send:
            async with app.run_test() as pilot:
                with patch.object(Trama, "is_headless", False), \
                        patch("panel.activity.shutil.which", return_value="/usr/bin/notify-send"):
                    self.finish(app, lumbre)
                    app.observe(faro, "waiting")
                    self.finish(app, lumbre)
                    await pilot.pause()
                self.assertEqual(send.await_count, 3)
                for call in send.call_args_list:
                    self.assertNotIn(str(self.root), str(call))
                    self.assertNotIn("private conversation", str(call))
                self.assertEqual([c.args[0] for c in ding.call_args_list],
                                 ["complete", "message-new-instant", "complete"])
                processes[1].returncode = 0
                replies[1].set_result(b"default\n")
                await pilot.pause()
                self.assertEqual(app.project, faro.project)
                self.assertIsNone(app.agent)
                self.assertIn(faro.name, [a.name for a in app.pending_alerts()])
                await pilot.click("#agent-alert")
                processes[0].returncode = 0
                replies[0].set_result(b"default\n")
                await pilot.pause()
                self.assertEqual(app.project, faro.project)
                await pilot.press("escape")
                await pilot.pause(.2)
                self.assertEqual(app.project, lumbre.project)
                self.assertEqual(app.w("body").source, "# Lumbre")
                self.assertEqual(len(app.alerts), 3)
            processes[2].kill.assert_called_once()
            processes[2].wait.assert_awaited_once()
            self.assertFalse(app.desktop_tasks)
            self.assertFalse(app.deferred_alerts)

    async def test_new_question_behind_viewer_is_recorded_once(self):
        app = self.sample()
        agent = self.session("free1")
        async with app.run_test() as pilot:
            app.open_free_tab(agent)
            await pilot.pause()
            await pilot.click("#agent-alert")
            app.observe(agent, "waiting")
            app.draw_alerts()
            self.assertEqual(app.screen.query_one(OptionList).option_count, 1)
            await pilot.press("escape")
            self.assertFalse(app.pending_alerts())
            await pilot.click("#agent-alert")
            app.observe(agent, "waiting")
            app.draw_alerts()
            self.assertFalse(app.pending_alerts())
            await pilot.press("escape", "f1")
            self.assertEqual(app.pending_alerts(), [agent])
            self.assertEqual(len(app.alerts), 1)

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
                 patch.object(app, "show_alert") as notify:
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
                    self.assertEqual([c.args[1] for c in notify.call_args_list],
                                     ["Turno terminado", "Espera respuesta"])
                    self.assertIn("Turno listo", app.last['specs'][0].plain)
                    self.assertEqual(str(app.w("agent-alert").label), "🔔 2")
                    await pilot.press("f11")
                    self.assertEqual(app.agent, free)
                    self.assertTrue(app.active_page.free)
                    app.observe(free, "working")
                    app.poll()
                    await pilot.pause()
                    await pilot.press("f11")
                    self.assertEqual(app.agent, first)
                    self.assertEqual(app.current.title, "one")
                    self.assertIn("leer la especificación", str(app.w("leave").label))
                    self.assertEqual(str(app.w("agent-alert").label), "🔔 0")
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
                self.assertIn("🔔",str(app.w("agent-alert").label))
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
