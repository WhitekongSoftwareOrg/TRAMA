"""Non-graphical JSON and MCP stdio entry points."""
import json
import sqlite3
import subprocess
import sys

from .jobs import COMMANDS, Store, schedule_job


def create(home, data):
    try:
        store = Store(home)
        try:
            return schedule_job(store, data)
        finally:
            store.db.close()
    except ValueError as exc:
        return {"error": str(exc)}
    except (OSError, sqlite3.Error, RuntimeError, subprocess.SubprocessError):
        return {"error": "Local storage or tmux scheduler unavailable"}


def main(home, args):
    if args == ["mcp"]:
        serve(home)
        return 0
    if args != ["jobs", "create"]:
        result = {"error": "Expected jobs create or mcp"}
    else:
        try:
            result = create(home, json.load(sys.stdin))
        except ValueError:
            result = {"error": "Invalid JSON"}
    print(json.dumps(result))
    return int("error" in result)


TOOL = {
    "name": "schedule_job",
    "description": "Schedule one local agent task. Start must be in the future with UTC offset.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "name": {"type": "string"}, "instructions": {"type": "string"},
            "directory": {"type": "string", "description": "Absolute local directory"},
            "agent": {"type": "string", "enum": list(COMMANDS)},
            "mode": {"type": "string", "enum": ["once", "periodic"]},
            "start": {"type": "string", "format": "date-time"},
            "interval_seconds": {"type": "integer", "minimum": 1, "description": "Required only for periodic"},
        },
        "required": ["name", "instructions", "directory", "mode", "start"],
    },
}


def dispatch(home, method, params):
    if method == "initialize":
        version = params.get("protocolVersion")
        if version not in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"):
            version = "2025-11-25"
        return {"protocolVersion": version, "capabilities": {"tools": {}},
                "serverInfo": {"name": "trama", "version": "0.1.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        if params.get("name") != TOOL["name"]:
            raise ValueError
        result = create(home, params.get("arguments"))
        return {"content": [{"type": "text", "text": json.dumps(result)}],
                "isError": "error" in result}


def serve(home):
    for line in sys.stdin:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or request.get("jsonrpc") != "2.0" or "method" not in request:
                reply["error"] = {"code": -32600, "message": "Invalid request"}
            elif "id" not in request:
                continue
            else:
                reply["id"] = request["id"]
                params = request.get("params", {})
                if not isinstance(params, dict):
                    raise ValueError
                result = dispatch(home, request["method"], params)
                if result is None:
                    reply["error"] = {"code": -32601, "message": "Method not found"}
                else:
                    reply["result"] = result
        except json.JSONDecodeError:
            reply["error"] = {"code": -32700, "message": "Parse error"}
        except ValueError:
            reply["error"] = {"code": -32602, "message": "Invalid params"}
        print(json.dumps(reply), flush=True)
