#!/usr/bin/env bash
# Build only from tracked distribution files in the committed revision.
set -euo pipefail
cd "$(dirname "$(realpath "$0")")/.."
revision=$(git rev-parse HEAD)
version=$(git show "$revision:pyproject.toml" | python3 -c 'import sys,tomllib; print(tomllib.load(sys.stdin.buffer)["project"]["version"])')
[[ "$version" =~ ^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]]
name="trama-$version"
mkdir -p dist
git archive --prefix="$name/" "$revision" -- trama scripts/install.sh \
    desktop/trama.{desktop,svg} pyproject.toml uv.lock package{,-lock}.json \
    ':(glob)panel/*.py' ':(glob)panel/*.json' ':(glob)panel/*.tcss' \
    panel/scenes/LICENSE ':(glob)panel/scenes/*.gz' | gzip -n > "dist/$name.tar.gz"
cd dist
sha256sum "$name.tar.gz" | tee "$name.tar.gz.sha256"
