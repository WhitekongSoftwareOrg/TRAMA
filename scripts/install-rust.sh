#!/usr/bin/env bash
# Conserva el paquete anterior para --rollback-rust.
set -euo pipefail
src="$(dirname "$(dirname "$(realpath "$0")")")"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
opt="$HOME/.local/opt"
app="$opt/trama"
previous="$opt/trama.previous"
bin="$HOME/.local/bin/trama"
entry="$data/applications/trama.desktop"
icons="$data/icons/hicolor"
refuse() { printf 'Ruta ajena o no válida — %s\n' "$1" >&2; exit 1; }
owned() { [[ -d "$1" && ! -L "$1" && -O "$1" && -f "$1/.trama-install" && ! -L "$1/.trama-install" && -O "$1/.trama-install" ]]; }
exists() { [[ -e "$1" || -L "$1" ]]; }
[[ ${1:-} == --rust || ${1:-} == --rollback-rust ]] || exit 2
[[ $HOME == /* && $data == /* && $HOME != / ]] || refuse "$HOME"
for folder in "$opt" "$(dirname "$bin")" "$(dirname "$entry")" "$icons"; do
    [[ $(realpath -m "$folder") == "$folder" ]] || refuse "$folder"
done
mkdir -p "$opt"
exec 9<"$opt"
flock -x 9
if exists "$app"; then owned "$app" || refuse "$app"; fi
if exists "$bin"; then [[ -L $bin && $(readlink "$bin") == "$app/trama" ]] || refuse "$bin"; fi
if exists "$entry"; then
    owned "$app" && [[ -f $entry && ! -L $entry && -O $entry ]] && grep -Fqx "Exec=\"$bin\" --desktop" "$entry" || refuse "$entry"
fi
sizes=(16 24 32 48 64 128 256 512)
assets=(scalable/apps/trama.svg)
for size in "${sizes[@]}"; do assets+=("${size}x${size}/apps/trama.png"); done
for asset in "${assets[@]}"; do
    path="$icons/$asset"
    [[ $(realpath -m "$path") == "$path" ]] || refuse "$path"
    if exists "$path"; then owned "$app" && [[ -f "$path" && -O "$path" ]] || refuse "$path"; fi
done
stage=$(mktemp -d "$opt/.trama-build.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
if [[ $1 == --rollback-rust ]]; then
    owned "$app" && [[ -f $app/.rust-package ]] || refuse "$app"
    owned "$previous" && [[ -x $previous/trama ]] || refuse "$previous"
    mv -T "$app" "$stage/replaced"
    mv -T "$previous" "$app" || { mv -T "$stage/replaced" "$app"; exit 1; }
    mv -T "$stage/replaced" "$previous"
    for asset in "${assets[@]}"; do
        if [[ -f "$previous/.before/$asset" ]]; then install -Dm644 "$previous/.before/$asset" "$icons/$asset"; fi
    done
    if [[ -f "$previous/.before/trama.desktop" ]]; then install -Dm644 "$previous/.before/trama.desktop" "$entry"; fi
    printf 'Restaurado %s\n' "$app"
    exit 0
fi
if exists "$previous"; then owned "$previous" || refuse "$previous"; fi
for cmd in cargo npm node rsvg-convert desktop-file-install desktop-file-validate; do
    command -v "$cmd" >/dev/null || { echo "Falta $cmd" >&2; exit 1; }
done
mkdir "$stage/app"
new="$stage/app"
(
    cd "$src"
    cargo build --release --locked --target-dir "$src/target" -p trama --no-default-features --features gpui
)
install -m755 "$src/target/release/trama" "$new/trama"
install -m644 "$src"/package{,-lock}.json "$new/"
(cd "$new" && npm ci --ignore-scripts --prefer-offline --no-fund --no-audit)
touch "$new/.trama-install" "$new/.rust-package"
install -Dm644 "$src/.agents/skills/trama-schedule/SKILL.md" "$new/.agents/skills/trama-schedule/SKILL.md"
install -Dm644 "$src/crates/trama/src/gpui_view/heroicons/LICENSE" "$new/heroicons/LICENSE"
install -Dm644 "$src/panel/scenes/LICENSE" "$new/scenes/LICENSE"
for lang in es en; do
    install -Dm644 "$src/panel/skills/$lang/trama/SKILL.md" "$new/skills/$lang/trama/SKILL.md"
done
"$new/trama" --version
OPENSPEC_TELEMETRY=0 "$new/node_modules/.bin/openspec" --version
mkdir -p "$stage/desktop"
sed '/^TryExec=/d' "$src/desktop/trama.desktop" > "$stage/trama.desktop"
desktop-file-install --dir="$stage/desktop" --set-key=Exec --set-value="\"$bin\" --desktop" --set-key=Path --set-value="$HOME" "$stage/trama.desktop"
desktop-file-validate "$stage/desktop/trama.desktop"
install -Dm644 "$src/desktop/trama.svg" "$stage/icons/scalable/apps/trama.svg"
for size in "${sizes[@]}"; do
    path="$stage/icons/${size}x${size}/apps/trama.png"
    mkdir -p "$(dirname "$path")"
    rsvg-convert -w "$size" -h "$size" -o "$path" "$src/desktop/trama.svg"
done
mkdir -p "$(dirname "$bin")" "$(dirname "$entry")"
if exists "$entry"; then install -Dm644 "$entry" "$new/.before/trama.desktop"; fi
for asset in "${assets[@]}"; do
    if exists "$icons/$asset"; then install -Dm644 "$icons/$asset" "$new/.before/$asset"; fi
done
if owned "$previous"; then
    backup="$(mktemp -d "$opt/trama.backup.XXXXXXXX")"
    mv -T "$previous" "$backup/trama"
    printf 'Copia anterior guardada en %s\n' "$backup/trama"
fi
if owned "$app"; then mv -T "$app" "$previous"; fi
if ! mv -T "$new" "$app"; then
    if owned "$previous"; then mv -T "$previous" "$app"; fi
    exit 1
fi
if ! exists "$bin"; then ln -s "$app/trama" "$bin"; fi
for asset in "${assets[@]}"; do install -Dm644 "$stage/icons/$asset" "$icons/$asset"; done
install -m644 "$stage/desktop/trama.desktop" "$entry"
desktop-file-validate "$entry"
if command -v gtk-update-icon-cache >/dev/null; then gtk-update-icon-cache -fq -t "$icons"; fi
if command -v update-desktop-database >/dev/null; then update-desktop-database "$(dirname "$entry")"; fi
printf 'Trama Rust instalada en %s\n' "$app"
