"""Close a single editable change in its own OpenSpec working tree."""
from pathlib import Path
import json
import os
import subprocess
import tempfile

from . import specs


def complete(root: Path, name: str):
    change = root / "openspec" / "changes" / name
    if (not name or name.startswith((".", "-")) or Path(name).name != name or name == "archive"
            or change.resolve() != change or not change.is_dir() or specs.read_only(root, [])):
        raise ValueError("El cambio ya no es editable.")
    _check_plan(change)
    return _archive(root, name)


def _check_plan(change):
    item = specs.Spec("changes", change.name, change, tuple(specs.tasks(change / "tasks.md")))
    if not item.plan_complete:
        raise ValueError("El plan ya no está completo.")


def _documents(base, name):
    """Snapshot only the selected change and the inputs to its merge."""
    files = {}

    def visit(path):
        if path.is_symlink():
            raise ValueError("No se pueden sincronizar enlaces simbólicos.")
        if path.is_dir():
            for child in path.iterdir():
                visit(child)
        elif path.is_file():
            files[path.relative_to(base)] = path.read_bytes()

    for part in ("config.yaml", "config.yml", "schemas", "specs", Path("changes") / name):
        visit(base / part)
    return files


def _run(root, *args):
    try:
        result = subprocess.run(
            [specs.BIN / "openspec", *args, "--json"], cwd=root,
            env=dict(os.environ, OPENSPEC_TELEMETRY="0"), capture_output=True, text=True, timeout=60,
        )
    except FileNotFoundError as error:
        raise RuntimeError("No se encontró la CLI de OpenSpec.") from error
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError((result.stderr or result.stdout).strip()[-500:] or "OpenSpec sin respuesta.") from error
    if not isinstance(data, dict):
        raise RuntimeError("Respuesta de OpenSpec incompatible.")
    if result.returncode:
        messages = [entry["message"] for entry in data.get("status", []) if "message" in entry]
        messages.extend(issue["message"] for item in data.get("items", []) for issue in item.get("issues", []))
        raise RuntimeError(" · ".join(messages) or result.stderr or result.stdout[-500:])
    if not isinstance(data.get("root"), dict) or data["root"].get("path") != str(root):
        raise ValueError("OpenSpec no confirmó la raíz del proyecto.")
    return data


def _merge(root, name):
    result = _run(root, "archive", name, "--yes")
    archive = result.get("archive")
    if (not isinstance(archive, dict) or archive.get("change") != name or not archive.get("specsUpdated")
            or not archive.get("archivedAs")):
        raise ValueError("No se pudo verificar la sincronización.")
    return archive["archivedAs"]


def _archive(root, name):
    base = root / "openspec"
    change = base / "changes" / name
    before = _documents(base, name)
    _check_plan(change)
    deltas = [path.relative_to(Path("changes", name)) for path in before
              if path.is_relative_to(Path("changes", name, "specs")) and path.name == "spec.md"]
    if not deltas:
        raise ValueError("Faltan los requisitos del cambio.")
    _run(root, "validate", name, "--type", "change", "--strict")
    with tempfile.TemporaryDirectory(prefix="trama-archive-") as directory:
        trial = Path(directory).resolve()
        for path, content in before.items():
            copy = trial / "openspec" / path
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(content)
        _merge(trial, name)
        expected = _documents(trial / "openspec", name)
    if (change.resolve() != change or specs.read_only(root, [])
            or (base / "changes/archive").is_symlink() or before != _documents(base, name)):
        raise ValueError("Los documentos cambiaron durante la comprobación.")
    _check_plan(change)
    archived = _merge(root, name)
    destination = base / "changes/archive" / archived
    if (change.exists() or not destination.is_dir()
            or (destination / "tasks.md").read_bytes() != before[Path("changes", name, "tasks.md")]):
        raise ValueError("No se pudo verificar el archivo.")
    after = _documents(base, name)
    if any(after.get(path) != expected.get(path) for path in deltas):
        raise ValueError("No se pudo verificar la sincronización.")
