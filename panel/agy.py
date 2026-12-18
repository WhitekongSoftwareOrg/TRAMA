"""Per-session Antigravity status line. Also invoked directly with Python -I."""
import json
from pathlib import Path
import re
import shlex
import sqlite3
import sys
import time


def status_args(home, name, cwd):
    # A missing or unreadable customization must never be replaced by accident.
    settings = Path.home() / ".gemini/antigravity-cli/settings.json"
    try:
        with settings.open("rb") as stream:
            data = json.loads(stream.read(262145))
        if not isinstance(data, dict) or "statusLine" in data:
            return []
    except FileNotFoundError:
        pass
    except (OSError, ValueError, RecursionError):
        return []
    command = shlex.join([sys.executable, "-I", str(Path(__file__).resolve()),
                          str(home / "trama.db"), name, str(cwd.resolve())])
    return ["--settings", json.dumps({"statusLine": {
        "type": "command", "command": command, "stack_with_default": True}})]


def capture(database, name, folder, data):
    if not isinstance(data, dict) or data.get("cwd") != folder:
        return
    ident = data.get("conversation_id")
    if not isinstance(ident, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,150}", ident):
        return
    title = data.get("conversation_title")
    title = title[:256] if isinstance(title, str) else ""
    # Only update the run named by this invocation, never a neighbour in the same folder.
    with sqlite3.connect(Path(database).as_uri() + "?mode=rw", uri=True, timeout=.2) as db:
        cursor = db.execute("""UPDATE agent_runs SET native=? WHERE name=?
            AND EXISTS (SELECT 1 FROM agents WHERE name=? AND tool='agy')""",
            ("agy:" + ident, name, name))
        if cursor.rowcount:
            db.execute("""INSERT OR REPLACE INTO agy_history VALUES (?,?,?,?)""",
                       (ident, folder, title, time.time()))


if __name__ == "__main__":
    try:
        capture(*sys.argv[1:], json.loads(sys.stdin.buffer.read(65537)))
    except (OSError, ValueError, TypeError, RecursionError, sqlite3.Error):
        pass  # The optional status line must not interrupt the TUI.
