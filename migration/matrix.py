"""Inventario reproducible de la referencia. Ejecutar desde la raíz con -m."""
import argparse
from collections import Counter
import ast
import hashlib
import json
from pathlib import Path
import subprocess

from panel.agent_protocol import ACTIONS, LOCAL_ONLY

MIGRATION = "migrar-trama-a-escritorio-rust"
VIEWS = ("escritorio",)


def openspec(*args):
    return json.loads(subprocess.check_output(["openspec", *args, "--json"]))


def inventory():
    specs = openspec("list", "--specs")["specs"]
    baseline = {}
    for spec in specs:
        cap = spec["id"]
        requirements = openspec("show", cap, "--type", "spec")["requirements"]
        if len(requirements) != spec["requirementCount"]:
            raise ValueError(cap)
        for req in requirements:
            baseline[cap, req["name"]] = req
    counts = len(specs), sum(len(req["scenarios"]) for req in baseline.values())
    if counts != (25, 536):
        raise ValueError(f"Revisar la referencia de 25 capacidades y 536 escenarios: {counts}")
    # Solo se conserva el texto anterior que cambió. null identifica altas de la migración.
    history = json.loads(Path(__file__).with_name("baseline.json").read_text())
    previous = {tuple(key): text for *key, text in history}
    for (cap, name), req in baseline.items():
        for scenario in req["scenarios"]:
            key = [cap, name, scenario["name"]]
            expected = scenario["rawText"]
            original = previous.pop(tuple(key), expected)
            if original is None:
                yield MIGRATION, key, req["text"], expected, VIEWS
            else:
                yield "vigente", key, original, expected, VIEWS
    if previous:
        raise ValueError(f"Escenarios de referencia ausentes: {list(previous)}")

    for path in sorted(Path("tests").glob("test_*.py")):
        for cls in ast.parse(path.read_text()).body:
            if isinstance(cls, ast.ClassDef):
                for method in cls.body:
                    if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)) and method.name.startswith("test_"):
                        test = f"{path.stem}.{cls.name}.{method.name}"
                        yield "prueba", [test], str(path), test, VIEWS
    for line, paragraph in enumerate(Path("docs/manual.md").read_text().splitlines(), 1):
        if paragraph.strip() and not paragraph.startswith(("#", "![", "[Volver", "```")):
            yield "manual", [str(line)], "docs/manual.md", paragraph, VIEWS
    commands = ["--version", "--desktop", "agent help", "agent context", "agent actions",
                "agent status", "jobs create", "mcp initialize", "mcp ping", "mcp tools/list",
                "mcp tools/call schedule_job", *("agent schedule " + v for v in ("create", "list", "show", "cancel"))]
    for command in commands:
        yield "cli", [command], "panel/__main__.py", command, ("cli",)
    # Ampliación propia de Rust. La referencia mantiene services.stop como decisión local.
    yield "cli", ["agent run", "services.request_stop"], MIGRATION, {
        "required": ["service"], "review": True, "schedule": False, "restricted": True,
    }, ("cli",)
    for name, action in ACTIONS.items():
        yield "cli", ["agent run", name], "panel/agent_protocol.py", {
            "local": name in LOCAL_ONLY, "es": action.es, "en": action.en,
            "schema": action.schema(), "review": action.review, "schedule": action.schedule,
            "restricted": action.restricted,
        }, ("cli",)


def matrix():
    rows = {}
    for source, key, reference, expected, views in inventory():
        for view in views:
            for language in ("es", "en"):
                case = dict(source=source, key=key, reference=reference, expected=expected,
                            view=view, language=language)
                digest = hashlib.sha256(json.dumps(case, sort_keys=True).encode()).hexdigest()
                if digest in rows:
                    raise ValueError(key)
                rows[digest] = dict(**case, test=key[0] if source == "prueba" else None,
                                    result=None, evidence=None)
    return rows


def gaps(rows, report):
    for case in rows:
        record = report.get(case, {})
        if not record.get("test") or record.get("result") != "ok" or not record.get("evidence"):
            yield case


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    rows = matrix()
    if args.check:
        missing = list(gaps(rows, json.loads(args.check.read_text())))
        if missing:
            counts = Counter(rows[key]["source"] for key in missing)
            summary = ", ".join(f"{source} ({count})" for source, count in counts.most_common())
            first = rows[missing[0]]
            example = " / ".join([first["view"], first["language"], *first["key"]])
            raise SystemExit(f"{len(missing)} de {len(rows)} casos pendientes. {summary}.\n"
                             f"Primer caso pendiente en {example} ({missing[0]})")
    else:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
