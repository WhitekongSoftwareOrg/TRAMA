#!/usr/bin/env bash
set -euo pipefail
root="$(dirname "$(realpath "$0")")"
if [[ $# == 0 ]]; then set -- --rust; fi
exec "$root/install-rust.sh" "$@"
