"""Small detached OpenSpec completion watcher. Runs only while a development is pending."""
import fcntl
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time


def archives(folder):
    archive = Path(folder) / "openspec/changes/archive"
    try:
        return {p.name for p in archive.iterdir() if p.is_dir() and not p.name.startswith(".")}
    except OSError:
        return set()


def finished_change(folder, key, before):
    # A previous archive of the same name must not count as a new completion.
    added = archives(folder) - set(json.loads(before))
    names = {re.sub(r"^\d{4}-\d{2}-\d{2}-", "", name) for name in added}
    if key.startswith("changes/"):
        names &= {key.partition("/")[2]}
    if len(names) == 1:
        name = names.pop()
        if not (Path(folder) / "openspec/changes" / name).is_dir():
            return name
    return ""


def chime(name="complete"):
    sound = Path("/usr/share/sounds/freedesktop/stereo") / (name + ".oga")
    if sound.exists():
        for command in ("pw-play", "paplay"):
            player = shutil.which(command)
            if player:
                try:
                    if not subprocess.run([player, sound], timeout=4).returncode:
                        return
                except (OSError, subprocess.TimeoutExpired):
                    continue


def check(db, sessions, *, audible=True):
    pending = False
    for session, folder, key, before in db.execute(
            "SELECT name,folder,spec,prior FROM developments WHERE finished IS NULL").fetchall():
        name = finished_change(folder, key, before)
        if name:
            result = db.execute("UPDATE developments SET finished=? WHERE name=? AND finished IS NULL",
                                (name, session))
            if result.rowcount and audible:
                chime()
        elif session not in sessions:
            db.execute("DELETE FROM developments WHERE name=? AND finished IS NULL", (session,))
        else:
            pending = True
    return pending


def watch(home, server, audible):
    with (home / "completion.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        db = sqlite3.connect(home / "trama.db", isolation_level=None)
        while home.is_dir():
            try:
                result = subprocess.run(["tmux", "-L", server, "list-panes", "-a", "-F",
                                         "#{session_name} #{pane_dead}"], capture_output=True, timeout=4)
            except subprocess.TimeoutExpired:
                continue
            live = {row[:-2] for row in result.stdout.decode(errors="replace").splitlines() if row.endswith(" 0")}
            if not check(db, live, audible=audible):
                break
            time.sleep(1)
        db.close()


if __name__ == "__main__":
    watch(Path(sys.argv[1]), sys.argv[2], sys.argv[3] == "sound")
