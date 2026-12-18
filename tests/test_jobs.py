import json
import subprocess
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

from panel import jobs
from panel.agents import Store


class JobFixture:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = self.connect()
        self.agent = self.root / "codex"
        self.agent.write_text("#!/bin/sh\nexit 0\n")
        self.agent.chmod(0o755)
        self.enterContext(patch.dict(os.environ, PATH=f"{self.root}:/usr/bin", XDG_DATA_HOME=tmp.name))
        self.start = datetime(2030, 1, 1, 10, tzinfo=UTC)
        self.data = dict(name="Revisar pruebas", instructions="--literal $(pwd)",
                         directory=tmp.name, start="2030-01-01T11:00:00+01:00", mode="once")

    def stop_server(self, mux):
        mux.run("kill-server", optional=True)
        self.assertFalse(mux.sessions())

    def connect(self):
        store = Store(self.root / "trama")
        self.addCleanup(store.db.close)
        return store

    def create(self, **changes):
        with patch.object(jobs, "ensure_scheduler"), patch.object(
                jobs, "now", return_value=self.start - timedelta(minutes=1)):
            return jobs.schedule_job(self.store, self.data | changes)


class JobTests(JobFixture, unittest.TestCase):
    def test_upgrade(self):
        self.store.add(self.root)
        self.store.remember("cx-test", self.root, "free", "", [])
        self.store.db.executescript("DROP TABLE job_attempts; DROP TABLE jobs;")
        upgraded = self.connect()
        for key in ("first", "second"):
            upgraded.db.execute("INSERT INTO jobs VALUES (?, 'test','x','/','codex',?,NULL,?)",
                                (key, self.start.isoformat(), self.start.isoformat()))
        reopened = self.connect()
        self.assertEqual(reopened.projects(), [self.root])
        self.assertEqual(reopened.active({"cx-test"})[0].project, self.root)
        self.assertEqual(reopened.db.execute("SELECT id FROM jobs ORDER BY id").fetchall(),
                         [("first",), ("second",)])

    def test_validation(self):
        for changes in ({}, dict(mode="periodic", interval_seconds=900)):
            self.assertEqual(self.create(**changes)["next_run"], self.start.isoformat())
        for changes in [dict(name=" "), dict(instructions=""), dict(directory="."),
                        dict(directory="/missing"), dict(agent="unknown"), dict(agent="agy"), dict(start="bad"), dict(start="2030-01-01T10:00+01:70"),
                        dict(start="2030-01-01T10:00"), dict(start="2001-01-01T00:00Z"),
                        dict(mode="periodic"), dict(mode="cron"), dict(interval_seconds=1),
                        *(dict(mode="periodic", interval_seconds=i) for i in [True, 1.5, 0, -1])]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.create(**changes)
        self.assertEqual(self.store.db.execute("SELECT count(*) FROM jobs").fetchone()[0], 2)

    def test_turns(self):
        for minute, expected in [(0, 0), (15, 15), (30, 30), (37, 30)]:
            self.assertEqual(jobs.turns(self.start, 900, self.start.replace(minute=minute)),
                             (self.start.replace(minute=expected), self.start.replace(minute=expected+15)))
        before = datetime(2030, 3, 31, 0, 45, tzinfo=UTC)
        after = jobs.turns(before, 900, before)[1]
        madrid = ZoneInfo("Europe/Madrid")
        self.assertEqual([d.astimezone(madrid).hour for d in (before, after)], [1, 3])

    def test_reserve(self):
        key = self.create()["id"]
        other = self.connect()
        self.assertIsNone(jobs.reserve(other, self.start - timedelta(seconds=1)))
        self.assertEqual(jobs.reserve(self.store, self.start)["id"], key)
        self.assertIsNone(jobs.reserve(other, self.start))
        self.create(mode="periodic", interval_seconds=900)
        job = jobs.reserve(other, self.start)
        self.assertIsNone(jobs.reserve(self.store, self.start.replace(minute=15)))
        jobs.finish(other, job, self.start.replace(minute=18))
        self.assertIsNone(jobs.reserve(self.store, self.start.replace(minute=19)))
        self.assertEqual(jobs.reserve(other, self.start.replace(minute=30))["id"], job["id"])

    def test_live_and_reused_pid(self):
        key = self.create(mode="periodic", interval_seconds=900)["id"]
        jobs.reserve(self.store, self.start)
        other = self.connect()
        jobs.tick(other, {}, self.start.replace(minute=16))
        self.assertEqual(other.db.execute("SELECT next_run FROM jobs").fetchone()[0],
                         self.start.replace(minute=30).isoformat())
        self.assertEqual(other.db.execute("SELECT finished FROM job_attempts").fetchone(), (None,))
        other.db.execute("UPDATE job_attempts SET process_start='previous boot'")
        jobs.tick(other, {}, self.start.replace(minute=17))
        self.assertEqual(other.db.execute("SELECT job_id,error FROM job_attempts").fetchall(),
                         [(key, "interrupted")])

    def test_execution(self):
        self.enterContext(patch.dict(os.environ, TRAMA_AGENT_LINK="private", TRAMA_CLI="cli"))
        self.agent.write_text('#!/bin/sh\n[ -z "$TRAMA_AGENT_LINK$TRAMA_CLI" ] || exit 9\npwd > log\nprintf "%s\\n" "$@" >> log\nexit 7\n')
        self.create()
        folder = self.root / "gone"
        folder.mkdir()
        self.create(directory=str(folder))
        folder.rmdir()
        running = {}
        jobs.tick(self.store, running, self.start)
        for process in running.values():
            process.wait(timeout=3)
        jobs.tick(self.store, running, self.start)
        self.assertEqual((self.root / "log").read_text().splitlines(),
                         [str(self.root), "exec", "--skip-git-repo-check", "--", self.data["instructions"]])
        self.assertCountEqual(self.store.db.execute("SELECT error FROM job_attempts").fetchall(),
                              [("directory",), ("exit 7",)])

    def test_once_and_periodic(self):
        self.agent.write_text('#!/bin/sh\necho "$@" >> log\n[ ! -f fail ]\n')
        single = self.create()["id"]
        recurring = self.create(name="Generar informe", mode="periodic", interval_seconds=900)["id"]
        running = {}
        for minute, end in [(0, 3), (15, 16), (30, 32)]:
            if minute == 15:
                (self.root / "fail").touch()
            else:
                (self.root / "fail").unlink(missing_ok=True)
            jobs.tick(self.store, running, self.start.replace(minute=minute))
            self.assertEqual(set(running), {recurring} if minute else {single, recurring})
            for process in running.values():
                process.wait(timeout=3)
            jobs.tick(self.store, running, self.start.replace(minute=end))
            self.assertFalse(running)
        results = self.store.db.execute("SELECT error FROM job_attempts WHERE job_id=? ORDER BY due",
                                        (recurring,)).fetchall()
        self.assertEqual(results, [(None,), ("exit 1",), (None,)])
        self.assertEqual(self.store.db.execute("SELECT next_run FROM jobs WHERE id=?", (single,)).fetchone(),
                         (None,))

    def test_recovery_and_series(self):
        self.agent.write_text('#!/bin/sh\necho "$@" >> log\n')
        self.create()
        key = self.create(name="Generar informe", mode="periodic", interval_seconds=900)["id"]
        running = {}
        for minute in [37, 45, 60]:
            instant = self.start + timedelta(minutes=minute)
            jobs.tick(self.store, running, instant)
            for process in running.values():
                process.wait(timeout=3)
            jobs.tick(self.store, running, instant)
            if minute == 37:
                self.assertEqual(self.store.db.execute("SELECT next_run FROM jobs WHERE id=?", (key,)).fetchone(),
                                 (self.start.replace(minute=45).isoformat(),))
        self.assertEqual(len((self.root / "log").read_text().splitlines()), 4)
        self.assertEqual(self.store.db.execute("SELECT due FROM job_attempts WHERE job_id=? ORDER BY due",
                                               (key,)).fetchall(),
                         [((self.start + timedelta(minutes=i)).isoformat(),) for i in [30, 45, 60]])

    def test_no_scheduler(self):
        with patch.object(jobs.Tmux, "run", return_value=""), self.assertRaises(RuntimeError):
            jobs.schedule_job(self.store, self.data)
        self.assertFalse(self.store.db.execute("SELECT id FROM jobs").fetchall())


@unittest.skipUnless(os.getenv("TRAMA_TEST_TMUX"), "isolated tmux")
class SchedulerTests(JobFixture, unittest.IsolatedAsyncioTestCase):
    async def test_close_reopen(self):
        import asyncio
        from panel.app import Trama
        mux = jobs.Tmux(self.store.server)
        self.addCleanup(self.stop_server, mux)
        self.agent.write_text("#!/bin/sh\necho ran >> log\n")
        app = Trama(self.store.home)
        async with app.run_test() as pilot:
            jobs.schedule_job(self.store, self.data | dict(start=(jobs.now()+timedelta(seconds=2)).isoformat()))
            await pilot.press("f10")
        self.assertIn("scheduler", mux.sessions())
        for _ in range(60):
            if (self.root / "log").exists():
                break
            await asyncio.sleep(.1)
        self.assertTrue((self.root / "log").exists())
        mux.close("scheduler")
        with patch.object(jobs, "ensure_scheduler"):
            for _ in range(2):
                jobs.schedule_job(self.store, self.data)
        self.store.db.execute("UPDATE jobs SET start='2020-01-01T10:00:00+00:00', next_run='2020-01-01T10:00:00+00:00' WHERE next_run IS NOT NULL")
        jobs.reserve(self.store, jobs.now())
        self.store.db.execute("UPDATE job_attempts SET pid=99999999 WHERE finished IS NULL")
        async with Trama(self.store.home).run_test() as pilot:
            await pilot.pause(.8)
            self.assertIn("scheduler", mux.sessions())
            self.assertEqual((self.root / "log").read_text(), "ran\nran\n")
            self.assertIn(("interrupted",), self.store.db.execute("SELECT error FROM job_attempts").fetchall())


@unittest.skipUnless(os.getenv("TRAMA_TEST_TMUX"), "isolated tmux")
class ToolTests(JobFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.addCleanup(self.stop_server, jobs.Tmux(self.store.server))
        self.launcher = Path(__file__).resolve().parents[1] / "trama"

    def check_inputs(self, call):
        for changes, valid in [({}, True), (dict(mode="periodic", interval_seconds=1800), True),
                               (dict(start="bad"), False), (dict(start="2030-01-01T10:00+01:70"), False), (dict(mode="periodic"), False),
                               (dict(instructions=""), False), (dict(agent="missing"), False)]:
            before = self.store.db.execute("SELECT id FROM jobs").fetchall()
            result = call(self.data | changes, valid)
            after = self.store.db.execute("SELECT id FROM jobs").fetchall()
            if valid:
                self.assertEqual(result["next_run"], self.start.isoformat())
                self.assertEqual(result["mode"], changes.get("mode", "once"))
                self.assertCountEqual(after, before + [(result["id"],)])
            else:
                self.assertTrue(result["error"])
                self.assertEqual(before, after)

    def test_cli(self):
        def call(data, valid):
            p = subprocess.run([self.launcher, "jobs", "create"], cwd=self.root, input=json.dumps(data),
                               text=True, capture_output=True, timeout=8)
            self.assertEqual(p.returncode, int(not valid), p.stderr)
            return json.loads(p.stdout)
        self.check_inputs(call)

    def test_mcp(self):
        with subprocess.Popen([self.launcher, "mcp"], cwd=self.root, text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as client:
            def request(method, **params):
                print(json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=params)),
                      file=client.stdin, flush=True)
                return json.loads(client.stdout.readline())["result"]

            self.assertIn("tools", request("initialize", protocolVersion="2025-06-18")["capabilities"])
            print('{"jsonrpc":"2.0","method":"notifications/initialized"}', file=client.stdin)
            self.assertEqual(request("tools/list")["tools"][0]["name"], "schedule_job")

            def call(data, valid):
                result = request("tools/call", name="schedule_job", arguments=data)
                self.assertEqual(result["isError"], not valid)
                return json.loads(result["content"][0]["text"])
            self.check_inputs(call)

    def test_documented_skill_cli_example(self):
        example = (self.launcher.parent / "README.md").read_text().split("## Programar tareas locales")[1]
        command = example.split("```bash\n")[1].split("\n")[0]
        with patch.dict(os.environ, PATH=f"{self.launcher.parent}:{os.environ['PATH']}"):
            reply = json.loads(subprocess.check_output(["bash", "-ec", command], cwd=self.root))
        self.assertEqual(self.store.db.execute("SELECT id, directory FROM jobs").fetchall(),
                         [(reply["id"], str(self.root))])


class JobsUI(JobFixture, unittest.IsolatedAsyncioTestCase):
    async def test_list(self):
        from panel.app import Trama
        app = Trama(self.store.home)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.press("alt+j")

            def listing():
                return app.w("job-list").content.plain

            self.assertIn("No hay tareas", listing())
            first = self.create()
            self.create(name="Generar informe", mode="periodic", interval_seconds=900)
            await pilot.pause(1.1)
            self.assertIn("Programada", listing())
            await pilot.press(*"PRUE")
            self.assertIn(first["id"], listing())
            self.assertNotIn("Generar informe", listing())
            await pilot.press("f1", "alt+j")
            search = app.w("job-search")
            self.assertEqual(search.value, "PRUE")
            search.value = first["id"].upper()
            await pilot.pause()
            self.assertIn("Revisar pruebas", listing())
            search.value = "missing"
            await pilot.pause()
            self.assertIn("Sin coincidencias", listing())
            search.value = ""
            attempts = [jobs.reserve(self.store, self.start) for _ in range(2)]
            app.poll()
            self.assertEqual(listing().count("En ejecución"), 2)
            for job in attempts:
                jobs.finish(self.store, job, self.start, "exit 7")
            app.poll()
            self.assertEqual(listing().count("Fallida"), 2)
            self.assertIn("Programada", listing())
            self.assertIn("15 min", listing())
            app.prefs.language = "en"
            app.poll()
            self.assertEqual(listing().count("Failed"), 2)
            self.assertIn("Scheduled", listing())
            self.assertIn("Last result", listing())
            self.assertEqual(str(app.w("schedule").label), "Schedule task")

    @unittest.skipUnless(os.getenv("TRAMA_TEST_TMUX"), "isolated tmux")
    async def test_conversation(self):
        from panel.app import Trama
        from panel.preferences import Preferences
        mux = jobs.Tmux(self.store.server)
        self.addCleanup(self.stop_server, mux)
        for language, tool in [("es", "codex"), ("es", "agy"), ("en", "claude")]:
            cli = self.root / tool
            cli.write_text("""#!/bin/sh
if [ "$1" = --help ]; then echo --dangerously-skip-permissions; exit; fi
printf '%s\\n' "$@" > "$XDG_DATA_HOME/prompt"
read -r task
echo When?
read -r date
if [ "$date" = complete ]; then
    "$PWD/trama" jobs create < "$XDG_DATA_HOME/request" > "$XDG_DATA_HOME/reply"
fi
read -r done
""")
            cli.chmod(0o755)
            Preferences(tool=tool, language=language, free_tool="pi",
                        full_permissions=tool == "claude").save(self.store.home)
            app = Trama(self.store.home)
            async with app.run_test(size=(120, 32)) as pilot:
                if language == "es":
                    await pilot.press("alt+j", "tab", "enter")
                else:
                    await pilot.click("#jobs")
                    await pilot.click("#schedule")
                await pilot.pause(.3)
                self.assertEqual(app.agent.tool, tool)
                self.assertIs(app.focused, app.terminal)
                self.assertEqual(app.prefs.free_tool, "pi")
                prompt = (self.root / "prompt").read_text()
                if tool == "agy":
                    self.assertTrue(prompt.startswith("--prompt-interactive\n"))
                self.assertIn("Espera" if language == "es" else "Wait", prompt)
                self.assertIn(str(app.free_root / "trama"), prompt)
                mux.send(app.agent.name, "Revisa las pruebas", literal=True)
                mux.send(app.agent.name, "Enter")
                await pilot.pause(.15)
                self.assertFalse(self.store.db.execute("SELECT id FROM jobs").fetchall())
                if language == "en":
                    self.assertIn("--dangerously-skip-permissions", prompt)
                    (self.root / "request").write_text(json.dumps(self.data | dict(
                        mode="periodic", interval_seconds=900)))
                    mux.send(app.agent.name, "complete", literal=True)
                    mux.send(app.agent.name, "Enter")
                    await pilot.pause(1)
                    reply = json.loads((self.root / "reply").read_text())
                await pilot.press("ctrl+w", "alt+j")
                if language == "en":
                    self.assertIn(reply["id"], app.w("job-list").content.plain)
                else:
                    self.assertFalse(self.store.db.execute("SELECT id FROM jobs").fetchall())
                cli.unlink()
                self.assertTrue(app.active_page.jobs)
                await pilot.pause(.3)
                with patch.object(app, "notify") as notify, patch("panel.agents.shutil.which", return_value=None):
                    await pilot.click("#schedule")
                    self.assertIn("not installed" if language == "en" else "no instalado",
                                  notify.call_args.args[0])
