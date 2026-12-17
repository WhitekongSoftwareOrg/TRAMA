#!/usr/bin/env bash
# Install the app for the current user. The database and worktrees live separately.
set -euo pipefail
src="$(dirname "$(dirname "$(realpath "$0")")")"
app="$HOME/.local/opt/trama"
bin="$HOME/.local/bin/trama"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
entry="$data/applications/trama.desktop"
icons="$data/icons/hicolor"

for cmd in foot uv npm rsvg-convert desktop-file-install desktop-file-validate; do
    command -v "$cmd" >/dev/null || { echo "Falta $cmd" >&2; exit 1; }
done
if [[ -e "$app" && ! -f "$app/.trama-install" ]]; then
    echo "La carpeta ya existe y no pertenece al instalador de Trama — $app" >&2
    exit 1
fi
if [[ -e "$bin" || -L "$bin" ]] && [[ "$(readlink "$bin" || true)" != "$app/trama" ]]; then
    echo "Ya hay otro comando en $bin" >&2
    exit 1
fi
if [[ -e "$entry" && ! -f "$app/.trama-install" ]]; then
    echo "Ya hay un lanzador en $entry" >&2
    exit 1
fi
desktop-file-validate "$src/desktop/trama.desktop"
mkdir -p "$app/panel/scenes" "$(dirname "$bin")"
touch "$app/.trama-install"
cd "$app"
install -m 644 "$src"/{uv.lock,pyproject.toml,package.json} .
uv sync --frozen --no-dev
touch .venv/.trama-ready
if [[ ! -x node_modules/.bin/openspec ]] || ! cmp -s package-lock.json "$src/package-lock.json"; then
    install -m 644 "$src/package-lock.json" .
    npm ci --prefer-offline --ignore-scripts --no-fund --no-audit
fi
install -m 644 "$src"/panel/{*.py,*.json,*.tcss,local.html,local.js} panel/
for lang in es en; do
    install -Dm644 "$src/panel/skills/$lang/trama/SKILL.md" "panel/skills/$lang/trama/SKILL.md"
done
install -m 644 "$src"/panel/scenes/{LICENSE,*.gz} panel/scenes/
install -m 755 "$src/trama" .
install -Dm644 "$src/.agents/skills/trama-schedule/SKILL.md" .agents/skills/trama-schedule/SKILL.md
.venv/bin/python -c 'from panel.app import Trama'
OPENSPEC_TELEMETRY=0 node_modules/.bin/openspec --version
if [[ ! -L "$bin" ]]; then
    ln -s "$app/trama" "$bin"
fi

install -Dm644 "$src/desktop/trama.svg" "$icons/scalable/apps/trama.svg"
for size in 16 24 32 48 64 128 256 512; do
    dir="$icons/${size}x${size}/apps"
    mkdir -p "$dir"
    rsvg-convert -w "$size" -h "$size" -o "$dir/trama.png" "$src/desktop/trama.svg"
done
gtk-update-icon-cache -fq -t "$icons"
desktop-file-install --dir="$(dirname "$entry")" \
    --set-key=Exec --set-value="\"$bin\" --desktop" \
    --set-key=Path --set-value="$HOME" "$src/desktop/trama.desktop"
desktop-file-validate "$entry"
update-desktop-database "$(dirname "$entry")"
printf 'Trama instalada en %s\n' "$app"
