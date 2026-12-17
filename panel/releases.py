"""Public GitHub metadata. Run the blocking reader in a cancellable child."""
import asyncio
from dataclasses import dataclass, asdict
import json
from pathlib import Path
import re
import sys
import tomllib
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

REPO = "WhitekongSoftwareOrg/TRAMA"
API = f"https://api.github.com/repos/{REPO}/releases"
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}")
TIMEOUT = 10


def numbers(version):
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise ValueError("version")
    return tuple(map(int, version.split(".")))


def version_at(path):
    with (path / "pyproject.toml").open("rb") as file:
        version = tomllib.load(file)["project"]["version"]
    numbers(version)
    return version


@dataclass(frozen=True)
class Release:
    version: str
    sha256: str

    @property
    def filename(self):
        return f"trama-{self.version}.tar.gz"

    @property
    def url(self):
        return f"https://github.com/{REPO}/releases/download/v{self.version}/{self.filename}"


def candidate(item):
    if not isinstance(item, dict) or item.get("draft") is not False or item.get("prerelease") is not False:
        return
    tag = item.get("tag_name")
    body = item.get("body")
    assets = item.get("assets")
    if not (isinstance(tag, str) and tag.startswith("v") and VERSION.fullmatch(tag[1:])
            and isinstance(body, str) and isinstance(assets, list)):
        return
    name = f"trama-{tag[1:]}.tar.gz"
    hashes = re.findall(rf"^([0-9a-fA-F]{{64}})[ \t]+\*?{re.escape(name)}[ \t]*\r?$", body, re.M)
    if len(hashes) != 1:
        return
    release = Release(tag[1:], hashes[0].lower())
    for asset in assets:
        if (isinstance(asset, dict) and asset.get("name") == name and asset.get("state") == "uploaded"
                and asset.get("browser_download_url") == release.url):
            return release


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def latest(current):
    installed = numbers(current)
    best = None
    page = 1
    opener = build_opener(ProxyHandler({}), NoRedirect())
    while True:
        request = Request(f"{API}?per_page=100&page={page}", headers={
            "User-Agent": "Trama", "Accept": "application/vnd.github+json",
        })
        with opener.open(request, timeout=TIMEOUT) as response:
            items = json.loads(response.read(8 * 1024 * 1024))
            if not isinstance(items, list):
                raise ValueError("releases")
            for item in items:
                release = candidate(item)
                if release and numbers(release.version)[:2] > installed[:2]:
                    if not best or numbers(release.version) > numbers(best.version):
                        best = release
            if 'rel="next"' not in response.headers.get("Link", ""):
                return best
            # Construct the next request locally, never follow an arbitrary Link.
            page += 1


async def check():
    try:
        async with asyncio.timeout(TIMEOUT):
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-m", "panel.releases", cwd=Path(__file__).resolve().parents[1],
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                output, _ = await process.communicate()
            finally:
                if process.returncode is None:
                    try:
                        process.kill()
                    except ProcessLookupError:
                        pass
                    await process.wait()
            if process.returncode == 0 and output:
                return Release(**json.loads(output))
    except (OSError, ValueError, TypeError):
        return None


if __name__ == "__main__":
    offer = latest(version_at(Path.cwd()))
    if offer:
        print(json.dumps(asdict(offer)))
