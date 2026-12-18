import json
import os
from pathlib import Path
import sqlite3
import subprocess
import shlex
import tempfile
import time
import unittest
from unittest.mock import patch

from panel import agy, history, repository as git
from panel.agents import Agent, Tmux
from panel.app import Trama
from panel.preferences import TOOLS
from panel.recent import Entry, merge_sessions
from panel.scenery import SCENES, load_scene, microcell, samples, composite
from rich.segment import Segment
from rich.style import Style
from textual.strip import Strip
from textual.widgets import Select


class SampleHistory:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "example folder"
        self.project.mkdir()
        env = patch.dict(os.environ, HOME=str(self.root), CODEX_HOME=str(self.root/'.codex'),
                         CODEX_SQLITE_HOME=str(self.root/'.codex'), CLAUDE_CONFIG_DIR=str(self.root/'.claude'),
                         PI_CODING_AGENT_SESSION_DIR=str(self.root/'.pi/agent/sessions'),
                         XDG_DATA_HOME=str(self.root/'data'), GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null')
        env.start()
        self.addCleanup(env.stop)
        git.configure(self.project,'Test','user@example.org')

    def log(self, name, rows, modified):
        path = self.root / name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(''.join(json.dumps(row)+'\n' for row in rows)+'{partial')
        os.utime(path, (modified,modified))
        return path

    def populate(self):
        cwd = str(self.project)
        self.log('.pi/agent/sessions/demo/test.jsonl', [
            dict(type='session',cwd=cwd,id='pi123',timestamp='2025-01-02T10:00:00Z'),
            dict(type='message',message={'role':'user','content':[{'type':'text','text':'Question'}]}),
            dict(type='session_info', name='Pi title')], 1700000003)
        self.log('.claude/projects/demo/test.jsonl', [
            dict(type='user',sessionId='abc123',cwd=cwd,message={'role':'user','content':'Claude title'})],1700000002)
        self.log('.claude/projects/demo/agent-worker.jsonl', [
            dict(type='user',sessionId='abc2',cwd=cwd,message={'role':'user','content':'Subtask'})],1700000010)
        f = self.log('.codex/sessions/2026/01/test.jsonl',[
            dict(type='session_meta',payload=dict(id='codex123',cwd=cwd))],1700000001)
        self.log('.codex/session_index.jsonl',[dict(id='codex123',thread_name='Codex title')],1700000001)
        db_path = self.root/'data/opencode/opencode.db'
        db_path.parent.mkdir(parents=True)
        conn=sqlite3.connect(db_path)
        conn.execute('CREATE TABLE session(id,title,directory,parent_id,time_updated,time_archived)')
        conn.execute("INSERT INTO session VALUES('ses_abc','OpenCode title',?,null,1700000004000,null)",(cwd,))
        conn.execute("INSERT INTO session VALUES('ses_sub','Hidden',?,'ses_abc',1700000005000,null)",(cwd,))
        conn.commit()
        conn.close()
        return f


class HistoryTests(SampleHistory, unittest.TestCase):
    def test_native_formats_and_order(self):
        f = self.populate()
        with patch('panel.history.installed',return_value=dict.fromkeys(('pi','claude','codex','opencode'),True)):
            items = history.discover()
            self.assertEqual([s.title for s in items], ['OpenCode title','Pi title','Claude title','Codex title'])
            self.assertTrue(all(s.cwd==self.project for s in items))
            conn=sqlite3.connect(self.root/'.codex/state_5.sqlite')
            conn.execute('CREATE TABLE threads(id,name,title,cwd,rollout_path,archived,source,created_at,updated_at)')
            conn.executemany("INSERT INTO threads VALUES(?,?,'title',?,?,?,'cli',1700000001,1700000008)",
                             [('codex123','New name',str(self.project),str(f),0),
                              ('archived','Old',str(self.project),str(f),1)])
            conn.commit()
            conn.close()
            self.assertEqual([s.title for s in history.discover()], ['New name','OpenCode title','Pi title','Claude title'])
        with patch('panel.history.installed',return_value={'pi':'pi','codex':None}):
            self.assertEqual([s.tool for s in history.discover()],['pi'])

    def test_exact_resumption(self):
        self.populate()
        mux=Tmux('unused')
        with patch('shutil.which',side_effect=lambda key:'/bin/'+key), patch.object(mux,'spawn') as spawn:
            for item in history.discover():
                mux.resume(item)
                cwd,argv = spawn.call_args.args
                self.assertEqual(cwd,self.project)
                self.assertEqual(argv[0],'/bin/'+item.tool)
                self.assertEqual(argv[-1],str(item.file) if item.tool=='pi' else item.identifier)
                self.assertIn({'codex':'resume','claude':'--resume','pi':'--session','opencode':'--session'}[item.tool],argv)
                self.assertFalse(any('title' in arg for arg in argv))

    def test_resume_uses_current_permissions_and_original_client(self):
        self.populate()
        app = Trama(self.root / "app")
        self.addCleanup(app.store.db.close)
        base = ["--no-daemon", "resume", "-C", str(self.project)]
        flags = {"codex": "--dangerously-bypass-approvals-and-sandbox",
                 "claude": "--dangerously-skip-permissions", "opencode": "--auto", "pi": ""}
        with patch.dict(os.environ, PATH=str(self.root)), patch.object(app, "open_project") as opened, \
                patch.object(app.mux, "sessions", return_value=set()), patch.object(app, "notify") as notify, \
                patch.object(app.mux, "spawn", side_effect=[f"new-{i}" for i in range(9)]) as spawn:
            for tool, flag in flags.items():
                cli = self.root / tool
                probe = {"codex": "resume --help", "pi": "--version"}.get(tool, "--help")
                help_text = "1.10.0" if tool == "pi" else f"{flag}\n  -r, --resume <id>\n  -s, --session <id>"
                cli.write_text(f'#!/bin/sh\n[ "$*" = "{probe}" ] || exit 1\necho "{help_text}"\n')
                cli.chmod(0o700)
            items = history.discover()
            self.assertEqual({item.tool for item in items}, set(flags))
            for item in items:
                tool = item.tool
                app.prefs.tool = "pi" if tool == "codex" else "codex"
                reference = {"codex": [item.identifier], "claude": ["--resume", item.identifier],
                             "opencode": ["--session", item.identifier], "pi": ["--session", str(item.file)]}[tool]
                for enabled in (True, False):
                    app.prefs.full_permissions = enabled
                    app.resume_recent(Entry(None, item))
                    expected = [str(self.root / tool)]
                    if tool == "codex":
                        expected.extend(base)
                        if not enabled:
                            expected.extend(["--sandbox", "workspace-write"])
                    if enabled and flags[tool]:
                        expected.append(flags[tool])
                    spawn.assert_called_with(self.project, expected + reference, openspec=False)
                    agent = opened.call_args.args[1]
                    self.assertEqual((agent.tool, agent.native), (tool, item.key))
            notify.assert_not_called()
            self.assertEqual(spawn.call_count, 8)
            # A client can advertise the option only on its initial command.
            (self.root / "codex").write_text('#!/bin/sh\n[ "$1" = --help ] && echo --dangerously-bypass-approvals-and-sandbox\n')
            codex = next(item for item in items if item.tool == "codex")
            app.prefs.full_permissions = True
            app.resume_recent(Entry(None, codex))
            self.assertEqual(spawn.call_args.args[1][-3:], ["--sandbox", "workspace-write", codex.identifier])
            notify.assert_called_once()
            self.assertIn("Codex", notify.call_args.args[0])

    def test_antigravity_status_line(self):
        app = Trama(self.root / "app")
        store = app.store
        self.addCleanup(store.db.close)
        cli = self.root / "agy"
        cli.write_text('#!/bin/sh\necho "  --settings  Session only" >&2\n')
        cli.chmod(0o700)
        self.enterContext(patch.dict(os.environ, PATH=str(self.root)))
        run = self.enterContext(patch.object(app.mux, "run"))
        names = []
        for ident in ("one", "two"):
            name = app.mux.start(self.project, "free", "", tool="agy")
            names.append(name)
            store.remember(name, self.project, "free", "", [], "agy")
            args = run.call_args.args
            settings = json.loads(args[args.index("--settings")+1])
            command = shlex.split(settings["statusLine"]["command"])
            self.assertIn(name, command)
            for cwd, value in [("/elsewhere", ident), (str(self.project), "--continue"),
                               (str(self.project), ""), (str(self.project), ident)]:
                data = dict(cwd=cwd, conversation_id=value, conversation_title="Título "+ident)
                subprocess.run(command, input=json.dumps(data), text=True, timeout=3, check=True)
                self.assertEqual(store.active({name})[0].native, "agy:"+ident if value == ident and
                                 cwd == str(self.project) else "")
        settings = self.root / ".gemini/antigravity-cli/settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text('{"statusLine":{"command":"personal"}}')
        self.assertFalse(agy.status_args(store.home, "test", self.project))
        before = settings.stat().st_mtime_ns
        store.db.execute("INSERT INTO agy_history VALUES ('--bad','/','bad',42)")
        store.db.execute("INSERT INTO agy_history VALUES ('bogus','relative','bad',42)")
        saved = history.discover(store=store.home)
        self.assertEqual([x.identifier for x in saved], ["two", "one"])
        self.assertEqual(settings.stat().st_mtime_ns, before)
        self.assertEqual(settings.read_text(), '{"statusLine":{"command":"personal"}}')
        entries = merge_sessions(store.active(names), saved, {})
        self.assertEqual([(e.live.name, e.saved.identifier) for e in entries],
                         [(names[1], "two"), (names[0], "one")])
        unknown = Agent("other", self.project, "free", "", "", "agy", started=1)
        self.assertEqual(len(merge_sessions([unknown], saved[:1], {})), 2)

    def test_antigravity_resume_permissions(self):
        warnings = []
        mux = Tmux("fake", warnings.append)
        item = history.Conversation("agy", "thread-7", self.project, "demo", 1)
        cli = self.root / "agy"
        flag = "--dangerously-skip-permissions"
        with patch.dict(os.environ, PATH=str(self.root)), patch.object(mux, "spawn") as spawn:
            for enabled, selector, extra in [(False, "--conversation", []), (True, "--continue", []),
                                             (True, "--conversation", [flag])]:
                cli.write_text(f'#!/bin/sh\necho "{flag}\n  {selector}" >&2\n')
                cli.chmod(0o700)
                mux.resume(item, full_permissions=enabled)
                spawn.assert_called_with(self.project, [str(cli), *extra, "--conversation", "thread-7"],
                                         openspec=False)
            self.assertEqual(warnings, ["Google Antigravity"])

    def test_live_and_saved_deduplicated(self):
        s = history.Conversation("pi","aaa",self.project,"PI",300,200)
        a = Agent("tx",self.project,"free","","[]","pi",started=199)
        shell = Agent("sh",self.project,"shell","","[]","shell")
        rows=merge_sessions([a,shell],[s],{})
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0].live,rows[0].saved),(a,s))

    def test_glass_respects_text_cells_and_click_metadata(self):
        style = Style(color="#ffffff", bgcolor="#001122", bold=True, meta={"option": 2})
        dots = [Segment(chr(0x2801+i), Style(color="#ffee55", bgcolor="#203040")) for i in range(8)]
        strip = Strip([Segment("👨‍👩‍👧‍👧e\u0301  ", style)])
        glass = composite(strip, dots, 2, 20)
        self.assertEqual(glass.cell_length, strip.cell_length)
        text, first, last = glass
        self.assertEqual(text.text, "👨‍👩‍👧‍👧e\u0301")
        self.assertEqual(text.style, style)
        self.assertEqual(first.text, dots[5].text)
        self.assertEqual(last.text, dots[6].text)
        self.assertEqual(first.style.meta["option"], 2)
        self.assertNotEqual(first.style.bgcolor, style.bgcolor)
        self.assertNotEqual(first.style.color, dots[5].style.color)

    def test_samples_preserve_individual_dots(self):
        for size, source, step in [(163,200,2), (43,100,4), (80,200,2), (19,100,4)]:
            indices = samples(size, source, step)
            self.assertEqual(len(indices), size*step)
            self.assertTrue(all(0 <= n < source for n in indices))
            for i in range(0,len(indices),step):
                self.assertEqual(len(set(indices[i:i+step])),step)

    def test_microdots(self):
        for path in SCENES:
            meta,_ = load_scene(path)
            self.assertEqual((meta["w"],meta["h"]),(200,100))
        dark,light=(5,"#222222","#112233"),(100,"#abcdef","#334455")
        for idx,bit in enumerate((1,8,2,16,4,32,64,128)):
            pixels=[dark]*8
            pixels[idx]=light
            self.assertEqual(microcell(pixels).text,chr(0x2800+bit))


class HistoryUI(SampleHistory,unittest.IsolatedAsyncioTestCase):
    async def test_dashboard_resize(self):
        app = Trama(self.root/'app')
        for i in range(5):
            folder = self.project / str(i)
            folder.mkdir()
            app.store.add(folder)
        with patch.object(app.mux, "sessions", return_value=set()), patch("panel.history.discover",return_value=[]):
            async with app.run_test(size=(163,43)) as pilot:
                for width,height in [(113,32), (80,24), (46,17), (32,15), (114,40), (163,43)]:
                    await pilot.resize_terminal(width,height)
                    await pilot.pause(.05)
                    box = app.w('library').region
                    bounds = app.w('dashboard').region
                    self.assertLessEqual(abs(box.center[0] - bounds.center[0]), .5)
                    self.assertLessEqual(abs(box.center[1] - bounds.center[1]), .5)
                    self.assertTrue(bounds.contains_region(box))
                    for component in ("add", "clone", "projects", "no-recent"):
                        region = app.w(component).region
                        self.assertTrue(box.contains_region(region))
                        self.assertGreaterEqual(region.height, 3)
                with patch.object(app.store, 'catalog') as scan:
                    app.refresh_layout()
                    scan.assert_not_called()
                await pilot.click("#projects", offset=(2,1))
                self.assertEqual(app.project, app.projects[0])

    async def test_history_filter_and_resume_active(self):
        self.populate()
        app=Trama(self.root/'app')
        app.store.add(self.project)
        app.store.remember("tx",self.project,"free","",[],"pi",native='pi:pi123')
        with patch.object(app.mux,'sessions',return_value={'tx'}), patch.object(app.mux,'resume') as resume, \
                patch.object(app.mux,'frame',return_value='0 0 0 0 0\n'), \
                patch('panel.history.installed',return_value=dict.fromkeys(('pi','claude','codex','opencode'),True)):
            async with app.run_test(size=(148,38)) as pilot:
                await pilot.pause(.3)
                self.assertEqual(len(app.recent),4)
                self.assertEqual(app.recent[0].live.name,'tx')
                self.assertFalse(any(t.free for t in app.pages))  # No tab record from older versions.
                self.assertGreater(app.w('recent').region.y,app.w('projects').region.bottom)
                self.assertLessEqual(abs(app.w('library').region.center[0] - app.size.width/2), 1)
                await pilot.click('#history-filter')
                self.assertEqual([e.tool for e in app.recent],['codex'])
                await pilot.resize_terminal(80,24)
                await pilot.pause()
                self.assertLessEqual(app.w('recent').region.bottom,23)
                app.history_filter=""
                app.poll()
                await pilot.pause()
                app.prefs.full_permissions = True
                await pilot.click('#recent',offset=(2,1))
                await pilot.pause()
                self.assertEqual(app.agent.name,'tx')
                self.assertEqual(app.store.free_tabs(), {"tx"})
                app.prefs.full_permissions = False
                app.resume_recent(Entry(None, next(item for item in app.saved if item.tool == "pi")))
                self.assertEqual(app.agent.name, "tx")
                resume.assert_not_called()

    @unittest.skipUnless(os.getenv('TRAMA_TEST_TMUX'),'requiere sockets de tmux')
    async def test_resume_in_tmux(self):
        self.populate()
        fake=self.root/'codex'
        fake.write_text('#!/bin/sh\npwd > resumed-path\nprintf "%s\\n" "$@" > resumed-args\ncat\n')
        fake.chmod(0o700)
        with patch.dict(os.environ,PATH=str(self.root)+":"+os.environ['PATH']), \
                patch('panel.history.installed',return_value={'codex':str(fake)}):
            app=Trama(self.root/'app')
            self.addCleanup(app.mux.run,'kill-server',optional=True)
            async with app.run_test(size=(98,30)) as pilot:
                await pilot.pause(.3)
                await pilot.press("s","enter")
                await pilot.pause(.25)
                self.assertIsNone(app.project)
                self.assertTrue(app.active_page.free)
                self.assertEqual(app.agent.native,"codex:codex123")
                self.assertEqual((self.project/'resumed-path').read_text().strip(),str(self.project))
                self.assertEqual((self.project/'resumed-args').read_text().splitlines()[-1],"codex123")
                self.assertFalse((self.project/'openspec').exists())
                await pilot.press("f1")
                await pilot.pause(.25)
                self.assertEqual(len(app.recent),1)
                await pilot.press("s","enter")
                self.assertEqual(len(app.mux.sessions()),1)
                name = app.agent.name
                await pilot.press("ctrl+w", "f3")
                await pilot.pause(.3)
                found = next(e for e in app.screen.entries if e.saved and e.saved.key == "codex:codex123")
                self.assertIsNone(found.live)
                await pilot.press("escape")
                app.resume_recent(found)
                self.assertNotEqual(app.agent.name, name)
                self.assertEqual(app.agent.native, "codex:codex123")


class SearchHistoryTests(SampleHistory, unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(os.getenv("TRAMA_TEST_TMUX"), "tmux")
    async def test_antigravity_f3_exact_thread(self):
        tree = self.root / "work tree"
        target = tree / "openspec/changes/demo"
        target.mkdir(parents=True)
        (target / "tasks.md").write_text("- [ ] Demo")
        cli = self.root / "agy"
        log = self.root / "args"
        cli.write_text(f"""#!/bin/sh
if [ "$1" = --help ]; then
    echo '  --conversation
  --dangerously-skip-permissions' >&2
    exit 0
fi
echo "$PWD $*" >> "{log}"
echo "Thread unavailable" >&2
exit 1
""")
        cli.chmod(0o700)
        self.enterContext(patch.dict(os.environ, PATH=f"{self.root}:/usr/bin"))
        app = Trama(self.root / "app")
        self.addCleanup(app.mux.run, "kill-server", optional=True)
        app.free_root = self.project
        branch = git.Branch("spec/demo", tree, tree, "changes/demo", ())
        app.store.save_branch(self.project, branch)
        app.store.db.execute("INSERT INTO agy_history VALUES ('exact',?,'Example',100)", (str(tree),))
        app.prefs.tool = "codex"
        app.prefs.full_permissions = True
        async with app.run_test(size=(120, 35)) as pilot:
            await pilot.press("f3")
            await pilot.pause(.3)
            app.focused.value = "antigravity exact"
            await pilot.pause()
            entry, = app.screen.matches
            await pilot.press("enter")
            await pilot.pause(.3)
            name = app.agent.name
            self.assertEqual(app.agent.key, branch.key)
            self.assertIn("Thread unavailable", app.mux.frame(name, None))
            self.assertNotIn(name, app.control.channel.links)
            self.assertEqual(log.read_text().splitlines(),
                             [f"{tree} --dangerously-skip-permissions --conversation exact"])
            app.mux.close(name)
            tree.rename(self.root / "removed")
            app.prefs.full_permissions = False
            app.resume_recent(entry)
            await pilot.pause(.3)
            self.assertTrue(app.active_page.free)
            self.assertNotIn(app.agent.name, app.control.channel.links)
            self.assertEqual(log.read_text().splitlines()[1:], [f"{self.project} --conversation exact"])
            app.mux.close(app.agent.name)
            with patch("panel.agents.shutil.which", return_value=None), patch.object(app, "notify") as notify:
                app.resume_recent(entry)
                self.assertIn("Google Antigravity", notify.call_args.args[0])
                self.assertEqual(notify.call_args.kwargs["severity"], "error")
            self.assertEqual(len(log.read_text().splitlines()), 2)

    async def test_antigravity_search_and_live_resume(self):
        self.populate()
        app = Trama(self.root / "app")
        self.enterContext(patch("panel.history.installed", return_value=dict.fromkeys(TOOLS, True)))
        app.store.remember("live", self.project, "free", "", [], "agy", "agy:id31")
        for i in range(32):
            app.store.db.execute("INSERT INTO agy_history VALUES (?,?,?,?)",
                                 (f"id{i}", str(self.project), f"Árbol {i}", 1800000000+i))
        active = {"live"}
        with patch.object(app.mux, "sessions", return_value=active), patch.object(app.mux, "resume") as resume, \
                patch.object(app, "resume_live") as focus:
            async with app.run_test(size=(128, 38)) as pilot:
                await pilot.pause(.4)
                app.history_filter = "agy"
                app.render_history()
                self.assertEqual(len(app.recent), history.LIMIT)
                self.assertEqual(app.recent[0].key, "live")
                self.assertNotIn("agy:id0", [e.key for e in app.recent])
                await pilot.press("f3")
                await pilot.pause(.3)
                app.focused.value = "antigravity arbol id0"
                await pilot.pause()
                self.assertEqual([e.key for e in app.screen.matches], ["agy:id0"])
                app.focused.value = "antigravity id31"
                await pilot.pause()
                self.assertEqual([e.key for e in app.screen.matches], ["live"])
                await pilot.press("enter")
                self.assertEqual(focus.call_args.args[0].name, "live")
                resume.assert_not_called()

    async def test_full_history_and_filter(self):
        self.populate()
        for i in range(67):
            self.log(f'.claude/projects/demo/thread-{i}.jsonl', [
                dict(type='user',sessionId=f'claude{i}',cwd=str(self.project),
                     message={'role':'user','content':'Diseñar índice antiguo' if i == 0 else f'Task {i}'})],
                1700000100+i)
        with patch("panel.history.installed",return_value=dict.fromkeys(('pi','claude','codex','opencode'),True)):
            app=Trama(self.root/'app')
            async with app.run_test(size=(128,38)) as pilot:
                await pilot.pause(.3)
                self.assertNotIn('claude:claude0', [entry.key for entry in app.recent])
                await pilot.click('#show-history')
                await pilot.pause(.3)
                self.assertEqual(len(app.screen.matches),71)
                self.assertEqual(app.focused.id,'session-search')
                app.focused.value = 'claude indice'
                await pilot.pause()
                self.assertEqual([x.key for x in app.screen.matches],['claude:claude0'])
                app.focused.value = 'no-such-session'
                await pilot.pause()
                self.assertTrue(app.screen.query_one('#session-empty').display)
                await pilot.press("enter","escape")
                self.assertTrue(app.at_home)

    async def test_resume_in_branch_then_missing_spec_and_missing_folder(self):
        from panel.history import Conversation
        app=Trama(self.root/'app')
        app.store.add(self.project)
        path=self.project/'openspec/changes/cambio-especial'
        path.mkdir(parents=True)
        (path/'tasks.md').write_text('- [ ] First')
        git.git(self.project,'add','.')
        git.git(self.project,'commit','-qm','Initial')
        branch = git.create_branch(self.project,app.store.home)
        app.store.save_branch(self.project,branch)
        feature = branch.folder/'openspec/changes/facturacion'
        feature.mkdir()
        (feature/'tasks.md').write_text('- [ ] Invoice')
        active=set()
        records=[Conversation('codex','aaa',branch.folder,'Export',1700000000),
                 Conversation('pi','bbb',self.root/'gone','Lost',1700000001,file=path/'tasks.md')]
        def resume(saved, openspec, *, full_permissions):
            name = 'new-'+str(launch.call_count)+'-'+saved.identifier
            active.add(name)
            return name
        with patch.object(app.mux,'sessions',side_effect=lambda:active), \
             patch.object(app.mux,'frame',return_value='0 0 0 0 0\n'), \
             patch.object(app.mux,'resume',side_effect=resume) as launch, \
             patch("panel.preferences.installed", return_value=dict.fromkeys(TOOLS, True)), \
             patch('panel.history.discover',return_value=records):
            async with app.run_test(size=(128,38)) as pilot:
                with patch("panel.preferences.installed", return_value={"pi": True, "codex": True}):
                    await pilot.press("f9")
                    for field in ("tool", "planning-tool", "development-tool", "conflict-tool"):
                        app.screen.query_one("#pick-" + field).value = "pi"
                    app.screen.query_one("#full-permissions").value = True
                    await pilot.click("#save-settings")
                await pilot.press("f3")
                await pilot.pause(.25)
                app.focused.value='facturacion'
                await pilot.pause()
                self.assertEqual(len(app.screen.matches),1)
                await pilot.press("enter")
                self.assertEqual(app.project,self.project)
                self.assertEqual(app.current.title,'facturacion')
                self.assertEqual(app.current.key,branch.key)
                self.assertTrue(launch.call_args.kwargs['openspec'])
                self.assertTrue(launch.call_args.kwargs['full_permissions'])
                self.assertEqual(launch.call_args.args[0], records[0])
                self.assertEqual(app.agent.tool, "codex")
                await pilot.press('f1')
                active.clear()
                feature.rename(branch.folder/'removed')
                await pilot.press("f3")
                await pilot.pause(.25)
                app.focused.value='Export'
                await pilot.pause()
                await pilot.click('#session-results',offset=(2,0))
                self.assertTrue(app.active_page.free)
                self.assertFalse(launch.call_args.kwargs['openspec'])
                self.assertEqual(app.agent.native,'codex:aaa')
                await pilot.press("ctrl+n")
                app.screen.query_one(Select).value = "opencode"
                active.add("free-opencode")
                with patch.object(app.mux, "start", return_value="free-opencode"):
                    await pilot.press("enter")
                self.assertEqual(app.agent.tool, "opencode")
                await pilot.press('f3')
                await pilot.pause(.25)
                app.focused.value='Lost'
                await pilot.pause()
                await pilot.press('enter')
                self.assertTrue(app.active_page.free)
                self.assertEqual(launch.call_args.args[0].cwd,app.free_root)
                self.assertEqual((launch.call_args.args[0].tool, app.agent.tool), ("pi", "pi"))
                await pilot.press("ctrl+n")
                self.assertEqual(app.screen.query_one(Select).value, "opencode")
                self.assertEqual(app.store.projects(),[self.project])
