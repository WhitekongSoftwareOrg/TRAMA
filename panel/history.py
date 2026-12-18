"""Read recent local conversations without starting agents or indexing transcripts."""
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sqlite3

from .preferences import installed

LIMIT = 30
READ_ERRORS = (OSError, sqlite3.Error, ValueError, TypeError, OverflowError)


@dataclass(frozen=True)
class Conversation:
    tool: str
    identifier: str
    cwd: Path
    title: str
    updated: float
    created: float = 0
    file: Path | None = None

    @property
    def key(self):
        return self.tool + ":" + self.identifier

    @property
    def arguments(self):
        if self.tool == "codex":
            return [self.identifier]
        if self.tool == "claude":
            return ["--resume", self.identifier]
        if self.tool == "pi":
            return ["--session", str(self.file)]
        if self.tool == "opencode":
            return ["--session", self.identifier]
        if self.tool == "agy" and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,150}", self.identifier):
            return ["--conversation", self.identifier]
        raise ValueError(self.tool)


def timestamp(value):
    if not value:
        return 0
    if isinstance(value, str) and not value.isnumeric():
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    n = float(value)
    return n / 1000 if n > 10**11 else n


def label(value):
    if not isinstance(value, str):
        return ""
    # No control characters, terminal escapes or multi-line prompt dumps.
    return " ".join("".join(c if c.isprintable() else " " for c in value[:256]).split())[:120]


def record(tool, session, cwd, title, updated, created=0, file=None):
    if not isinstance(session, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,150}", session):
        return None
    if not isinstance(cwd, str) or not os.path.isabs(cwd):
        return None
    updated = timestamp(updated)
    datetime.fromtimestamp(updated)  # Reject corrupt dates before rendering.
    return Conversation(tool, session, Path(cwd), label(title) or Path(cwd).name or session[:8],
                        updated, timestamp(created), file)


def sqlite_history(tool, path, *, full=False):
    codex = tool == "codex"
    table = "threads" if codex else "session"
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=.1)) as db:
        cols = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
        if not cols:
            raise ValueError(table)
        names = ("id", "cwd", "title", "name", "source", "rollout_path", "updated_at", "created_at",
                 "recency_at", "directory", "time_updated", "time_created")
        fields = ",".join(key for key in names if key in cols)
        filters = [cond for col,cond in (("archived","archived=0"), ("parent_id","parent_id IS NULL"),
                   ("time_archived","time_archived IS NULL"), ("agent_role","agent_role IS NULL"))
                   if col in cols]
        where = " WHERE " + " AND ".join(filters) if filters else ""
        order = "updated_at" if codex else "time_updated"
        db.row_factory = sqlite3.Row
        limit = "" if full else " LIMIT 200"
        rows = db.execute(f"SELECT {fields} FROM {table}{where} ORDER BY {order} DESC{limit}")
        count = 0
        for row in rows:
            data = dict(row)
            if str(data.get("source","")).startswith(("{", "subagent")):
                continue
            try:
                file = Path(data["rollout_path"]) if data.get("rollout_path") else None
                if file and not file.is_file():
                    continue
                item = record(tool, data.get("id"), data.get("cwd") or data.get("directory"),
                              data.get("name") or data.get("title"), data.get("recency_at") or data[order],
                              data.get("created_at") or data.get("time_created"), file)
            except READ_ERRORS:
                continue
            if item:
                yield item
                count += 1
                if not full and count >= LIMIT:
                    break


def metadata(path):
    # Limit the read even for multi-megabyte conversations. Titles may be
    # appended at the end by Pi and Claude Code.
    with path.open("rb") as f:
        start = f.read(65536)
        end = f.seek(0, 2)
        tail = b""
        if end > len(start):
            f.seek(max(len(start), end - 16384))
            tail = f.read()
    for line in (start + (b"\n" if end > 81920 else b"") + tail).splitlines():
        try:
            row = json.loads(line)
            if isinstance(row, dict):
                yield row
        except (ValueError, RecursionError):
            continue


def message_title(message):
    if not isinstance(message, dict) or message.get("role") != "user":
        return ""
    content = message.get("content")
    if isinstance(content, list):
        content = next((p.get("text") for p in content if isinstance(p, dict) and p.get("type") == "text"), "")
    return label(content)


def from_log(path, tool, mtime, index):
    cwd = ident = title = first = created = None
    for row in metadata(path):
        kind = row.get("type")
        if tool == "codex":
            data = row.get("payload")
            if not isinstance(data, dict):
                continue
            if kind == "session_meta":
                if isinstance(data.get("source"), dict):
                    return
                ident, cwd, created = data.get("id"), data.get("cwd"), data.get("timestamp")
                title = index.get(ident)
            elif kind == "event_msg" and data.get("type") == "user_message":
                first = first or label(data.get("message"))
        elif tool == "pi":
            if kind == "session":
                ident, cwd, created = row.get("id"), row.get("cwd"), row.get("timestamp")
            elif kind == "session_info":
                title = row.get("name") or title
            elif kind == "message":
                first = first or message_title(row.get("message"))
        elif tool == "claude":
            if row.get("isSidechain"):
                return
            cwd = cwd or row.get("cwd")
            created = created or row.get("timestamp")
            ident = ident or row.get("sessionId")
            title = row.get("customTitle") or title or row.get("summary") or row.get("aiTitle")
            if kind == "user" and not row.get("isMeta"):
                first = first or message_title(row.get("message"))
        elif tool == "opencode":
            if row.get("parentID"):
                return
            when = row.get("time") or {}
            if not isinstance(when, dict) or when.get("archived"):
                return
            return record(tool, row.get("id"), row.get("directory"), row.get("title"),
                          when.get("updated") or mtime, when.get("created"), path)
    return record(tool, ident, cwd, title or first, mtime, created, path)


def logs(tool, root, pattern, index=None, *, full=False):
    paths = []
    for path in root.glob(pattern):
        try:
            if path.is_file() and not path.is_symlink() and not path.name.startswith("agent-"):
                paths.append((path.stat().st_mtime, path))
        except OSError:
            continue
    for mtime, path in sorted(paths, reverse=True)[:None if full else LIMIT*2]:
        try:
            item = from_log(path, tool, mtime, index or {})
            if item:
                yield item
        except READ_ERRORS:
            continue


def agy_sessions(store, full):
    database = store / "trama.db"
    if not database.is_file():
        return
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=.1)) as db:
        limit = "" if full else " LIMIT 200"
        count = 0
        for row in db.execute("SELECT id,cwd,title,updated FROM agy_history ORDER BY updated DESC" + limit):
            try:
                item = record("agy", *row)
                if item and "\0" not in row[1] and (full or item.cwd.is_dir()):
                    yield item
                    count += 1
                    if not full and count >= LIMIT:
                        break
            except READ_ERRORS:
                continue


def local_sessions(tool, *, full=False, store=None):
    home = Path.home()
    if tool == "agy":
        yield from agy_sessions(store or Path(os.getenv("XDG_DATA_HOME", home/".local/share"))/"trama", full)
    elif tool == "pi":
        root = Path(os.getenv("PI_CODING_AGENT_DIR", home/".pi/agent"))
        directory = Path(os.getenv("PI_CODING_AGENT_SESSION_DIR", root/"sessions"))
        yield from logs(tool, directory, "**/*.jsonl", full=full)
    elif tool == "claude":
        root = Path(os.getenv("CLAUDE_CONFIG_DIR", home/".claude"))
        yield from logs(tool, root/"projects", "*/*.jsonl", full=full)
    elif tool == "codex":
        root = Path(os.getenv("CODEX_HOME", home/".codex"))
        db_root = Path(os.getenv("CODEX_SQLITE_HOME", root))
        for db in sorted(db_root.glob("state_*.sqlite"), key=lambda p:p.stat().st_mtime, reverse=True):
            try:
                yield from sqlite_history(tool,db,full=full)
                return
            except READ_ERRORS:
                continue
        index = {}
        if (root/"session_index.jsonl").is_file():
            index = {r["id"]:r.get("thread_name") for r in metadata(root/"session_index.jsonl")
                     if isinstance(r.get("id"),str)}
        yield from logs(tool,root/"sessions","**/*.jsonl",index,full=full)
    elif tool == "opencode":
        root = Path(os.getenv("XDG_DATA_HOME", home/".local/share"))/"opencode"
        if (root/"opencode.db").is_file():
            try:
                yield from sqlite_history(tool,root/"opencode.db",full=full)
                return
            except READ_ERRORS:
                pass
        yield from logs(tool,root/"storage/session","*/*.json",full=full)


def discover(*, full=False, store=None):
    result = {}
    for tool, executable in installed().items():
        if not executable and not full:
            continue
        try:
            for item in local_sessions(tool, full=full, store=store):
                if not full and not item.cwd.is_dir():
                    continue
                if item.key not in result or item.updated > result[item.key].updated:
                    result[item.key] = item
        except READ_ERRORS:
            continue
    return sorted(result.values(),key=lambda item:item.updated,reverse=True)
