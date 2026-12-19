import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import unittest

from panel.agent_protocol import ACTIONS, ERRORS
from migration.reference import ROOT


class Client(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT)))
        self.env = dict(HOME=str(self.home), PYTHONPATH=str(ROOT),
                        LD_LIBRARY_PATH=os.getenv("LD_LIBRARY_PATH", ""))
        self.binary = ROOT / "target/debug/trama"

    def test_schemas(self):
        protocol = json.loads((ROOT / "crates/trama/src/protocol.json").read_text())
        expected = {k: v.schema() for k, v in ACTIONS.items()}
        expected["services.request_stop"] = dict(type="object", required=["service"],
                                                 additionalProperties=False,
                                                 properties={"service": {"type": "string"}})
        self.assertEqual(protocol["actions"], expected)
        policy = protocol["policy"]["services.request_stop"]
        self.assertTrue(policy["review"] and policy["restricted"])
        self.assertFalse(policy["local"] or policy["schedule"])
        self.assertTrue(protocol["policy"]["services.stop"]["local"])
        self.assertEqual(protocol["errors"], json.loads(json.dumps(ERRORS)))

    def test_cli(self):
        for language in ("es", "en"):
            self.env["TRAMA_AGENT_LANGUAGE"] = language
            for args, body in [(["help"], ""), (["context"], ""), (["run", "unknown"], "{}"),
                               (["run", "tab.open"], "{}"), (["run", "terminal.input"], "{}"),
                               (["schedule", "create"], "{}"), (["schedule", "list"], ""),
                               (["run", "theme.list"], "{"), (["run", "services.stop"], "{}")]:
                results = []
                for cmd in ([sys.executable, "-m", "panel"], [self.binary]):
                    p = subprocess.run([*cmd, "agent", *args], input=body, text=True, env=self.env,
                                       capture_output=True, cwd=self.home, timeout=5)
                    self.assertFalse(p.stderr, p.stderr)
                    self.assertEqual(len(p.stdout.splitlines()), 1)
                    response = json.loads(p.stdout)
                    self.assertRegex(response.pop("id"), r"^[0-9a-f]{32}$")
                    results.append((p.returncode, response))
                self.assertEqual(*results)
        self.assertFalse((self.home / ".local").exists())

    def test_offline_actions(self):
        # El rechazo sin vínculo cubre el transporte, no acredita el efecto de cada acción.
        for language in ("es", "en"):
            env = self.env | {"TRAMA_AGENT_LANGUAGE": language}
            for name in ACTIONS:
                with self.subTest(language=language, action=name):
                    results = []
                    for cmd in ([sys.executable, "-m", "panel"], [self.binary]):
                        p = subprocess.run([*cmd, "agent", "run", name], input="{}", env=env,
                                           text=True, capture_output=True, timeout=5, cwd=self.home)
                        data = json.loads(p.stdout)
                        self.assertRegex(data.pop("id"), r"^[0-9a-f]{32}$")
                        results.append((p.returncode, p.stderr, data))
                    self.assertEqual(*results)
                    self.assertEqual(results[0][0], 1)
        self.assertFalse((self.home / ".local").exists())

    def test_review(self):
        address = self.home / "socket"
        link = self.home / "link"
        self.env["TRAMA_AGENT_LINK"] = str(link)
        server = self.enterContext(socket.socket(socket.AF_UNIX))
        server.bind(str(address))
        server.settimeout(4)
        server.listen()
        address.chmod(0o600)
        link.write_text(f"{address}\nfake\n")
        link.chmod(0o600)
        packets = []
        def receive():
            with server.accept()[0] as peer:
                packets.append(json.loads(peer.makefile("rb").readline()))
                peer.sendall(b'{"version":1,"id":"test","status":"awaiting_user","target":"t1"}\n')
        thread = threading.Thread(target=receive)
        thread.start()
        p = subprocess.run([self.binary, "agent", "run", "tab.close"], input='{"tab":"t1"}',
                           env=self.env, cwd=self.home, text=True, capture_output=True, timeout=6)
        thread.join()
        self.assertEqual(p.returncode, 0)
        self.assertEqual(json.loads(p.stdout)["status"], "awaiting_user")
        self.assertEqual(packets, [["fake", dict(version=1, command="run", action="tab.close",
                                                args={"tab": "t1"})]])
        link.chmod(0o644)
        p = subprocess.run([self.binary, "agent", "actions"], env=self.env, cwd=self.home,
                           text=True, capture_output=True, timeout=3)
        self.assertEqual(p.returncode, 1)
        self.assertEqual(json.loads(p.stdout)["error"]["code"], "offline")
