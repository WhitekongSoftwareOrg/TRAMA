#!/usr/bin/env bash
# Install the app for the current user. The database and worktrees live separately.
set -euo pipefail
src="$(dirname "$(dirname "$(realpath "$0")")")"
app="$HOME/.local/opt/trama"
bin="$HOME/.local/bin/trama"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
entry="$data/applications/trama.desktop"
icons="$data/icons/hicolor"

prepare() (
    cd "$1"
    unset UV_PROJECT_ENVIRONMENT
    uv sync --frozen --no-dev
    npm ci --prefer-offline --ignore-scripts --no-fund --no-audit
    .venv/bin/python -c 'from panel.app import Trama'
    OPENSPEC_TELEMETRY=0 node_modules/.bin/openspec --version
    touch .venv/.trama-ready
)

# A downloaded release is already unpacked into its final, inactive directory.
if [[ "${1:-}" == --prepare ]]; then
    prepare "$src"
    exit
fi

for cmd in flock foot uv npm rsvg-convert desktop-file-install desktop-file-validate; do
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
mkdir -p "$app" "$(dirname "$bin")"
exec 9>>"$app/.trama-install"
flock -n 9 || { echo "Hay otra instalación de Trama en curso." >&2; exit 1; }
if [[ -L "$app/versions" || ( -e "$app/current" && ! -L "$app/current" ) ]]; then
    echo "La carpeta de versiones está ocupada." >&2
    exit 1
fi
mkdir -p "$app/versions"
target="$(mktemp -d "$app/versions/release.XXXXXXXX")"
trap 'rm -rf -- "$target"' EXIT
mkdir -p "$target"/{panel/scenes,scripts,desktop}
install -m 644 "$src"/{uv.lock,pyproject.toml,package.json,package-lock.json} "$target/"
install -m 644 "$src"/panel/{*.py,*.json,*.tcss} "$target/panel/"
install -m 644 "$src"/panel/scenes/{LICENSE,*.gz} "$target/panel/scenes/"
install -m 644 "$src"/desktop/trama.{desktop,svg} "$target/desktop/"
install -m 755 "$src/scripts/install.sh" "$target/scripts/"
install -m 755 "$src/trama" "$target/"
prepare "$target"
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
# Both renames stay on the same filesystem. Keep old trees for live sessions.
ln -s "$target" "$target/.current"
ln -s current/trama "$target/.launcher"
trap - EXIT
mv -Tf "$target/.current" "$app/current"
mv -Tf "$target/.launcher" "$app/trama"
printf 'Trama instalada en %s\n' "$app"
