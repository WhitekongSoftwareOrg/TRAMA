"""Read OpenSpec documents from local Git objects without checking anything out."""
from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path
import subprocess


def bare(project):
    return (project / "HEAD").is_file() and (project / "objects").is_dir()


def _git(project, *args, data=None):
    # Avoid implicit network requests from partial clones, including on each UI poll.
    return subprocess.run(
        ["git", "--no-lazy-fetch", "-C", project, *args],
        input=data, capture_output=True, timeout=5, check=True,
        env={k: v for k, v in os.environ.items() if k not in
             {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"}},
    ).stdout


@dataclass(frozen=True)
class Snapshot:
    revision: str
    files: dict[Path, str | None]

    def read(self, path):
        text = self.files.get(path)
        if text is None:
            return "_El contenido de este archivo no está disponible en el clon local._"
        return text


@lru_cache(maxsize=8)
def _load(project, revision, pack_time):
    entries = _git(project, "ls-tree", "-rz", revision, "--", "openspec/")
    paths = {}
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        meta, name = entry.split(b"\t", 1)
        mode, _, oid = meta.split()
        if mode not in (b"100644", b"100755") or not name.endswith(b".md"):
            continue
        path = project / os.fsdecode(name)
        if path.name in ("proposal.md", "design.md", "tasks.md", "spec.md"):
            paths[path] = oid
    if not paths:
        return None

    # Batch by object ID. Avoid loading binary assets and oversized blobs.
    ids = list(dict.fromkeys(paths.values()))
    info = _git(project, "cat-file", "--batch-check", data=b"\n".join(ids) + b"\n")
    wanted = []
    for line in info.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[1] == b"blob" and int(parts[2]) <= 500_000:
            wanted.append(parts[0])
    texts = {}
    if wanted:
        blobs = _git(project, "cat-file", "--batch", data=b"\n".join(wanted) + b"\n")
        start = 0
        for oid in wanted:
            end = blobs.index(b"\n", start)
            size = int(blobs[start:end].split()[-1])
            texts[oid] = blobs[end + 1:end + 1 + size].decode(errors="replace")
            start = end + 2 + size
    return Snapshot(revision, {path: texts.get(oid) for path, oid in paths.items()})


def snapshot(project):
    if not (project / ".git").exists() and not bare(project):
        return None
    try:
        rev = _git(project, "rev-parse", "--verify", "HEAD").strip().decode("ascii")
        # A partial clone may acquire new objects without changing HEAD.
        pack = project / ("objects/pack" if bare(project) else ".git/objects/pack")
        return _load(project, rev, pack.stat().st_mtime_ns if pack.is_dir() else 0)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
