"""Prepare and activate releases in the per-user installation."""
from dataclasses import dataclass
import fcntl
import hashlib
import json
import os
import select
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import termios
from typing import BinaryIO
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler

from .releases import Release, numbers, version_at

MAX_DOWNLOAD = 64 * 1024 * 1024
MAX_UNPACKED = 128 * 1024 * 1024


def managed(root):
    app = (Path.home() / ".local/opt/trama").resolve()
    return (root.parent == app / "versions" and (app / ".trama-install").is_file()
            and (app / "current").resolve() == root and not (root / ".git").exists())


class AssetRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        if url.scheme == "https" and url.netloc in {
            "release-assets.githubusercontent.com", "objects.githubusercontent.com",
        }:
            return super().redirect_request(req, fp, code, msg, headers, newurl)
        return None


def download(offer, file):
    digest = hashlib.sha256()
    opener = build_opener(ProxyHandler({}), AssetRedirect())
    with opener.open(offer.url, timeout=30) as response:
        while chunk := response.read(256 * 1024):
            if file.tell() + len(chunk) > MAX_DOWNLOAD:
                raise ValueError("package size")
            digest.update(chunk)
            file.write(chunk)
    if digest.hexdigest() != offer.sha256:
        raise ValueError("SHA-256")
    file.seek(0)


def unpack(file, target, version):
    prefix = f"trama-{version}"
    total = 0
    with tarfile.open(fileobj=file, mode="r:gz") as archive:
        for index, member in enumerate(archive):
            parts = Path(member.name).parts
            if (not parts or parts[0] != prefix or ".." in parts or index >= 4096
                    or not (member.isdir() or member.isfile())):
                raise ValueError("unexpected archive entry")
            path = target.joinpath(*parts[1:])
            if member.isdir():
                path.mkdir(parents=True, exist_ok=True)
                continue
            total += member.size
            if member.size < 0 or total > MAX_UNPACKED:
                raise ValueError("unpacked size")
            path.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(member) as source, path.open("xb") as dest:
                shutil.copyfileobj(source, dest)
    if version_at(target) != version:
        raise ValueError("wrong release")
    for path in ("trama", "scripts/install.sh"):
        (target / path).chmod(0o755)


def prepare_files(offer, target):
    with tempfile.TemporaryFile(dir=target) as file:
        download(offer, file)
        unpack(file, target, offer.version)
    subprocess.run([target / "scripts/install.sh", "--prepare"], cwd=target, check=True,
                   timeout=300, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)


@dataclass
class Prepared:
    previous: Path
    target: Path
    lock: BinaryIO

    @property
    def current(self):
        return self.previous.parent.parent / "current"

    def activate(self):
        (self.target / ".activate").replace(self.current)


def prepare(root, offer: Release):
    if not managed(root):
        raise ValueError("inactive installation")
    lock = (root.parent.parent / ".trama-install").open("rb")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not managed(root) or numbers(offer.version)[:2] <= numbers(version_at(root))[:2]:
            raise ValueError("obsolete release")
        target = Path(tempfile.mkdtemp(dir=root.parent, prefix="release."))
        try:
            prepare_files(offer, target)
            # Reserve both links before closing the UI, even if space runs out later.
            (target / ".activate").symlink_to(target)
            (target / ".rollback").symlink_to(root)
            return Prepared(root, target, lock)
        except BaseException:
            shutil.rmtree(target, ignore_errors=True)
            raise
    except BaseException:
        lock.close()
        raise


def start_and_confirm(launcher, env, timeout):
    read, write = os.pipe()
    try:
        try:
            child = subprocess.Popen([launcher], env=dict(env, TRAMA_READY_FD=str(write)), pass_fds=(write,))
        finally:
            os.close(write)
        confirmed = False
        try:
            poller = select.poll()
            poller.register(read, select.POLLIN)
            if poller.poll(int(timeout * 1000)) and os.read(read, 1) == b"1":
                confirmed = True
                return child
        finally:
            if not confirmed:
                child.kill()
                child.wait()
    finally:
        os.close(read)


def restart(prepared, state, start, timeout=20):
    """Run after Textual shutdown. Hold the lock only until the first frame."""
    env = dict(os.environ, TRAMA_RESTORE=json.dumps(state), TRAMA_RESTART_DIR=str(start),
               TRAMA_FONT_ACTIVE="1")
    terminal = termios.tcgetattr(0) if os.isatty(0) else None
    with prepared.lock:
        child = None
        rollback = prepared.target / ".rollback"
        try:
            prepared.activate()
            child = start_and_confirm(prepared.target / "trama", env, timeout)
        except OSError:
            pass
        finally:
            if child is None:
                if prepared.current.resolve() == prepared.target:
                    rollback.replace(prepared.current)
                if terminal:
                    termios.tcsetattr(0, termios.TCSANOW, terminal)
            else:
                rollback.unlink()
    if child is None:
        previous = prepared.previous / "trama"
        os.execve(previous, [previous], dict(env, TRAMA_ROLLBACK="1"))
    return child.wait()
