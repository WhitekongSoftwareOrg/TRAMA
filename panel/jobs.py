"""Local schedules. All persisted instants are ISO timestamps in UTC."""
from datetime import UTC, datetime, timedelta
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import uuid

from .agents import Store, Tmux
from .preferences import Preferences

COMMANDS = {"codex": ["exec", "--skip-git-repo-check", "--"], "claude": ["-p", "--"],
            "pi": ["-p", "--"], "opencode": ["run", "--"]}


def now():
    return datetime.now(UTC)


def accessible(directory):
    return (os.path.isabs(directory) and os.path.isdir(directory)
            and os.access(directory, os.R_OK | os.X_OK))


def schedule_job(store, data):
    if not isinstance(data, dict):
        raise ValueError("JSON object required")
    for field in ("name", "instructions", "directory", "start", "mode"):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip() or "\0" in value:
            raise ValueError(field)
    if not accessible(data["directory"]):
        raise ValueError("directory")
    agent = data["agent"] if "agent" in data else Preferences.load(store.home, fallback=False).tool
    if not isinstance(agent, str) or agent not in COMMANDS or not shutil.which(agent):
        raise ValueError("agent")
    try:
        if not re.search(r"(?:Z|[+-](?:[01]\d|2[0-3])(?::?[0-5]\d)?)$", data["start"]):
            raise ValueError
        start = datetime.fromisoformat(data["start"])
        if start.tzinfo is None or start <= now():
            raise ValueError
        start = start.astimezone(UTC)
    except (ValueError, OverflowError):
        raise ValueError("start (future ISO 8601 with UTC offset)") from None
    interval = data.get("interval_seconds")
    if data["mode"] == "periodic":
        if type(interval) is not int or interval <= 0:
            raise ValueError("interval_seconds")
        try:
            start + timedelta(seconds=interval)
        except OverflowError:
            raise ValueError("interval_seconds") from None
    elif data["mode"] != "once":
        raise ValueError("mode")
    elif "interval_seconds" in data:
        raise ValueError("interval_seconds")
    ensure_scheduler(store)
    key = uuid.uuid4().hex
    stamp = start.isoformat()
    store.db.execute("INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?)",
                     (key, data["name"], data["instructions"], data["directory"], agent,
                      stamp, interval, stamp))
    return dict(id=key, mode=data["mode"], next_run=stamp)


def turns(start, interval, instant):
    if interval is None:
        return start, None
    step = timedelta(seconds=interval)
    due = start + ((instant - start) // step) * step
    return due, due + step


def rows(store, sql, args=()):
    cursor = store.db.cursor()
    cursor.row_factory = sqlite3.Row
    return cursor.execute(sql, args)


def process_start(pid):
    """Distinguish a live Linux process from a zombie or a reused PID after restart."""
    try:
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        # The command in parentheses can contain spaces and closing parentheses.
        fields = Path(f"/proc/{pid}/stat").read_bytes().rsplit(b") ", 1)[1].split()
        if fields[0] != b"Z":
            return boot + ":" + fields[19].decode()
    except (OSError, IndexError):
        return None


def reserve(store, instant):
    """Advance the calendar and claim one due job under the same write lock."""
    stamp = instant.isoformat()
    query = """SELECT * FROM jobs WHERE next_run <= ?
               AND NOT EXISTS (SELECT 1 FROM job_attempts WHERE job_id=jobs.id AND finished IS NULL)
               ORDER BY next_run LIMIT 1"""
    if not store.db.execute(query, (stamp,)).fetchone():
        return None
    with store.db as db:
        db.execute("BEGIN IMMEDIATE")
        job = rows(store, query, (stamp,)).fetchone()
        if job is None:
            return None
        due, following = turns(datetime.fromisoformat(job["start"]), job["interval_seconds"], instant)
        db.execute("INSERT INTO job_attempts VALUES (?,?,?,NULL,?,?,NULL)",
                   (job["id"], due.isoformat(), stamp, os.getpid(), process_start(os.getpid())))
        db.execute("UPDATE jobs SET next_run=? WHERE id=?",
                   (following and following.isoformat(), job["id"]))
        return job


def finish(store, job, instant, error=None):
    with store.db as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("UPDATE job_attempts SET finished=?, error=? WHERE job_id=? AND finished IS NULL",
                   (instant.isoformat(), error, job["id"]))
        if job["interval_seconds"]:
            _, following = turns(datetime.fromisoformat(job["start"]), job["interval_seconds"], instant)
            db.execute("UPDATE jobs SET next_run=max(next_run,?) WHERE id=?",
                       (following.isoformat(), job["id"]))


def launch(store, job, instant):
    if not accessible(job["directory"]):
        finish(store, job, instant, "directory")
        return
    try:
        process = subprocess.Popen([job["agent"], *COMMANDS[job["agent"]], job["instructions"]],
                                   env={k: v for k, v in os.environ.items()
                                        if not k.startswith("TRAMA_AGENT_") and k != "TRAMA_CLI"},
                                   cwd=job["directory"], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        finish(store, job, instant, "agent")
        return
    store.db.execute("UPDATE job_attempts SET pid=?, process_start=? WHERE job_id=? AND finished IS NULL",
                     (process.pid, process_start(process.pid), job["id"]))
    return process


def tick(store, running, instant):
    for job in rows(store, """SELECT jobs.*, pid, process_start FROM jobs JOIN job_attempts ON id=job_id
                              WHERE finished IS NULL""").fetchall():
        key = job["id"]
        process = running.get(key)
        if process:
            code = process.poll()
            if code is not None:
                finish(store, job, instant, f"exit {code}" if code else None)
                del running[key]
                continue
        elif not job["process_start"] or process_start(job["pid"]) != job["process_start"]:
            finish(store, job, instant, "interrupted")
            continue
        # A long run can span several ticks. The displayed next turn must stay in the future.
        if job["next_run"] and job["next_run"] <= instant.isoformat():
            _, following = turns(datetime.fromisoformat(job["start"]), job["interval_seconds"], instant)
            store.db.execute("UPDATE jobs SET next_run=? WHERE id=? AND next_run=?",
                             (following.isoformat(), key, job["next_run"]))
    while job := reserve(store, instant):
        process = launch(store, job, instant)
        if process:
            running[job["id"]] = process


def ensure_scheduler(store):
    mux = Tmux(store.server)
    if "scheduler" not in mux.sessions():
        # A concurrent creator may win the tmux session name. Both wait for readiness.
        mux.run("new-session", "-d", "-s", "scheduler", "-c", str(Path(__file__).resolve().parents[1]),
                "/usr/bin/env", f"PATH={os.environ['PATH']}", sys.executable, "-m", "panel.jobs",
                str(store.home), optional=True)
    for _ in range(60):
        if mux.run("show-options", "-qv", "-t", "scheduler", "@ready", optional=True).strip() == "1":
            return
        if "scheduler" not in mux.sessions():
            break
        time.sleep(.05)
    raise RuntimeError("tmux scheduler unavailable")


def recover(store):
    if store.db.execute("""SELECT 1 FROM jobs WHERE next_run IS NOT NULL
                           UNION ALL SELECT 1 FROM job_attempts WHERE finished IS NULL LIMIT 1""").fetchone():
        ensure_scheduler(store)


if __name__ == "__main__":
    store = Store(Path(sys.argv[1]))
    running = {}
    Tmux(store.server).run("set-option", "-t", "scheduler", "@ready", "1")
    while True:
        try:
            tick(store, running, now())
        except sqlite3.OperationalError:
            time.sleep(1)
        time.sleep(.25)
