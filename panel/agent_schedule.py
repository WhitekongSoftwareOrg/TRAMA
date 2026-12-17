"""One-shot UI operations owned by one live process and one authorization."""
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import sqlite3

from .agent_channel import process
from .agent_protocol import ACTIONS, identifier, parse, Rejected, response
from .preferences import PALETTES


def utc():
    return datetime.now(timezone.utc)


def iso(value):
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def scope(link):
    return digest([link.phase, str(link.project), str(link.folder), link.key])


class Schedule:
    def __init__(self, control):
        self.control = control
        self.db = control.app.store.db
        self.instance = control.channel.instance
        self.clock = utc
        self.pid = os.getpid()
        self.stamp = process(self.pid)[1]

    def rows(self, sql, values):
        cursor = self.db.cursor()
        cursor.row_factory = sqlite3.Row
        return cursor.execute("SELECT * FROM scheduled_actions WHERE " + sql, values).fetchall()

    @staticmethod
    def describe(row):
        return dict(id=row["id"], status=row["state"], at=row["due"], action=row["action"],
                    instance=row["instance"], keep_open=True, result=json.loads(row["result"] or "null"))

    def command(self, link, command, request):
        owner = link.session, scope(link)
        if command == "schedule.list":
            rows = self.rows("owner=? AND scope=? ORDER BY due", owner)
            return response("succeeded", [self.describe(row) for row in rows])
        if command == "schedule.create":
            ref = self.create(link, owner, request)
        else:
            ref = request["id"]
        if command == "schedule.cancel":
            self.db.execute("""UPDATE scheduled_actions SET state='cancelled', result=?
                WHERE id=? AND owner=? AND scope=? AND instance=? AND generation=? AND state='pending'""",
                (json.dumps({"reason": "cancelled"}), ref, *owner, self.instance, link.generation))
        rows = self.rows("id=? AND owner=? AND scope=?", (ref, *owner))
        if not rows:
            raise Rejected("target", "id")
        data = self.describe(rows[0])
        if command == "schedule.cancel" and data["status"] != "cancelled":
            raise Rejected("unavailable")
        return response("succeeded", data, target={"instance": data["instance"]})

    def create(self, link, owner, request):
        key, at, name, args = (request[k] for k in ("key", "at", "action", "args"))
        if not ACTIONS[name].schedule or "decision" in args:
            raise Rejected("schedule")
        if not re.fullmatch(r"[\w.-]{1,96}", key) or re.search("secret|password|token|credential|bearer", key, re.I):
            raise Rejected("invalid", "key")
        try:
            if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d{1,6})?)?(Z|[+-]\d\d:[0-5]\d)", at):
                raise ValueError
            due = iso(datetime.fromisoformat(at))
        except (ValueError, OverflowError):
            raise Rejected("time", "at") from None
        payload = json.dumps(args, sort_keys=True)
        existing = self.rows("owner=? AND scope=? AND dedup=?", (*owner, digest(key)))
        if existing:
            row = existing[0]
            if (row["due"], row["action"], row["args"]) != (due, name, payload):
                raise Rejected("conflict", "key")
            return row["id"]
        if due <= iso(self.clock()):
            raise Rejected("time", "at")
        tab, _ = self.control.prepare(link, name, args)
        if name == "theme.set" and args["theme"] not in PALETTES:
            raise Rejected("theme", "theme")
        if name == "document.open":
            item = next(i for i in self.control.catalog(link, tab) if i.key == args["entry"])
            root = self.control.app.store.branches(tab.path)[item.branch].folder if item.branch else tab.path
            if (args["document"] not in dict(item.available(root))
                    or args.get("origin", item.origin(root)) != item.origin(root)):
                raise Rejected("target", "document")
        destination = self.destination(tab, args)
        ref = identifier()
        self.db.execute("""INSERT INTO scheduled_actions
            (id,instance,pid,stamp,owner,scope,generation,dedup,due,action,args,destination)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (ref, self.instance, self.pid, self.stamp, *owner, link.generation, digest(key), due, name, payload, destination))
        return ref

    def destination(self, tab, args):
        if not tab:
            return ""
        identity = [tab.id, str(tab.path), tab.session if tab.free else ""]
        if tab.path:
            root = tab.path
            if args.get("entry", "").startswith("branch/"):
                branch = self.control.app.store.branches(root).get(args["entry"][7:])
                if not branch:
                    raise Rejected("target", "entry")
                root = branch.folder
            try:
                info = root.stat()
                identity.extend([str(root.resolve()), info.st_dev, info.st_ino])
            except OSError:
                raise Rejected("target", "tab") from None
        return digest(identity)

    def retire(self, condition, values, reason):
        self.db.execute(f"""UPDATE scheduled_actions SET
            state=CASE WHEN state='running' THEN 'unknown' ELSE 'cancelled' END, result=?
            WHERE state IN ('pending','running','awaiting_user') AND {condition}""",
            (json.dumps({"reason": reason}), *values))

    def recover(self):
        for instance, pid, stamp in self.db.execute("""SELECT DISTINCT instance,pid,stamp FROM scheduled_actions
                WHERE state IN ('pending','running','awaiting_user')""").fetchall():
            try:
                alive = process(pid)[1] == stamp
            except ProcessLookupError:
                alive = False
            except FileNotFoundError:
                alive = False
            except OSError:
                continue
            if not alive:
                self.retire("instance=?", (instance,), "interrupted")

    def record(self, link, value):
        state = value["status"]
        data = value.get("data") or value.get("error")
        self.db.execute("""UPDATE scheduled_actions SET state=?, result=?
            WHERE id=? AND instance=? AND generation=? AND state IN ('running','awaiting_user')""",
            ("running" if state == "pending" else state, json.dumps(data), value["id"], self.instance, link.generation))

    async def tick(self):
        due = self.rows("instance=? AND state='pending' AND due<=? ORDER BY due", (self.instance, iso(self.clock())))
        for row in due:
            claimed = self.db.execute("""UPDATE scheduled_actions SET state='running'
                WHERE id=? AND instance=? AND state='pending'""", (row["id"], self.instance))
            if not claimed.rowcount:
                continue
            pair = self.control.channel.links.get(row["owner"])
            try:
                if not pair or pair[1].generation != row["generation"] or scope(pair[1]) != row["scope"]:
                    raise Rejected("denied")
                link = pair[1]
                self.control.verify(link)
                name, args = row["action"], json.loads(row["args"])
                parse(dict(version=1, command="run", action=name, args=args))
                if not ACTIONS[name].schedule:
                    raise Rejected("schedule")
                tab, _ = self.control.prepare(link, name, args)
                if self.destination(tab, args) != row["destination"]:
                    raise Rejected("changed")
                await self.control.dispatch(link, name, args, row["id"])
            except (Rejected, ValueError, OSError) as exc:
                code = exc.code if isinstance(exc, Rejected) else "failed"
                self.db.execute("""UPDATE scheduled_actions SET state='failed', result=?
                    WHERE id=? AND state='running'""", (json.dumps({"code": code}), row["id"]))
