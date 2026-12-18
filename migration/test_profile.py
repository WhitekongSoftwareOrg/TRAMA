import json
import sys
import unittest

from migration.reference import ROOT, profile


class Compatibility(unittest.TestCase):
    def test_previous_profile(self):
        with profile() as (home, run):
            expected = run(sys.executable, "-c", """
import json, os
from pathlib import Path
from panel.agents import Store
from panel.preferences import Preferences
root = Path(os.environ["XDG_DATA_HOME"]) / "trama"
store = Store(root)
a, b = [str(Path.cwd() / n) for n in ("alpha", "beta")]
for p in (a, b):
    store.add(p)
store.db.execute("INSERT INTO agents(name,project,tool) VALUES ('session',?,'pi')", (a,))
store.db.execute("INSERT INTO branches(name,project,folder) VALUES ('feature',?,?)", (a,b))
store.db.execute("INSERT INTO jobs VALUES ('job','once','example',?,'pi','2020',NULL,NULL)", (a,))
store.db.execute("INSERT INTO job_attempts VALUES ('job','2020','2020','2020',42,NULL,NULL)")
prefs = Preferences(language="en", tool="pi", shell_layout="bottom", font_size=16)
prefs.save(root)
print(json.dumps([str(root),store.server,list(map(str,store.projects())),vars(prefs),[["session",a,"pi",b]]]))
store.db.close()
""")
            def files():
                return {p.name: (p.stat().st_mode, p.read_bytes())
                        for p in (home / "data/trama").iterdir()}
            before = files()
            for _ in range(2):
                result = run(ROOT / "target/debug/examples/inspect")
                self.assertEqual(json.loads(result), json.loads(expected))
                self.assertEqual(files(), before)
