"""Non-interactive client. Never import Textual or start another instance."""
import json
import os
from pathlib import Path
import socket
import stat
import sys

from .agent_protocol import Rejected, parse, response

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 256 * 1024


def guide(language):
    return ROOT / "panel" / "skills" / language / "trama" / "SKILL.md"


def private(path, kind, mode):
    info = path.lstat()
    if info.st_uid != os.getuid() or not kind(info.st_mode) or stat.S_IMODE(info.st_mode) != mode:
        raise Rejected("offline")


def build(argv, body=None):
    request = {"version": 1}
    match argv:
        case ["context" | "actions" as command]:
            request["command"] = command
        case ["status", ref]:
            request.update(command="status", id=ref)
        case ["run", action]:
            request.update(command="run", action=action, args=body)
        case ["schedule", "create"] if isinstance(body, dict) and "command" not in body:
            request.update(command="schedule.create", **body)
        case ["schedule", "list"]:
            request.update(command="schedule.list")
        case ["schedule", "show" | "cancel" as verb, ref]:
            request.update(command="schedule." + verb, id=ref)
        case _:
            raise Rejected("invalid", "command")
    parse(request)
    return request


def send(request):
    link = Path(os.environ["TRAMA_AGENT_LINK"])
    private(link.parent, stat.S_ISDIR, 0o700)
    private(link, stat.S_ISREG, 0o600)
    address, token = link.read_text().splitlines()
    path = Path(address)
    private(path.parent, stat.S_ISDIR, 0o700)
    private(path, stat.S_ISSOCK, 0o600)
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(10)
        sock.connect(address)
        packet = json.dumps([token, request]).encode()
        if len(packet) > LIMIT:
            raise Rejected("invalid", "args")
        sock.sendall(packet + b"\n")
        with sock.makefile("rb") as stream:
            return json.loads(stream.readline())


def main(argv):
    language = "en" if os.getenv("TRAMA_AGENT_LANGUAGE") == "en" else "es"
    try:
        if argv in ([], ["help"], ["--help"]):
            result = response("succeeded", {"help": guide(language).read_text()})
        else:
            body = None
            if argv[:1] == ["run"] or argv[:2] == ["schedule", "create"]:
                try:
                    raw = sys.stdin.buffer.read(LIMIT + 1)
                    if len(raw) > LIMIT:
                        raise Rejected("invalid", "args")
                    body = json.loads(raw)
                except (ValueError, RecursionError):
                    raise Rejected("invalid", "args") from None
            result = send(build(argv, body))
    except Rejected as exc:
        result = response("failed", error=exc.diagnostic(language))
    except (OSError, KeyError, ValueError, RecursionError):
        result = response("failed", error=Rejected("offline").diagnostic(language))
    print(json.dumps(result, ensure_ascii=True))
    return int(result["status"] == "failed")
