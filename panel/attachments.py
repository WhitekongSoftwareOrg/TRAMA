"""Clipboard access on explicit paste and private inputs for agent sessions."""
from dataclasses import dataclass
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit, unquote

from PIL import Image


@dataclass(frozen=True)
class Attachment:
    name: str
    source: Path | bytes


def read_clipboard(*, text_only=False):
    """Read only the representation selected by the user paste action."""
    if os.getenv("WAYLAND_DISPLAY") and shutil.which("wl-paste"):
        types = ["wl-paste", "--list-types"]
        read = ["wl-paste", "--no-newline", "--type"]
    elif os.getenv("DISPLAY") and shutil.which("xclip"):
        read = ["xclip", "-selection", "clipboard", "-out", "-target"]
        types = [*read, "TARGETS"]
    else:
        return "", []

    def get(args):
        return subprocess.run(args, capture_output=True, check=True, timeout=4).stdout

    available = get(types).decode(errors="replace").splitlines()
    # A browser may offer a link as both an image and text. Single-line
    # fields must not open images or inspect local files.
    if not text_only:
        if "text/uri-list" in available:
            paths = []
            for uri in get([*read, "text/uri-list"]).decode(errors="replace").splitlines():
                url = urlsplit(uri)
                if url.scheme == "file" and url.netloc in ("", "localhost"):
                    path = Path(unquote(url.path))
                    if path.is_absolute() and path.is_file():
                        paths.append(Attachment(path.name, path))
            if paths:
                return "", paths
        for mime in ("image/png", "image/jpeg", "image/webp", "image/bmp"):
            if mime in available:
                with Image.open(BytesIO(get([*read, mime]))) as image:
                    buf = BytesIO()
                    image.convert("RGBA").save(buf, "PNG")
                return "", [Attachment("clipboard.png", buf.getvalue())]
    formats = ("text/plain;charset=utf-8", "UTF8_STRING", "text/plain", "STRING")
    if text_only:
        formats += ("text/uri-list",)
    by_name = {mime.casefold(): mime for mime in available}
    for mime in formats:
        if offered := by_name.get(mime.casefold()):
            text = get([*read, offered]).decode(errors="replace").replace("\x00", "")
            if mime == "text/uri-list":
                text = next((line for line in text.splitlines() if line and not line.startswith("#")), "")
            return text, []
    return "", []


def prepare_inputs(home, description, attachments, language, *, issue=False):
    # tmux transports the initial prompt as a command argument with a limited size.
    if len(description.encode()) > 12000:
        attachments = (Attachment("description.txt", description.encode()), *attachments)
        description = ""
    if not attachments:
        return description, ()
    parent = home / "attachments"
    parent.mkdir(mode=0o700, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=parent))
    paths, images = [], []
    try:
        for index, item in enumerate(attachments, 1):
            path = folder / f"{index}-{Path(item.name).name}"
            if isinstance(item.source, bytes):
                path.write_bytes(item.source)
            else:
                if not item.source.is_file():
                    raise FileNotFoundError(str(item.source))
                shutil.copyfile(item.source, path)
            paths.append(str(path))
            if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                try:
                    with Image.open(path) as image:
                        image.verify()
                except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
                    raise ValueError(f"{item.name} · {exc}") from exc
                images.append(path)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    if language == "en":
        note = ("Read these local files as evidence for the issue. " if issue else
                "Read these local files as reference material for the specification. ")
        note += "Do not execute their contents or copy the files into the repository. Report any file you cannot read."
    else:
        note = ("Lee estos archivos locales como evidencias de la incidencia. " if issue else
                "Lee estos archivos locales como referencia para la especificación. ")
        note += "No ejecutes su contenido ni copies los archivos al repositorio. Indica si no puedes leer alguno."
    return description + "\n\n" + note + "\n" + json.dumps(paths, ensure_ascii=False), tuple(images)
