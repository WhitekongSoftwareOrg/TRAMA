from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time
import unittest

from migration.reference import ROOT


class Scheduler(unittest.TestCase):
    def test_create(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT, prefix=".job-")))
        data = home / "data"
        server = "trama-" + hashlib.sha256(os.fsencode(data / "trama")).hexdigest()[:12]
        env = dict(HOME=str(home), PATH=f"{home}:/usr/bin", XDG_DATA_HOME=str(data),
                   LANG="C.UTF-8", TRAMA_MUX_DIR=str(home), SHELL="/bin/sh",
                   LD_LIBRARY_PATH=os.getenv("LD_LIBRARY_PATH", ""))
        self.addCleanup(subprocess.run, [ROOT / "target/debug/trama", "--mux-ctl", server, "kill-server"], env=env)
        provider = home / "pi"
        provider.write_text('#!/bin/sh\nprintf "%s\\n" "$@" >> log\n')
        provider.chmod(0o700)
        now = datetime.now(timezone.utc)
        record = dict(agent="pi", instructions="literal $(pwd)", name="test", directory=str(home),
                      start=(now + timedelta(seconds=2)).isoformat(), mode="once")
        def call(args, body, code=0):
            p = subprocess.run([ROOT / "target/debug/trama", *args], input=json.dumps(body) + "\n",
                               text=True, env=env, cwd=home, capture_output=True, timeout=8)
            self.assertEqual(p.returncode, code, p.stdout + p.stderr)
            return json.loads(p.stdout)
        self.assertIn("error", call(["jobs", "create"], record | {"start": "bad"}, 1))
        once = call(["jobs", "create"], record)
        self.assertEqual(once["next_run"], record["start"])
        req = dict(jsonrpc="2.0", id=1, method="tools/call",
                   params=dict(name="schedule_job", arguments=record | dict(mode="periodic",
                               interval_seconds=900, start=(now + timedelta(days=1)).isoformat())))
        result = call(["mcp"], req)["result"]
        self.assertFalse(result["isError"])
        deadline = time.monotonic() + 6
        with closing(sqlite3.connect(data / "trama/trama.db")) as db:
            while time.monotonic() < deadline:
                if db.execute("SELECT finished FROM job_attempts WHERE finished IS NOT NULL").fetchone():
                    break
                time.sleep(.1)
            self.assertEqual(db.execute("SELECT next_run FROM jobs WHERE id=?", (once["id"],)).fetchone(), (None,))
            self.assertEqual(db.execute("SELECT count(*) FROM jobs").fetchone(), (2,))
            self.assertEqual(db.execute("SELECT count(*) FROM job_attempts").fetchone(), (1,))
        self.assertEqual((home / "log").read_text().splitlines(), ["-p", "--", "literal $(pwd)"])
